from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.agent.test_chapter_analysis import ChapterProvider, session


async def ready(run_id="run:book"):
    class Provider(ChapterProvider):
        async def generate_json(self, **kwargs):
            result = await super().generate_json(**kwargs)
            if kwargs["stage"] == "EXTRACT_STRUCTURE":
                result.scenes[0].beats = ["待核对要点"]
            return result
    run = session()
    run._state.run_id = run_id
    for i in range(2):
        candidate = await run.analyze_next(Provider())
        run.accept_current({"char:book:0001": "char:book:0001" if i else None},
                           expected_fingerprint=candidate["fingerprint"])
    return run


def decision():
    return {"scene_id": "scene:book:0001", "beat_index": 0, "before": "待核对要点",
            "span_id": "src:book:0:0", "quote": '苏晚说：“我记住了。”', "reason": "按原文复核"}


@pytest.mark.asyncio
async def test_review_restore_and_original_candidate_preserved():
    run = await ready()
    old = run.checkpoint()
    value = run.review_scene_beat(expected_fingerprint=run.snapshot()["fingerprint"], decision=decision())
    checkpoint = run.checkpoint()
    assert checkpoint["payload"]["version"] == 7
    assert checkpoint["payload"]["accepted_candidates"] == old["payload"]["accepted_candidates"]
    assert ChapterAnalysisSession.from_checkpoint(checkpoint).snapshot() == value
    assert value["accepted_structure"]["scenes"][0]["beats"] == [decision()["quote"]]
    assert value["publication_allowed"] is False
    for field in ("before_structure_sha256", "after_structure_sha256"):
        damaged = deepcopy(checkpoint)
        damaged["payload"]["snapshot"]["scene_beat_reviews"][0][field] = "bad"
        damaged["sha256"] = fingerprint(damaged["payload"])
        with pytest.raises(ValueError, match="INVALID_BEAT_REVIEW_RECEIPT"):
            ChapterAnalysisSession.from_checkpoint(damaged)


@pytest.mark.asyncio
@pytest.mark.parametrize("key,value", [("before", "stale"), ("beat_index", True), ("beat_index", -1),
    ("scene_id", "missing"), ("span_id", "src:book:1:1"), ("quote", "我记住了。"), ("reason", " ")])
async def test_invalid_decision_is_atomic(key, value):
    run = await ready()
    before = run.checkpoint()
    args = decision()
    args[key] = value
    with pytest.raises(ValueError):
        run.review_scene_beat(expected_fingerprint=run.snapshot()["fingerprint"], decision=args)
    assert run.checkpoint() == before


@pytest.mark.asyncio
async def test_review_blocks_before_completion_after_generation_attempt_and_stale():
    pending = session()
    with pytest.raises(ValueError, match="COMPLETE_UNGENERATED"):
        pending.review_scene_beat(expected_fingerprint=pending.snapshot()["fingerprint"], decision=decision())
    run = await ready()
    with pytest.raises(ValueError, match="STALE"):
        run.review_scene_beat(expected_fingerprint="stale", decision=decision())
    run._generation_attempted = True
    with pytest.raises(ValueError, match="COMPLETE_UNGENERATED"):
        run.review_scene_beat(expected_fingerprint=run.snapshot()["fingerprint"], decision=decision())


@pytest.mark.asyncio
@pytest.mark.parametrize("fail_at", [None, 2])
async def test_runtime_replay_and_generation_after_review(tmp_path, fail_at):
    from tests.agent.test_multi_scene_execution import Provider
    run = await ready()
    store = ChapterCheckpointStore(tmp_path / "chapter.sqlite")
    store.save(run, expected_revision=0, request_id="seed")
    binding = {"project_id": "book", "run_id": "run:book", "source_sha256": run.snapshot()["source_sha256"]}
    args = {**binding, "action": "review_scene_beat", "arguments": {"decision": decision()},
            "expected_revision": 1, "request_id": "review"}
    runtime = ChapterRuntime(store)
    result = await runtime.execute(**args)
    assert result["status"] == "SUCCEEDED"
    assert await runtime.execute(**args) == result
    with pytest.raises(ValueError, match="REVISION"):
        await runtime.execute(**{**args, "request_id": "stale"})
    generated = await runtime.execute(**binding, action="generate", arguments={"target_format": "short_drama"},
                                     expected_revision=2, request_id="generate", provider=Provider(fail_at=fail_at))
    assert generated["status"] == ("FAILED" if fail_at else "SUCCEEDED")
    restored, _ = store.load(**{k: v for k, v in binding.items() if k != "source_sha256"},
                             expected_source_sha256=binding["source_sha256"])
    assert restored.snapshot() == generated["snapshot"]
    with pytest.raises(ValueError, match="COMPLETE_UNGENERATED"):
        restored.review_scene_beat(expected_fingerprint=restored.snapshot()["fingerprint"], decision=decision())


@pytest.mark.asyncio
async def test_http_requires_strict_decision_and_never_calls_provider(tmp_path):
    from fastapi.testclient import TestClient

    from apps.api.chapter_experiment import create_chapter_experiment_app
    run = await ready()
    store = ChapterCheckpointStore(tmp_path / "http.sqlite")
    store.save(run, expected_revision=0, request_id="seed")
    token = "test-only-beat-review-token-not-production"
    client = TestClient(create_chapter_experiment_app(enabled=True, store=store, access_token=token))
    headers = {"X-Chapter-Token": token}
    body = {"request_id": "review", "expected_revision": 1, "source_sha256": run.snapshot()["source_sha256"],
            "action": "review_scene_beat", "arguments": {"decision": decision()}}
    endpoint = "/experimental/chapters/book/run:book/commands"
    bad = deepcopy(body)
    bad["arguments"]["decision"]["beat_index"] = True
    assert client.post(endpoint, json=bad, headers=headers).status_code == 422
    assert client.post(endpoint, json=body).status_code == 401
    response = client.post(endpoint, json=body, headers=headers)
    assert response.status_code == 200 and response.json()["status"] == "SUCCEEDED"
    assert client.post(endpoint, json=body, headers=headers).json() == response.json()


@pytest.mark.asyncio
async def test_reviewed_generation_retry_keeps_binding_and_reuses_only_verified_scene(tmp_path):
    from tests.agent.test_chapter_scene_resume import ResumableProvider

    run = await ready()
    original_key = run.generation_key("short_drama", ResumableProvider().scene_resume_identity())
    run.review_scene_beat(expected_fingerprint=run.snapshot()["fingerprint"], decision=decision())
    reviewed_key = run.generation_key("short_drama", ResumableProvider().scene_resume_identity())
    assert reviewed_key != original_key
    store = ChapterCheckpointStore(tmp_path / "retry.sqlite")
    store.save(run, expected_revision=0, request_id="seed-reviewed")
    binding = {"project_id": "book", "run_id": "run:book", "source_sha256": run.snapshot()["source_sha256"]}
    args = {**binding, "action": "generate", "arguments": {"target_format": "short_drama"}}
    runtime = ChapterRuntime(store)
    failed = await runtime.execute(**args, expected_revision=1, request_id="first", provider=ResumableProvider(fail_at=2))
    assert failed["status"] == "FAILED"
    reopened = ChapterCheckpointStore(store.path)
    restored, revision = reopened.load(project_id="book", run_id="run:book",
                                      expected_source_sha256=binding["source_sha256"])
    assert restored.generation_key("short_drama", ResumableProvider().scene_resume_identity()) == reviewed_key
    assert restored.generation_result()["candidate"] is None
    provider = ResumableProvider()
    passed = await ChapterRuntime(reopened).execute(**{**args, "arguments": {
        "target_format": "short_drama", "retry": True}}, expected_revision=revision,
        request_id="explicit-retry", provider=provider)
    assert passed["status"] == "SUCCEEDED"
    assert provider.calls == ["scene:book:0002"]
    assert passed["snapshot"]["scene_beat_reviews"] == run.snapshot()["scene_beat_reviews"]
    assert passed["snapshot"]["accepted_structure"] == run.snapshot()["accepted_structure"]

"""Real SQLite, fake models; interruption tests never call external services."""
import asyncio
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from packages.agent.chapter_analysis import fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.infra.llm import scene_resume_profile
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.agent.test_chapter_generation_storage import setup
from tests.agent.test_chapter_recovery import recovery_args
from tests.agent.test_multi_scene_execution import Provider


class ResumableProvider(Provider):
    profile = "test-profile-v1"

    def scene_resume_identity(self):
        return {"provider": "TEST_ONLY", "model": self.profile}


async def generate(runtime, common, provider, revision=1, request="first", retry=False, target="short_drama"):
    return await runtime.execute(**common, expected_revision=revision, request_id=request,
        action="generate", arguments={"target_format": target, "retry": retry}, provider=provider)


def load(store, common):
    return store.load(project_id=common["project_id"], run_id=common["run_id"],
                      expected_source_sha256=common["source_sha256"])


def progress(store, common, provider=None):
    session, revision = load(store, common)
    return store.scene_progress(session, expected_revision=revision,
                                profile=scene_resume_profile(provider or ResumableProvider()))


@pytest.mark.asyncio
async def test_failed_second_scene_reopens_and_only_retries_remaining_scene(tmp_path):
    store, runtime, common = await setup(tmp_path)
    bad = ResumableProvider(fail_at=2)
    failed = await generate(runtime, common, bad)
    assert failed["status"] == "FAILED" and len(bad.calls) == 2
    assert load(store, common)[0].generation_result()["candidate"] is None
    assert progress(store, common)["cached_scene_count"] == 1
    reopened = ChapterCheckpointStore(store.path)
    runtime = ChapterRuntime(reopened)
    good = ResumableProvider()
    assert await generate(runtime, common, good) == failed  # Exact historical replay.
    blocked = await generate(runtime, common, good, revision=2, request="no-consent")
    assert blocked["status"] == "FAILED" and good.calls == []
    passed = await generate(runtime, common, good, revision=3, request="resume", retry=True)
    assert passed["status"] == "SUCCEEDED"
    assert good.calls == ["scene:book:0002"]
    result = load(reopened, common)[0].generation_result()
    assert result["logical_calls"] == 1 and result["verified_scene_ids"] == ["scene:book:0001", "scene:book:0002"]
    assert len(result["candidate"]["screenplay"]["scenes"]) == 2
    assert [s["core"]["scene_order"] for s in result["candidate"]["rolebooks"][0]["scenes"]] == [0, 1]
    from packages.domain import ValidationReport
    assert ValidationReport.model_validate(result["candidate"]["validation"]).passed
    assert passed["snapshot"]["publication_allowed"] is False


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ["model", "format", "prompt", "evidence_normalization"])
async def test_generation_configuration_change_does_not_reuse_old_scenes(tmp_path, monkeypatch, change):
    store, runtime, common = await setup(tmp_path)
    await generate(runtime, common, ResumableProvider(fail_at=2))
    good = ResumableProvider()
    target = "short_drama"
    if change == "model":
        good.profile = "different-model"
    elif change == "format":
        target = "film"
    elif change == "evidence_normalization":
        from packages.agent import screenplay_normalization
        monkeypatch.setattr(screenplay_normalization, "EVIDENCE_NORMALIZATION_VERSION", "test-new-policy")
    else:
        from packages.prompts import screenplay_generate_v0_1 as prompt
        monkeypatch.setattr(prompt, "PROMPT_VERSION", "test-new-prompt")
    passed = await generate(runtime, common, good, revision=2, request="new-config", retry=True, target=target)
    assert passed["status"] == "SUCCEEDED" and len(good.calls) == 2
    with sqlite3.connect(store.path) as db:
        assert db.execute("SELECT COUNT(DISTINCT generation) FROM chapter_scene_checkpoints").fetchone()[0] == 2


@pytest.mark.asyncio
async def test_input_or_review_mutations_change_generation_identity(tmp_path):
    store, _, common = await setup(tmp_path)
    session, _ = load(store, common)
    profile = ResumableProvider().scene_resume_identity()
    original = session.generation_key("short_drama", profile)
    session._accepted.dialogues[0].text += "变化"
    assert session.generation_key("short_drama", profile) != original
    session, _ = load(store, common)
    session._spans[0].original_text += "变化"
    assert session.generation_key("short_drama", profile) != original


@pytest.mark.asyncio
async def test_profile_mutated_during_call_stops_before_saving_or_next_call(tmp_path):
    store, runtime, common = await setup(tmp_path)
    provider = ResumableProvider()
    provider.mutate = lambda: setattr(provider, "profile", "changed")
    result = await generate(runtime, common, provider)
    assert result["status"] == "FAILED" and len(provider.calls) == 1
    assert progress(store, common)["cached_scene_count"] == 0
    assert load(store, common)[0].generation_result() is None


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", ["checksum", "position", "owner", "quote", "id", "report"])
async def test_corrupted_scene_is_rejected_before_model_even_with_new_checksum(tmp_path, mutation):
    store, runtime, common = await setup(tmp_path)
    await generate(runtime, common, ResumableProvider(fail_at=2))
    with sqlite3.connect(store.path) as db:
        payload = json.loads(db.execute("SELECT payload FROM chapter_scene_checkpoints").fetchone()[0])
        if mutation == "checksum":
            db.execute("UPDATE chapter_scene_checkpoints SET digest='bad'")
        elif mutation == "position":
            db.execute("UPDATE chapter_scene_checkpoints SET position=5")
        else:
            if mutation == "owner":
                payload["source_artifact_id"] = "wrong-source"
            elif mutation == "quote":
                payload["screenplay"]["scenes"][0]["blocks"][1]["text"] = "捏造台词"
                # Derive matching rolebooks so the actual source/QUOTE check is exercised.
                from packages.agent.validation import derive_rolebook
                from packages.domain import CanonicalScreenplay
                screenplay = CanonicalScreenplay.model_validate(payload["screenplay"])
                payload["rolebooks"] = [derive_rolebook(screenplay, b["character_id"]).model_dump(mode="json")
                                        for b in payload["rolebooks"]]
            elif mutation == "id":
                payload["screenplay"]["scenes"][0]["cast_ids"] = []
            else:
                payload["validation"]["issues"] = []
            db.execute("UPDATE chapter_scene_checkpoints SET payload=?, digest=?", (json.dumps(payload), fingerprint(payload)))
    provider = ResumableProvider()
    result = await generate(runtime, common, provider, revision=2, request="retry", retry=True)
    assert result["status"] == "FAILED" and not provider.calls
    assert load(store, common)[0].generation_result() is None or load(store, common)[0].generation_result()["candidate"] is None


@pytest.mark.asyncio
async def test_cancel_after_first_checkpoint_reuses_prefix_on_explicit_retry(tmp_path):
    store, runtime, common = await setup(tmp_path)
    provider = ResumableProvider(fail_at=2, failure=asyncio.CancelledError())
    with pytest.raises(asyncio.CancelledError):
        await generate(runtime, common, provider)
    assert progress(store, common)["cached_scene_count"] == 1
    assert load(store, common)[0].generation_result() is None
    good = ResumableProvider()
    result = await generate(ChapterRuntime(ChapterCheckpointStore(store.path)), common, good,
                            revision=2, request="resume", retry=True)
    assert result["status"] == "SUCCEEDED" and good.calls == ["scene:book:0002"]


@pytest.mark.asyncio
async def test_finish_failure_keeps_private_scenes_but_no_result_and_requires_operator_recovery(tmp_path):
    store, runtime, common = await setup(tmp_path)
    with sqlite3.connect(store.path) as db:
        db.execute("CREATE TRIGGER fail_finish BEFORE UPDATE ON chapter_commands "
                   "BEGIN SELECT RAISE(ABORT, 'test failure'); END")
    with pytest.raises(sqlite3.IntegrityError):
        await generate(runtime, common, ResumableProvider())
    assert load(store, common)[1] == 1 and load(store, common)[0].generation_result() is None
    assert progress(store, common)["cached_scene_count"] == 2
    good = ResumableProvider()
    with pytest.raises(ValueError, match="EXECUTION_BUSY"):
        await generate(runtime, common, good, request="blocked", retry=True)
    with sqlite3.connect(store.path) as db:
        db.execute("DROP TRIGGER fail_finish")
    store.recover_interrupted(**recovery_args(store, common))
    result = await generate(runtime, common, good, revision=2, request="resume", retry=True)
    assert result["status"] == "SUCCEEDED" and not good.calls
    assert load(store, common)[0].generation_result()["logical_calls"] == 0


@pytest.mark.asyncio
async def test_failed_scene_insert_stops_at_boundary_and_keeps_claim(tmp_path):
    store, runtime, common = await setup(tmp_path)
    with sqlite3.connect(store.path) as db:
        db.execute("CREATE TRIGGER fail_scene BEFORE INSERT ON chapter_scene_checkpoints "
                   "BEGIN SELECT RAISE(ABORT, 'test failure'); END")
    provider = ResumableProvider()
    with pytest.raises(sqlite3.IntegrityError):
        await generate(runtime, common, provider)
    assert len(provider.calls) == 1
    assert load(store, common)[0].generation_result() is None
    assert progress(store, common)["cached_scene_count"] == 0
    with pytest.raises(ValueError, match="EXECUTION_BUSY"):
        await generate(runtime, common, provider, request="other", retry=True)


@pytest.mark.asyncio
async def test_real_process_death_preserves_first_scene_but_never_auto_unclaims(tmp_path):
    store, runtime, common = await setup(tmp_path)
    script = '''
import asyncio, os, sys
from pathlib import Path
from packages.agent.chapter_runtime import ChapterRuntime
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.agent.test_chapter_scene_resume import ResumableProvider, generate
class Crash(ResumableProvider):
    async def generate_json(self, **kwargs):
        if self.calls:
            os._exit(24)
        return await super().generate_json(**kwargs)
asyncio.run(generate(ChapterRuntime(ChapterCheckpointStore(Path(sys.argv[1]))),
    dict(project_id='book', run_id='run:book', source_sha256=sys.argv[2]), Crash()))
'''
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    child = await asyncio.to_thread(subprocess.run,
        [sys.executable, "-c", script, str(store.path), common["source_sha256"]],
        cwd=Path(__file__).resolve().parents[2], env=env, capture_output=True, timeout=20, check=False)
    assert child.returncode == 24, child.stderr.decode()
    reopened = ChapterCheckpointStore(store.path)
    assert progress(reopened, common)["cached_scene_count"] == 1
    assert load(reopened, common)[0].generation_result() is None
    good = ResumableProvider()
    with pytest.raises(ValueError, match="EXECUTION_BUSY"):
        await generate(runtime, common, good, request="blocked", retry=True)
    assert not good.calls
    reopened.recover_interrupted(**recovery_args(reopened, common))
    result = await generate(ChapterRuntime(reopened), common, good, revision=2, request="resume", retry=True)
    assert result["status"] == "SUCCEEDED" and good.calls == ["scene:book:0002"]


@pytest.mark.asyncio
async def test_recovered_claim_fences_late_scene_save_and_old_worker(tmp_path):
    store, runtime, common = await setup(tmp_path)
    def recover():
        store.recover_interrupted(**recovery_args(store, common))
    provider = ResumableProvider(mutate=recover)
    with pytest.raises(ValueError, match="STALE_EXECUTION_TOKEN"):
        await generate(runtime, common, provider)
    assert len(provider.calls) == 1 and progress(store, common)["cached_scene_count"] == 0
    assert load(store, common)[0].generation_result() is None


@pytest.mark.asyncio
async def test_ten_scenes_fail_at_eight_only_generate_remaining_three_after_restart(tmp_path):
    from packages.agent.chapter_analysis import ChapterAnalysisSession
    from packages.agent.state import AgentState
    from packages.domain import SourceSpan
    from tests.agent.test_chapter_analysis import ChapterProvider

    spans = [SourceSpan(id=f"src:book:{i}:0", document_id="book", chapter_index=i, paragraph_index=0,
                        original_text='苏晚说：“我记住了。”', normalized_text='苏晚说：“我记住了。”') for i in range(10)]
    session = ChapterAnalysisSession(spans, state=AgentState(
        run_id="run:book", project_id="book", source_artifact_id="source:book:1"))
    for index in range(10):
        snapshot = await session.analyze_next(ChapterProvider())
        session.accept_current({"char:book:0001": "char:book:0001" if index else None},
                               expected_fingerprint=snapshot["fingerprint"])
    store = ChapterCheckpointStore(tmp_path / "ten-scenes.sqlite")
    store.save(session, expected_revision=0, request_id="initial")
    common = {"project_id": "book", "run_id": "run:book", "source_sha256": session.snapshot()["source_sha256"]}
    failed = await generate(ChapterRuntime(store), common, ResumableProvider(fail_at=8))
    assert failed["status"] == "FAILED" and progress(store, common)["cached_scene_count"] == 7
    good = ResumableProvider()
    passed = await generate(ChapterRuntime(ChapterCheckpointStore(store.path)), common, good,
                            revision=2, request="resume", retry=True)
    assert passed["status"] == "SUCCEEDED"
    assert good.calls == [f"scene:book:{i:04d}" for i in (8, 9, 10)]
    assert len(load(store, common)[0].generation_result()["candidate"]["screenplay"]["scenes"]) == 10


@pytest.mark.asyncio
async def test_http_progress_does_not_expose_partial_scene_or_unlock_retry(tmp_path):
    import httpx

    from apps.api.chapter_experiment import create_chapter_experiment_app

    store, _, common = await setup(tmp_path)
    provider = ResumableProvider(fail_at=2)
    app = create_chapter_experiment_app(enabled=True, store=store, provider=provider, access_token="x" * 32)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test",
                                 headers={"X-Chapter-Token": "x" * 32}) as client:
        url = "/experimental/chapters/book/run:book"
        body = {"source_sha256": common["source_sha256"], "expected_revision": 1, "request_id": "bad",
                "action": "generate", "arguments": {"target_format": "short_drama"}}
        reply = await client.post(url + "/commands", json=body)
        assert reply.json()["status"] == "FAILED"
        read = (await client.get(url, params={"source_sha256": common["source_sha256"]})).json()
        assert read["generation_progress"] == {"profile_known": True, "cached_scene_count": 1,
            "total_scene_count": 2, "publication_allowed": False, "automatic_retry_allowed": False}
        assert read["generation_result"]["candidate"] is None
        assert "resume_candidates" not in json.dumps(read) and len(provider.calls) == 2
        forbidden = await client.get(url, params={"source_sha256": common["source_sha256"]},
                                     headers={"X-Chapter-Token": "wrong"})
        assert forbidden.status_code == 401


@pytest.mark.asyncio
async def test_read_only_legacy_database_without_scene_table_is_not_migrated(tmp_path):
    store, _, common = await setup(tmp_path)
    with sqlite3.connect(store.path) as db:
        db.execute("DROP TABLE chapter_scene_checkpoints")
    before = store.path.read_bytes()
    readonly = ChapterCheckpointStore(store.path, read_only=True)
    assert progress(readonly, common)["cached_scene_count"] == 0
    assert store.path.read_bytes() == before


@pytest.mark.asyncio
async def test_resumed_scenes_consume_no_additional_http_budget(tmp_path, monkeypatch):
    from packages.agent.screenplay_normalization import RawScreenplayScene
    from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
    from packages.infra.llm import DeepSeekProvider, LLMOutputTruncatedError, _CompletionResult

    store, runtime, common = await setup(tmp_path)
    fake = Provider(fail_at=2, failure=LLMOutputTruncatedError())
    async def completion(self, **kwargs):
        raw = await fake.generate_json(messages=kwargs["messages"], response_model=RawScreenplayScene)
        return _CompletionResult(raw.model_dump_json(), "test", "stop", 1, 1, 2)
    monkeypatch.setattr(DeepSeekProvider, "_request_completion", completion)
    budget = RequestBudget(tmp_path / "budget.sqlite", max_requests=3, max_input_chars=100000, max_output_tokens=4096)
    provider = BoundedDeepSeekProvider(budget=budget, api_key="TEST_ONLY_NOT_A_KEY")
    try:
        assert (await generate(runtime, common, provider))["status"] == "FAILED"
        assert budget.status()["reserved_requests"] == 2
    finally:
        await provider.close()
    restarted = BoundedDeepSeekProvider(budget=budget, api_key="TEST_ONLY_NOT_A_KEY")
    try:
        result = await generate(ChapterRuntime(ChapterCheckpointStore(store.path)), common, restarted,
                                revision=2, request="resume", retry=True)
        assert result["status"] == "SUCCEEDED"
        assert budget.status()["reserved_requests"] == 3
        assert fake.calls == ["scene:book:0001", "scene:book:0002", "scene:book:0002"]
        assert "TEST_ONLY_NOT_A_KEY" not in json.dumps(restarted.scene_resume_identity())
    finally:
        await restarted.close()

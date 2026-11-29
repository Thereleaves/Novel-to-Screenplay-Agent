from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.multi_scene_execution import execute_multi_scene
from packages.agent.narrative_layer_review import narrative_context_fingerprint
from packages.agent.single_scene_execution import SingleSceneCandidate
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.agent.test_chapter_analysis import accepted_session
from tests.agent.test_chapter_generation_storage import setup as storage_setup
from tests.agent.test_multi_scene_execution import Provider, setup


def annotations(story, spans):
    return {scene.id: {
        "context_fingerprint": narrative_context_fingerprint(scene,
            [s for s in spans if s.id in scene.source_span_ids]),
        "reviewer": "AGENT", "reason": "测试来源绑定",
        "paragraphs": [{"span_id": s.id, "fragments": [{"start": 0,
            "end": len(s.normalized_text), "quote": s.normalized_text, "layer": "CURRENT_EVENT"}]}
            for s in spans if s.id in scene.source_span_ids],
    } for scene in story.scenes}


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ["same", "changed", "removed"])
async def test_serialized_scene_resume_is_bound_to_annotations(change):
    story, spans, state = setup()
    reviews = annotations(story, spans)
    saved = []

    async def save(candidate):
        saved.append(SingleSceneCandidate.model_validate_json(candidate.model_dump_json()))

    common = {"state": state, "structure_artifact_id": "structure:demo:v1", "target_format": "short_drama"}
    failed = await execute_multi_scene(Provider(fail_at=2), story, spans,
        **common, narrative_reviews=reviews, save_scene=save)
    assert failed.outcome == "FAILED" and failed.candidate is None and len(saved) == 1
    if change == "changed":
        reviews[saved[0].scene_id]["paragraphs"][0]["fragments"][0]["layer"] = "BACKGROUND"
    elif change == "removed":
        reviews = None
    provider = Provider()
    if change == "same":
        result = await execute_multi_scene(provider, story, spans, **common,
            narrative_reviews=reviews, resume_candidates=tuple(saved))
        assert result.outcome == "READY_CANDIDATE" and len(provider.calls) == 1
    else:
        with pytest.raises(ValueError, match="RESUME_CANDIDATE_BINDING_MISMATCH"):
            await execute_multi_scene(provider, story, spans, **common,
                narrative_reviews=reviews, resume_candidates=tuple(saved))
        assert not provider.calls


@pytest.mark.asyncio
async def test_later_unresolved_annotation_blocks_before_first_call():
    story, spans, state = setup()
    reviews = annotations(story, spans)
    reviews[story.scenes[-1].id]["paragraphs"][0]["fragments"][0]["layer"] = "UNRESOLVED"
    provider = Provider()
    with pytest.raises(ValueError, match="UNRESOLVED_NARRATIVE_LAYER"):
        await execute_multi_scene(provider, story, spans, state=state,
            structure_artifact_id="structure:demo:v1", target_format="short_drama", narrative_reviews=reviews)
    assert not provider.calls


@pytest.mark.asyncio
async def test_sqlite_annotation_roundtrip_and_idempotent_replay(tmp_path):
    store, runtime, common = await storage_setup(tmp_path)
    session, _ = store.load(project_id="book", run_id="run:book",
        expected_source_sha256=common["source_sha256"])
    reviews = annotations(session._accepted, session._spans)
    provider = Provider()
    args = dict(**common, expected_revision=1, request_id="annotated", action="generate",
        arguments={"target_format": "short_drama", "narrative_reviews": reviews}, provider=provider)
    result = await runtime.execute(**args)
    assert result["status"] == "SUCCEEDED"
    restored, revision = ChapterCheckpointStore(store.path).load(project_id="book", run_id="run:book",
        expected_source_sha256=common["source_sha256"])
    assert revision == 2
    packet = restored.narrative_output_review()
    assert packet["status"] == "REQUIRES_CONTENT_REVIEW" and not packet["publication_allowed"]
    assert len(packet["scenes"]) == 2
    assert session.narrative_output_review() is None
    assert restored.checkpoint()["payload"]["generation"]["binding"]["narrative_reviews"] == reviews
    assert await runtime.execute(**args) == result
    assert len(provider.calls) == 2
    checkpoint = restored.checkpoint()
    review = next(iter(checkpoint["payload"]["generation"]["binding"]["narrative_reviews"].values()))
    review["paragraphs"][0]["fragments"][0]["layer"] = "BACKGROUND"
    checkpoint["sha256"] = fingerprint(checkpoint["payload"])
    with pytest.raises(ValueError, match="NARRATIVE_GENERATION_BINDING_MISMATCH"):
        ChapterAnalysisSession.from_checkpoint(checkpoint)


@pytest.mark.asyncio
async def test_generation_key_changes_with_review_but_default_is_stable():
    session = await accepted_session()
    reviews = annotations(session._accepted, session._spans)
    original = session.generation_key("short_drama", {})
    first = session.generation_key("short_drama", {}, reviews)
    modified = deepcopy(reviews)
    next(iter(modified.values()))["reason"] += "补充"
    second = session.generation_key("short_drama", {}, modified)
    assert len({original, first, second}) == 3
    assert session.generation_key("short_drama", {}, {}) == original


@pytest.mark.asyncio
async def test_annotated_failed_generation_progress_uses_saved_annotation_key(tmp_path):
    from packages.infra.llm import scene_resume_profile
    from tests.agent.test_chapter_scene_resume import ResumableProvider

    store, runtime, common = await storage_setup(tmp_path)
    session, _ = store.load(project_id="book", run_id="run:book",
        expected_source_sha256=common["source_sha256"])
    reviews = annotations(session._accepted, session._spans)
    provider = ResumableProvider(fail_at=2)
    result = await runtime.execute(**common, expected_revision=1, request_id="partial-annotated",
        action="generate", arguments={"target_format": "short_drama", "narrative_reviews": reviews},
        provider=provider)
    assert result["status"] == "FAILED"
    restored, revision = store.load(project_id="book", run_id="run:book",
        expected_source_sha256=common["source_sha256"])
    progress = store.scene_progress(restored, expected_revision=revision, profile=scene_resume_profile(provider))
    assert progress["cached_scene_count"] == 1 and not progress["publication_allowed"]


@pytest.mark.asyncio
async def test_http_rejects_unresolved_then_accepts_explicit_corrected_review(tmp_path):
    import httpx

    from apps.api.chapter_experiment import create_chapter_experiment_app

    store, _, common = await storage_setup(tmp_path)
    session, _ = store.load(project_id="book", run_id="run:book",
        expected_source_sha256=common["source_sha256"])
    reviews = annotations(session._accepted, session._spans)
    fragment = next(iter(reviews.values()))["paragraphs"][0]["fragments"][0]
    fragment["layer"] = "UNRESOLVED"
    provider = Provider()
    token = "test-narrative-annotation-http-token"
    app = create_chapter_experiment_app(enabled=True, store=store, provider=provider, access_token=token)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test",
            headers={"X-Chapter-Token": token}) as client:
        body = {"request_id": "unresolved", "expected_revision": 1,
            "source_sha256": common["source_sha256"], "action": "generate",
            "arguments": {"target_format": "short_drama", "narrative_reviews": reviews}}
        response = await client.post("/experimental/chapters/book/run:book/commands", json=body)
        assert response.status_code == 200 and response.json()["status"] == "FAILED"
        assert provider.calls == []
        fragment["layer"] = "CURRENT_EVENT"
        body.update(request_id="corrected", expected_revision=2)
        response = await client.post("/experimental/chapters/book/run:book/commands", json=body)
        assert response.status_code == 200 and response.json()["status"] == "SUCCEEDED"
        assert len(provider.calls) == 2
        read = await client.get("/experimental/chapters/book/run:book",
            params={"source_sha256": common["source_sha256"]})
        assert read.status_code == 200
        assert read.json()["narrative_output_review"]["status"] == "REQUIRES_CONTENT_REVIEW"

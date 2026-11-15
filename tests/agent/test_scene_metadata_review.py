"""Explicit metadata review, immutable source, v5 replay and no model side effects."""
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from apps.api.chapter_experiment import create_chapter_experiment_app
from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.state import AgentState
from packages.domain import TimeOfDay
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.agent.test_chapter_analysis import ChapterProvider
from tests.agent.test_chapter_analysis import session as chapter_session
from tests.agent.test_chapter_scene_resume import ResumableProvider
from tests.agent.test_chapter_units import spans
from tests.test_chapter_experiment_api import TOKEN, URL, command


class UnknownTimeProvider(ChapterProvider):
    async def generate_json(self, **kwargs):
        value = await super().generate_json(**kwargs)
        if kwargs["stage"] == "EXTRACT_STRUCTURE":
            value.scenes[0].time_of_day = TimeOfDay.UNKNOWN
        return value


def session():
    return ChapterAnalysisSession(spans(['白天，书房。苏晚说：“我记住了。”',
        '苏晚仍在书房说：“我记住了。”', '苏晚继续说：“我记住了。”']),
        state=AgentState(run_id="run:book", project_id="book", source_artifact_id="source:book"),
        max_chapter_chars=24, split_long_chapters=True)


def decide(run, **changes):
    decision = {"scene_id": "scene:book:0001", "field": "time_of_day", "value": "DAY",
        "citations": [{"span_id": "src:book:0:0", "quote": "白天，书房。"}],
        "reason": "人工核对原文明确的时地信息", **changes}
    return run.review_scene_metadata(expected_fingerprint=run.snapshot()["fingerprint"], decision=decision)


def accept(run, reuse=False):
    return run.accept_current({"char:book:0001": "char:book:0001" if reuse else None},
                              expected_fingerprint=run.snapshot()["fingerprint"])


def restore(run):
    saved = run.checkpoint()
    result = ChapterAnalysisSession.from_checkpoint(saved)
    assert result.checkpoint() == saved
    return result


@pytest.mark.asyncio
async def test_explicit_local_review_retains_raw_core_source_and_dialogues_and_replays_after_accept():
    run = session()
    provider = UnknownTimeProvider()
    before = await run.analyze_next(provider)
    changed = decide(run)
    assert len(provider.calls) == 2
    assert changed["candidate"]["story_structure"]["scenes"][0]["time_of_day"] == "DAY"
    assert changed["candidate"]["structure_core"] == before["candidate"]["structure_core"]
    assert changed["candidate"]["story_structure"]["dialogues"] == before["candidate"]["story_structure"]["dialogues"]
    assert run.checkpoint()["payload"]["version"] == 5
    run = restore(run)
    accept(run)
    run = restore(run)
    assert run.snapshot()["accepted_structure"]["scenes"][0]["time_of_day"] == "DAY"
    assert run.checkpoint()["payload"]["spans"] == session().checkpoint()["payload"]["spans"]


@pytest.mark.asyncio
async def test_continuation_requires_explicit_same_chapter_source_decision_and_survives_generation():
    run = session()
    await run.analyze_next(ChapterProvider())
    accept(run)
    await run.analyze_next(UnknownTimeProvider())
    assert run.snapshot()["candidate"]["story_structure"]["scenes"][0]["time_of_day"] == "UNKNOWN"
    changed = decide(run, continuation_scene_id="scene:book:0001")
    assert changed["candidate"]["story_structure"]["scenes"][0]["source_span_ids"] == ["src:book:0:1"]
    run = restore(run)
    accept(run, True)
    run = restore(run)
    await run.analyze_next(UnknownTimeProvider())
    # Explicitly keeping unknown is a valid, non-inferred decision.
    decide(run, value="UNKNOWN", citations=[], reason="当前段没有时间说明，保留未知")
    accept(run, True)
    run = restore(run)
    result = await run.generate_candidate(ResumableProvider(), expected_fingerprint=run.snapshot()["fingerprint"],
                                           target_format="short_drama")
    assert result.outcome == "READY_CANDIDATE"
    assert "DAY" in result.candidate.screenplay.scenes[1].blocks[0].text
    restore(run)


@pytest.mark.asyncio
@pytest.mark.parametrize("changes", [
    {"citations": []}, {"reason": " "}, {"value": "MIDNIGHT"}, {"field": "cast_ids"},
    {"value": True}, {"extra": "unsafe"}, {"scene_id": "foreign"},
    {"citations": [{"span_id": "src:book:0:2", "quote": "苏晚"}]},
    {"citations": [{"span_id": "src:book:0:0", "quote": "假的证据"}]},
    {"citations": [{"span_id": "src:book:0:0", "quote": "白天"}] * 2},
    {"continuation_scene_id": "scene:book:0001"},
    {"field": "location", "value": " \n"}, {"field": "location", "value": "书房\ufffd"},
])
async def test_invalid_decisions_are_atomic(changes):
    run = session()
    await run.analyze_next(ChapterProvider())
    before = run.checkpoint()
    with pytest.raises(ValueError):
        decide(run, **changes)
    assert run.checkpoint() == before


@pytest.mark.asyncio
@pytest.mark.parametrize("low,low_dialogue", [(True, False), (False, True)])
async def test_metadata_review_cannot_bypass_structure_or_dialogue_review(low, low_dialogue):
    run = session()
    await run.analyze_next(ChapterProvider(low=low, low_dialogue=low_dialogue))
    with pytest.raises(ValueError, match="LOCAL_REVIEW_REQUIRED"):
        decide(run)


@pytest.mark.asyncio
async def test_stale_and_accepted_scene_edits_blocked_and_unknown_location_allowed():
    run = session()
    await run.analyze_next(ChapterProvider())
    with pytest.raises(ValueError, match="STALE"):
        run.review_scene_metadata(expected_fingerprint="stale", decision={})
    decide(run, field="location", value=None, citations=[], reason="地点证据不足")
    restore(run)
    accept(run)
    with pytest.raises(ValueError, match="NO_REVIEWABLE"):
        decide(run)


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", ["other_chapter", "wrong_previous", "different_location", "missing_prior_evidence", "different_value"])
async def test_invalid_continuation_cannot_borrow_prior_or_future_facts(mutation):
    run = chapter_session() if mutation == "other_chapter" else session()
    await run.analyze_next(ChapterProvider())
    accept(run)
    await run.analyze_next(UnknownTimeProvider())
    if mutation == "different_location":
        decide(run, field="location", value="院子", citations=[{"span_id": "src:book:0:1", "quote": "苏晚"}])
    changes = {"continuation_scene_id": "scene:book:9999" if mutation == "wrong_previous" else "scene:book:0001"}
    if mutation == "missing_prior_evidence":
        changes["citations"] = [{"span_id": "src:book:0:1", "quote": "苏晚"}]
    if mutation == "different_value":
        changes["value"] = "NIGHT"
    before = run.checkpoint()
    with pytest.raises(ValueError):
        decide(run, **changes)
    assert run.checkpoint() == before


@pytest.mark.asyncio
@pytest.mark.parametrize("accepted", [False, True])
@pytest.mark.parametrize("mutation", ["quote", "before", "value", "index", "missing", "version", "downgrade"])
async def test_recomputed_checksum_does_not_bypass_metadata_replay(accepted, mutation):
    run = session()
    await run.analyze_next(UnknownTimeProvider())
    decide(run)
    if accepted:
        accept(run)
    saved = deepcopy(run.checkpoint())
    records = saved["payload"]["snapshot"]["scene_metadata_reviews"]
    if mutation == "quote":
        records[0]["decision"]["citations"][0]["quote"] = "伪造"
    elif mutation == "before":
        records[0]["before_value"] = "NIGHT"
    elif mutation == "value":
        records[0]["decision"]["value"] = "NIGHT"
    elif mutation == "index":
        records[0]["unit_index"] = 99
    elif mutation == "missing":
        records.clear()
    elif mutation == "version":
        saved["payload"]["version"] = 4
    else:
        saved["payload"]["version"] = 4
        del saved["payload"]["snapshot"]["scene_metadata_reviews"]
        snapshot = saved["payload"]["snapshot"]
        snapshot["fingerprint"] = fingerprint({k: v for k, v in snapshot.items() if k != "fingerprint"})
    saved["sha256"] = fingerprint(saved["payload"])
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(saved)


@pytest.mark.asyncio
async def test_http_no_model_review_restart_idempotency_stale_and_readonly(tmp_path):
    run = session()
    provider = UnknownTimeProvider()
    await run.analyze_next(provider)
    store = ChapterCheckpointStore(tmp_path / "review.sqlite")
    store.save(run, expected_revision=0, request_id="seed")
    app = create_chapter_experiment_app(enabled=True, store=store, provider=None, access_token=TOKEN)
    source = run.snapshot()["source_sha256"]
    args = {"decision": {"scene_id": "scene:book:0001", "field": "time_of_day", "value": "DAY",
        "citations": [{"span_id": "src:book:0:0", "quote": "白天"}], "reason": "明确白天"}}
    with TestClient(app, headers={"x-chapter-token": TOKEN}) as http:
        response = command(http, source, 1, "review", "review_scene_metadata", args)
        assert response.json()["status"] == "SUCCEEDED"
        assert command(http, source, 1, "review", "review_scene_metadata", args).json() == response.json()
        assert command(http, source, 1, "stale", "review_scene_metadata", args).status_code == 409
        assert len(provider.calls) == 2
    reader = ChapterCheckpointStore(store.path, read_only=True)
    restored, revision = reader.load(project_id="book", run_id="run:book", expected_source_sha256=source)
    assert revision == 2 and restored.snapshot() == response.json()["snapshot"]
    ro = create_chapter_experiment_app(enabled=True, store=reader, access_token=TOKEN)
    with TestClient(ro, headers={"x-chapter-token": TOKEN}) as http:
        assert http.get(URL, params={"source_sha256": source}).status_code == 200
        assert command(http, source, 2, "denied", "review_scene_metadata", args).status_code == 403


@pytest.mark.asyncio
async def test_multiple_nonsegmented_decisions_replay_and_change_generation_binding_only_after_accept():
    run = ChapterAnalysisSession(spans(['白天，书房。苏晚说：“我记住了。”']),
        state=AgentState(run_id="run:book", project_id="book", source_artifact_id="source:book"))
    await run.analyze_next(UnknownTimeProvider())
    old = restore(run)
    accept(old)
    original_key = old.generation_key("short_drama", {"test": "same"})
    decide(run, field="location", value=None, citations=[], reason="先保留未知")
    run = restore(run)
    decide(run, field="location", value="书房")
    run = restore(run)
    decide(run)
    run = restore(run)
    accept(run)
    run = restore(run)
    assert len(run.snapshot()["scene_metadata_reviews"]) == 3
    assert "analysis_units" not in run.snapshot()
    assert run.checkpoint()["payload"]["segmentation"] is None
    assert run.generation_key("short_drama", {"test": "same"}) != original_key
    assert run.snapshot()["source_sha256"] == old.snapshot()["source_sha256"]


@pytest.mark.asyncio
async def test_only_current_scene_evidence_and_first_continuation_are_eligible():
    from packages.agent.scene_metadata_review import SceneMetadataDecision, apply_metadata_decision

    run = session()
    await run.analyze_next(ChapterProvider())
    accept(run)
    await run.analyze_next(UnknownTimeProvider())
    candidate = run._candidate.story_structure.model_copy(deep=True)
    first = candidate.scenes[0]
    second = first.model_copy(deep=True, update={"id": "scene:book:0002", "source_span_ids": ["src:book:0:2"]})
    candidate.scenes.append(second)
    decision = SceneMetadataDecision(scene_id=second.id, field="time_of_day", value="DAY",
        continuation_scene_id="scene:book:0001", reason="不能跳过当前首场",
        citations=[{"span_id": "src:book:0:0", "quote": "白天"}])
    with pytest.raises(ValueError, match="INVALID_CONTINUATION"):
        apply_metadata_decision(candidate, decision, current_spans=run._spans[1:],
                                previous=run._accepted.scenes[-1], all_spans=run._spans)
    decision.continuation_scene_id = None
    decision.citations[0].span_id = "src:book:0:1"
    decision.citations[0].quote = "苏晚"
    with pytest.raises(ValueError, match="INVALID_METADATA_CITATION"):
        apply_metadata_decision(candidate, decision, current_spans=run._spans[1:],
                                previous=run._accepted.scenes[-1], all_spans=run._spans)

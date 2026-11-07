import asyncio
import json
from pathlib import Path

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, reconcile_chapter
from packages.agent.state import AgentState
from packages.agent.vs1a import VS1AExecutionError
from packages.domain import Character, SourceSpan, StoryStructure


def spans():
    return [SourceSpan(id=f"src:book:{i}:{i}", document_id="book", chapter_index=i,
                       paragraph_index=i, original_text='苏晚说：“我记住了。”',
                       normalized_text='苏晚说：“我记住了。”') for i in range(2)]


def session(**kwargs):
    return ChapterAnalysisSession(spans(), state=AgentState(
        run_id="run:book", project_id="book", source_artifact_id="source:book:1"), **kwargs)


@pytest.mark.parametrize("budget", [True, 6000.5, float("nan"), "6000"])
def test_chapter_budget_requires_positive_integer(budget):
    with pytest.raises(ValueError, match="INVALID_CHAPTER_BUDGET"):
        session(max_chapter_chars=budget)


def test_span_ids_must_be_unique_across_chapters():
    source = spans()
    source[1] = source[1].model_copy(update={"id": source[0].id})
    with pytest.raises(ValueError, match="id must equal"):
        ChapterAnalysisSession(source, state=AgentState(run_id="run:book", project_id="book",
                                                       source_artifact_id="source:book:1"))


class ChapterProvider:
    def __init__(self, *, low=False, fail=False, low_dialogue=False):
        self.calls = []
        self.low = low
        self.fail = fail
        self.low_dialogue = low_dialogue

    async def generate_json(self, **kwargs):
        self.calls.append(kwargs)
        if self.fail:
            raise RuntimeError("test provider failure")
        payload = json.loads(kwargs["messages"][-1]["content"])
        # The source IDs come directly from the actual production prompt payload.
        source = payload["source_spans"]
        sid = source[0]["id"]
        if kwargs["stage"] == "EXTRACT_STRUCTURE":
            raw = {"characters": [{"mention": "苏晚", "aliases": [], "confidence": 0.6 if self.low else 0.95,
                                    "evidence_span_ids": [sid]}],
                   "scenes": [{"start_span_id": sid, "end_span_id": source[-1]["id"],
                               "location": "书房", "time_of_day": "DAY", "summary": "苏晚回应",
                               "cast_mentions": ["苏晚"], "confidence": 0.95,
                               "evidence_span_ids": [sid]}], "unresolved": []}
        else:
            assert kwargs["stage"] == "ATTRIBUTE_DIALOGUE"
            raw = {"lines": [{"text": "我记住了。", "span_ids": [sid],
                              "speaker_id": "char:book:0001", "speaker_type": "CHARACTER",
                              "evidence_level": "E1", "confidence": 0.6 if self.low_dialogue else 0.95,
                              "reasoning": "原文明确写出苏晚说"}]}
        return kwargs["response_model"].model_validate(raw)


@pytest.mark.asyncio
async def test_two_chapters_explicit_reuse_preserves_unique_ids_and_evidence():
    run = session()
    provider = ChapterProvider()
    first = await run.analyze_next(provider)
    assert first["status"] == "WAITING_REVIEW"
    assert first["accepted_chapters"] == 0
    one = run.accept_current({"char:book:0001": None}, expected_fingerprint=first["fingerprint"])
    second = await run.analyze_next(provider)
    two = run.accept_current({"char:book:0001": "char:book:0001"},
                             expected_fingerprint=second["fingerprint"])
    assert two["status"] == "COMPLETE_ANALYSIS"
    assert len(provider.calls) == 4
    story = two["accepted_structure"]
    assert len(story["characters"]) == 1
    assert [s["id"] for s in story["scenes"]] == ["scene:book:0001", "scene:book:0002"]
    assert [s["chapter_id"] for s in story["scenes"]] == ["chapter:book:0001", "chapter:book:0002"]
    assert [line["id"] for line in story["dialogues"]] == [
        "line:scene:book:0001:0001", "line:scene:book:0002:0001"]
    assert [line["source_span_ids"] for line in story["dialogues"]] == [[s.id] for s in spans()]
    assert story["dialogues"][0] == one["accepted_structure"]["dialogues"][0]
    assert not two["publication_allowed"] and not two["durable_recovery_supported"]
    with pytest.raises(ValueError):
        await run.analyze_next(provider)


@pytest.mark.asyncio
async def test_same_name_can_be_explicitly_new_person():
    run = session()
    for _ in range(2):
        value = await run.analyze_next(ChapterProvider())
        final = run.accept_current({"char:book:0001": None}, expected_fingerprint=value["fingerprint"])
    story = final["accepted_structure"]
    assert [c["canonical_name"] for c in story["characters"]] == ["苏晚", "苏晚"]
    assert story["dialogues"][1]["speaker_id"] == "char:book:0002"


@pytest.mark.asyncio
@pytest.mark.parametrize("decision", [{}, {"char:book:0001": "foreign"}, {"extra": None}])
async def test_invalid_decisions_are_atomic(decision):
    run = session()
    before = await run.analyze_next(ChapterProvider())
    with pytest.raises(ValueError):
        run.accept_current(decision, expected_fingerprint=before["fingerprint"])
    assert run.snapshot() == before


@pytest.mark.asyncio
async def test_stale_decision_and_snapshot_mutation_do_not_modify_session():
    run = session()
    before = await run.analyze_next(ChapterProvider())
    with pytest.raises(ValueError, match="STALE"):
        run.accept_current({"char:book:0001": None}, expected_fingerprint="stale")
    exported = run.snapshot()
    exported["candidate"]["story_structure"]["characters"][0]["canonical_name"] = "替换"
    assert run.snapshot() == before
    with pytest.raises(ValueError, match="NOT_READY"):
        await run.analyze_next(ChapterProvider())


@pytest.mark.asyncio
async def test_failure_retains_accepted_chapter_and_requires_explicit_retry():
    run = session()
    value = await run.analyze_next(ChapterProvider())
    accepted = run.accept_current({"char:book:0001": None}, expected_fingerprint=value["fingerprint"])
    with pytest.raises(VS1AExecutionError):
        await run.analyze_next(ChapterProvider(fail=True))
    failed = run.snapshot()
    assert failed["status"] == "FAILED"
    assert failed["accepted_structure"] == accepted["accepted_structure"]
    assert failed["candidate"] is None
    provider = ChapterProvider()
    with pytest.raises(ValueError, match="EXPLICIT_RETRY"):
        await run.analyze_next(provider)
    assert not provider.calls
    retry = await run.analyze_next(provider, retry=True)
    assert len(provider.calls) == 2
    assert retry["attempts"][1]["status"] == "CHAPTER_ANALYSIS_FAILED"


@pytest.mark.asyncio
async def test_local_structure_review_cannot_be_bypassed():
    run = session()
    provider = ChapterProvider(low=True)
    paused = await run.analyze_next(provider)
    assert len(provider.calls) == 1
    with pytest.raises(ValueError, match="LOCAL_REVIEW_REQUIRED"):
        run.accept_current({"char:book:0001": None}, expected_fingerprint=paused["fingerprint"])
    assert run.snapshot() == paused


@pytest.mark.asyncio
async def test_structure_confirmation_then_attribution_without_reextract():
    run = session()
    provider = ChapterProvider(low=True)
    paused = await run.analyze_next(provider)
    review_id = paused["candidate"]["pending_review_ids"][0]
    reviewed = run.review_structure(expected_fingerprint=paused["fingerprint"], review_id=review_id)
    assert len(provider.calls) == 1
    assert not reviewed["candidate"]["pending_review_ids"]
    assert reviewed["candidate"]["structure_review_snapshot"]["raw"] == paused["candidate"]["structure_review_snapshot"]["raw"]
    with pytest.raises(ValueError, match="LOCAL_REVIEW_REQUIRED"):
        run.accept_current({"char:book:0001": None}, expected_fingerprint=reviewed["fingerprint"])
    ready = await run.continue_current(provider, expected_fingerprint=reviewed["fingerprint"])
    assert [call["stage"] for call in provider.calls] == ["EXTRACT_STRUCTURE", "ATTRIBUTE_DIALOGUE"]
    result = run.accept_current({"char:book:0001": None}, expected_fingerprint=ready["fingerprint"])
    assert result["accepted_chapters"] == 1


@pytest.mark.asyncio
async def test_attribution_retry_retains_review_and_does_not_reextract():
    run = session()
    paused = await run.analyze_next(ChapterProvider(low=True))
    reviewed = run.review_structure(expected_fingerprint=paused["fingerprint"],
                                     review_id=paused["candidate"]["pending_review_ids"][0])
    with pytest.raises(VS1AExecutionError):
        await run.continue_current(ChapterProvider(fail=True), expected_fingerprint=reviewed["fingerprint"])
    failed = run.snapshot()
    assert failed["candidate"] == reviewed["candidate"]
    provider = ChapterProvider()
    with pytest.raises(ValueError, match="EXPLICIT_RETRY"):
        await run.continue_current(provider, expected_fingerprint=failed["fingerprint"])
    ready = await run.continue_current(provider, expected_fingerprint=failed["fingerprint"], retry=True)
    assert [call["stage"] for call in provider.calls] == ["ATTRIBUTE_DIALOGUE"]
    assert ready["review_receipts"] == reviewed["review_receipts"]


@pytest.mark.asyncio
async def test_dialogue_confirmation_preserves_original_and_unlocks_mapping():
    run = session()
    paused = await run.analyze_next(ChapterProvider(low_dialogue=True))
    line = paused["candidate"]["story_structure"]["dialogues"][0]
    with pytest.raises(ValueError, match="LOCAL_REVIEW_REQUIRED"):
        run.accept_current({"char:book:0001": None}, expected_fingerprint=paused["fingerprint"])
    reviewed = run.review_dialogue(expected_fingerprint=paused["fingerprint"], review_id=line["id"],
                                   decision_id="decision:1", expected_speaker_id=line["speaker_id"])
    updated = reviewed["candidate"]["story_structure"]["dialogues"][0]
    assert updated["text"] == line["text"] and updated["confidence"] == line["confidence"]
    assert updated["review_status"] == "APPROVED"
    final = run.accept_current({"char:book:0001": None}, expected_fingerprint=reviewed["fingerprint"])
    assert final["accepted_chapters"] == 1


@pytest.mark.asyncio
async def test_concurrent_analysis_rejected_and_cancelled_attempt_retained():
    run = session()
    started = asyncio.Event()

    class Waiting:
        async def generate_json(self, **kwargs):
            started.set()
            await asyncio.Event().wait()

    task = asyncio.create_task(run.analyze_next(Waiting()))
    await started.wait()
    with pytest.raises(ValueError, match="NOT_READY"):
        await run.analyze_next(ChapterProvider())
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert run.snapshot()["error"] == "ANALYSIS_CANCELLED"
    assert run.snapshot()["accepted_chapters"] == 0


@pytest.mark.parametrize("bad_spans", [[], spans()[::-1], spans() * 2])
def test_invalid_source_rejected(bad_spans):
    with pytest.raises(ValueError):
        ChapterAnalysisSession(bad_spans, state=AgentState(
            run_id="r", project_id="book", source_artifact_id="source"))


def test_oversize_chapter_rejected_without_model_calls():
    with pytest.raises(ValueError, match="TOO_LARGE"):
        session(max_chapter_chars=2)


async def accepted_session():
    run = session()
    for target in (None, "char:book:0001"):
        value = await run.analyze_next(ChapterProvider())
        run.accept_current({"char:book:0001": target}, expected_fingerprint=value["fingerprint"])
    return run


@pytest.mark.asyncio
async def test_swapped_local_character_ids_require_explicit_cross_mapping():
    run = session()
    first = await run.analyze_next(ChapterProvider())
    run.accept_current({"char:book:0001": None}, expected_fingerprint=first["fingerprint"])
    previous = StoryStructure.model_validate(run.snapshot()["accepted_structure"])
    previous.characters.append(Character(id="char:book:0002", canonical_name="林澈"))
    second = await run.analyze_next(ChapterProvider())
    local = StoryStructure.model_validate(second["candidate"]["story_structure"])
    local.characters[0].canonical_name = "林澈"
    local.characters.append(Character(id="char:book:0002", canonical_name="苏晚"))
    local.scenes[0].cast_ids.append("char:book:0002")
    reconciled, receipt = reconcile_chapter(previous, local, project_id="book",
        chapter_id="chapter:book:0002", source_spans=[spans()[1]],
        decisions={"char:book:0001": "char:book:0002", "char:book:0002": "char:book:0001"})
    assert [c.canonical_name for c in reconciled.characters] == ["苏晚", "林澈"]
    assert reconciled.dialogues[-1].speaker_id == "char:book:0002"
    assert reconciled.scenes[-1].cast_ids == ["char:book:0002", "char:book:0001"]
    assert receipt["characters"]["char:book:0001"] == "char:book:0002"


@pytest.mark.asyncio
async def test_full_two_chapter_analysis_to_verified_candidate():
    from tests.agent.test_multi_scene_execution import Provider

    run = await accepted_session()
    before = run.snapshot()
    provider = Provider()
    result = await run.generate_candidate(provider, expected_fingerprint=before["fingerprint"],
                                           target_format="short_drama")
    assert result.outcome == "READY_CANDIDATE"
    assert len(result.candidate.screenplay.scenes) == 2
    assert len(result.candidate.rolebooks) == 1
    assert [s.core.scene_order for s in result.candidate.rolebooks[0].scenes] == [0, 1]
    assert result.candidate.validation.passed
    assert run.snapshot()["accepted_structure"] == before["accepted_structure"]
    assert not run.snapshot()["publication_allowed"]
    with pytest.raises(ValueError, match="ALREADY_GENERATED"):
        await run.generate_candidate(provider, expected_fingerprint=run.snapshot()["fingerprint"],
                                      target_format="short_drama")


@pytest.mark.asyncio
async def test_generated_candidate_can_be_scored_without_mutating_it():
    from packages.agent.dialogue_quality import assess_dialogue, prepare_scene_quality_input
    from packages.infra.llm import MockProvider
    from tests.agent.test_multi_scene_execution import Provider

    run = await accepted_session()
    result = await run.generate_candidate(Provider(), expected_fingerprint=run.snapshot()["fingerprint"],
                                           target_format="short_drama")
    script = result.candidate.screenplay
    before = script.model_dump()
    structure = StoryStructure.model_validate(run.snapshot()["accepted_structure"])
    request = prepare_scene_quality_input(
        script, structure, spans(), scene_id="scene:book:0002", run_id="run:book",
        artifact_id="experimental:candidate", adaptation_rules="保留人物意图，不增添事实。",
    )
    assert request.lines[0].line_id == "line:scene:book:0002:0001"
    assert request.lines[0].text == "我记住了。"
    assert "src:book:1:1" in request.source_context
    assert "src:book:0:0" not in request.source_context
    rubric = json.loads((Path(__file__).resolve().parents[2]
                         / "notes/fixtures/dialogue_quality_rubric_v0.1.json").read_text())
    evidence = [{"line_id": request.lines[0].line_id, "quote": request.lines[0].text}]
    raw = {
        "dimensions": {name: {"score": None, "evidence": evidence,
                              "reason": "离线占位意见，不是真实质量结论", "suggestion": "人工评价"}
                       for name in rubric["dimensions"]},
        "constraints": {name: {"result": "UNCERTAIN", "evidence": evidence, "reason": "离线测试"}
                        for name in rubric["hard_constraints"]},
    }
    report = await assess_dialogue(MockProvider({"ASSESS_DIALOGUE_QUALITY": raw}), request, rubric=rubric)
    assert report.requires_human_review and not report.automatic_publication_allowed
    assert script.model_dump() == before
    for invalid in ("missing", "scene:book:0003"):
        with pytest.raises(ValueError, match="Scene must identify"):
            prepare_scene_quality_input(script, structure, spans(), scene_id=invalid,
                                        run_id="r", artifact_id="a", adaptation_rules="保真")
    broken = script.model_copy(deep=True)
    broken.scenes[1].blocks[1].line_id = "foreign"
    with pytest.raises(ValueError, match="Unbound"):
        prepare_scene_quality_input(broken, structure, spans(), scene_id="scene:book:0002",
                                    run_id="r", artifact_id="a", adaptation_rules="保真")
    with pytest.raises(ValueError, match="Missing"):
        prepare_scene_quality_input(script, structure, spans()[:1], scene_id="scene:book:0002",
                                    run_id="r", artifact_id="a", adaptation_rules="保真")


@pytest.mark.asyncio
async def test_generation_failure_exposes_no_partial_candidate_and_can_retry():
    from tests.agent.test_multi_scene_execution import Provider

    run = await accepted_session()
    result = await run.generate_candidate(Provider(fail_at=2),
                                           expected_fingerprint=run.snapshot()["fingerprint"],
                                           target_format="short_drama")
    assert result.outcome == "FAILED" and result.candidate is None
    assert len(result.verified_scene_ids) == 1
    assert run.snapshot()["accepted_chapters"] == 2
    provider = Provider()
    with pytest.raises(ValueError, match="EXPLICIT_RETRY"):
        await run.generate_candidate(provider, expected_fingerprint=run.snapshot()["fingerprint"],
                                      target_format="short_drama")
    assert not provider.calls
    final = await run.generate_candidate(provider, expected_fingerprint=run.snapshot()["fingerprint"],
                                          target_format="short_drama", retry=True)
    assert final.outcome == "READY_CANDIDATE"
    assert len(provider.calls) == 2  # Generation retries the whole bundle, not a fake resume.


@pytest.mark.asyncio
async def test_generation_blocks_unaccepted_chapters_without_provider():
    from tests.agent.test_multi_scene_execution import Provider

    run = session()
    provider = Provider()
    with pytest.raises(ValueError, match="ALL_CHAPTERS"):
        await run.generate_candidate(provider, expected_fingerprint=run.snapshot()["fingerprint"],
                                      target_format="short_drama")
    assert not provider.calls


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", ["foreign_source", "pending_line", "foreign_cast", "many_to_one"])
async def test_reconciliation_rejects_invalid_local_data(mutation):
    run = session()
    value = await run.analyze_next(ChapterProvider())
    local = StoryStructure.model_validate(value["candidate"]["story_structure"])
    previous = StoryStructure(characters=[Character(id="char:book:0001", canonical_name="已有角色")])
    decisions = {"char:book:0001": "char:book:0001"}
    if mutation == "foreign_source":
        local.scenes[0].source_span_ids = [spans()[1].id]
    elif mutation == "pending_line":
        from packages.domain import ReviewStatus
        local.dialogues[0].review_status = ReviewStatus.PENDING
    elif mutation == "foreign_cast":
        local.scenes[0].cast_ids.append("foreign")
    else:
        local.characters.append(Character(id="local:2", canonical_name="另一人"))
        decisions["local:2"] = "char:book:0001"
    before = previous.model_dump()
    with pytest.raises(ValueError):
        reconcile_chapter(previous, local, project_id="book", chapter_id="chapter:book:0001",
                          source_spans=spans()[:1], decisions=decisions)
    assert previous.model_dump() == before


@pytest.mark.asyncio
async def test_reuse_is_by_explicit_id_not_local_order_or_profile_replacement():
    run = session()
    value = await run.analyze_next(ChapterProvider())
    local = StoryStructure.model_validate(value["candidate"]["story_structure"])
    # First local candidate is the second registered character, with a new claim
    # about traits which must not overwrite the established project profile.
    local.characters[0].traits = ["未确认的新特征"]
    previous = StoryStructure(characters=[
        Character(id="char:book:0001", canonical_name="林澈"),
        Character(id="char:book:0002", canonical_name="苏晚", traits=["已确认特征"]),
    ])
    result, maps = reconcile_chapter(
        previous, local, project_id="book", chapter_id="chapter:book:0001",
        source_spans=spans()[:1], decisions={"char:book:0001": "char:book:0002"},
    )
    assert result.characters == previous.characters
    assert result.scenes[0].cast_ids == ["char:book:0002"]
    assert result.dialogues[0].speaker_id == "char:book:0002"
    assert maps["characters"] == {"char:book:0001": "char:book:0002"}

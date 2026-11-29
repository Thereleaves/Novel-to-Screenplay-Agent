"""A's pure candidate pipeline; no SQL, files, network or actual publication."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from packages.agent import (
    AgentState,
    RawScreenplayScene,
    RunLifecycleStatus,
    SingleSceneCandidate,
    SingleSceneExecutionResult,
    SingleSceneInputError,
    execute_single_scene,
)
from packages.agent import single_scene_execution as execution
from packages.domain import (
    Phase,
    ReviewStatus,
    ScreenplayBlockType,
    SourceSpan,
    StoryStructure,
    Task,
    ValidationIssue,
    ValidationReport,
)
from packages.infra.llm import LLMOutputTruncatedError
from tests.agent.test_vs1b import RecordingFakeProvider

FIXTURE = Path(__file__).parents[1] / "fixtures/single_scene_execution/context.json"
SCENE_ID = "scene:demo:0001"
VERSION = "structure:demo:v2"


@pytest.fixture
def inputs():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return (
        AgentState.model_validate(data["state"]),
        StoryStructure.model_validate(data["structure"]),
        [SourceSpan.model_validate(item) for item in data["source_spans"]],
        RawScreenplayScene.model_validate(data["raw_screenplay"]),
    )


def run(inputs, *, provider=None, **overrides):
    state, structure, spans, raw = inputs
    fake = provider if provider is not None else RecordingFakeProvider(raw)
    result = asyncio.run(
        execute_single_scene(
            fake,
            structure,
            spans,
            state=state,
            **{
                "scene_id": SCENE_ID,
                "structure_artifact_id": VERSION,
                "target_format": "short_drama",
                **overrides,
            },
        )
    )
    return result, fake


def assert_failure(result, fake, code, calls):
    assert result.outcome == "FAILED"
    assert result.candidate is None
    assert result.state.lifecycle_status is RunLifecycleStatus.FAILED
    assert result.state.errors[-1].code == code
    assert result.logical_calls == calls == len(fake.calls)
    assert result.state.screenplay_artifact_id is None
    assert result.state.rolebook_artifact_ids == []


@pytest.mark.parametrize("case", ["structure", "span"])
def test_invalid_input_snapshot_returns_safe_zero_call_failure(inputs, case):
    state, structure, spans, _ = inputs
    if case == "structure":
        structure.dialogues[0] = structure.dialogues[0].model_copy(
            update={"speaker_id": None, "text": "PRIVATE_INPUT_MARKER"}
        )
    else:
        spans[0] = spans[0].model_copy(update={"id": "PRIVATE_INPUT_MARKER"})
    before = [item.model_dump() for item in (state, structure, *spans)]
    result, fake = run(inputs)
    assert_failure(result, fake, "SINGLE_SCENE_CONTEXT_INVALID", 0)
    assert result.state.errors[-1].detail["cause_type"] == "ValidationError"
    assert "PRIVATE_INPUT_MARKER" not in result.model_dump_json()
    assert before == [item.model_dump() for item in (state, structure, *spans)]


@pytest.mark.filterwarnings("error:Pydantic serializer warnings")
def test_invalid_checkpoint_raises_safe_error_without_retaining_payload(inputs):
    state, structure, spans, raw = inputs
    invalid = state.model_copy(update={"phase": "PRIVATE_INPUT_MARKER"})
    fake = RecordingFakeProvider(raw)
    with pytest.raises(SingleSceneInputError) as caught:
        run((invalid, structure, spans, raw), provider=fake)
    assert caught.value.code == "SINGLE_SCENE_STATE_INVALID"
    assert "PRIVATE_INPUT_MARKER" not in str(caught.value)
    assert caught.value.__context__ is None
    assert caught.value.__cause__ is None
    assert fake.calls == []
    assert invalid.phase == "PRIVATE_INPUT_MARKER"


def test_success_is_complete_bound_candidate_not_completed_or_published(inputs):
    state, structure, spans, raw = inputs
    before = [item.model_dump() for item in (state, structure, *spans, raw)]
    result, fake = run(inputs)
    assert result.outcome == "READY_TO_PUBLISH"
    assert result.logical_calls == len(fake.calls) == 1
    assert fake.calls[0].stage == Task.ADAPT_SCENE.value
    assert result.state.phase is Phase.VERIFY
    assert result.state.lifecycle_status is RunLifecycleStatus.RUNNING
    assert result.state.task is None
    assert result.state.screenplay_artifact_id is None
    assert result.state.rolebook_artifact_ids == []
    candidate = result.candidate
    assert candidate is not None and candidate.validation.passed
    assert candidate.structure_artifact_id == VERSION
    assert candidate.source_artifact_id == state.source_artifact_id
    assert candidate.run_id == state.run_id
    assert candidate.scene_id == SCENE_ID
    assert candidate.target_format == "short_drama"
    assert [book.character_id for book in candidate.rolebooks] == [
        "char:demo:0001",
        "char:demo:0002",
    ]
    blocks = candidate.screenplay.scenes[0].blocks
    assert blocks[1].confidence == 0.42  # Already APPROVED; not boosted or reopened.
    assert all(
        block.block_type is ScreenplayBlockType.ACTION and block.speaker_id is None
        for block in blocks[3:]
    )
    assert [book.scenes[0].core.lines[0].text for book in candidate.rolebooks] == [
        "门开了。",
        "我们走吧。",
    ]
    assert candidate.rolebooks[1].scenes[0].core.lines[0].cue_anchor.text == "门开了。"
    assert before == [item.model_dump() for item in (state, structure, *spans, raw)]
    assert SingleSceneExecutionResult.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize("pending", ["checkpoint", "canonical", "both"])
def test_review_blocked_before_provider_including_unlisted_canonical_pending(inputs, pending):
    state, structure, _, _ = inputs
    line_id = structure.dialogues[0].id
    if pending in {"checkpoint", "both"}:
        state.pending_review_ids = [line_id, line_id]
    if pending in {"canonical", "both"}:
        structure.dialogues[0].review_status = ReviewStatus.PENDING
    result, fake = run(inputs)
    assert result.outcome == "BLOCKED_REVIEW"
    assert result.candidate is None and result.logical_calls == 0
    assert fake.calls == []
    assert result.state.phase is Phase.REVIEW
    assert result.state.lifecycle_status is RunLifecycleStatus.WAITING_REVIEW
    assert result.state.pending_review_ids == [line_id]


@pytest.mark.parametrize(
    "case",
    ["version", "missing_version", "scene", "multiple", "empty", "phase", "completed", "project"],
)
def test_context_invalid_never_calls_provider(inputs, case):
    state, structure, _, _ = inputs
    overrides = {}
    if case == "version":
        overrides["structure_artifact_id"] = "structure:demo:v3"
    elif case == "missing_version":
        state.structure_artifact_id = None
    elif case == "scene":
        overrides["scene_id"] = "scene:demo:9999"
    elif case == "multiple":
        structure.scenes.append(structure.scenes[0].model_copy(update={"id": "scene:demo:0002"}))
    elif case == "empty":
        structure.scenes = []
    elif case == "phase":
        state.phase = Phase.DERIVE
    elif case == "completed":
        state.lifecycle_status = RunLifecycleStatus.COMPLETED
    elif case == "project":
        state.project_id = "other"
    result, fake = run(inputs, **overrides)
    code = "VS1B_CONTEXT_INVALID" if case == "project" else "SINGLE_SCENE_CONTEXT_INVALID"
    assert_failure(result, fake, code, 0)


@pytest.mark.parametrize(
    "case", ["pending_claim", "review_phase", "task", "screenplay", "rolebooks"]
)
def test_claim_required_and_stale_pointers_are_not_silently_cleared(inputs, case):
    state = inputs[0]
    if case == "pending_claim":
        state.lifecycle_status = RunLifecycleStatus.PENDING
    elif case == "review_phase":
        state.phase = Phase.REVIEW
    elif case == "task":
        state.task = Task.ADAPT_SCENE
    elif case == "screenplay":
        state.screenplay_artifact_id = "screenplay:demo:old"
    else:
        state.rolebook_artifact_ids = ["rolebook:demo:old"]
    result, fake = run(inputs)
    assert result.outcome == "FAILED" and result.candidate is None
    assert result.state.errors[-1].code == "SINGLE_SCENE_CLAIM_INVALID"
    assert result.logical_calls == 0 and fake.calls == []
    assert result.state.screenplay_artifact_id == state.screenplay_artifact_id
    assert result.state.rolebook_artifact_ids == state.rolebook_artifact_ids


@pytest.mark.parametrize(
    "case", ["missing_span", "duplicate_span", "orphan_line", "alias_collision"]
)
def test_invalid_canonical_input_fails_preflight_without_provider(inputs, case):
    _, structure, spans, _ = inputs
    if case == "missing_span":
        spans.pop()
    elif case == "duplicate_span":
        spans.append(spans[0])
    elif case == "orphan_line":
        structure.dialogues[0].scene_id = "scene:demo:9999"
    else:
        structure.characters[1].aliases = ["林"]
    result, fake = run(inputs)
    assert_failure(result, fake, "SINGLE_SCENE_INPUT_VALIDATION_FAILED", 0)
    assert result.validation is not None and not result.validation.passed
    assert result.state.validation_issues == result.validation.issues


@pytest.mark.parametrize(
    "outcome,code",
    [
        (RuntimeError("PRIVATE_TOKEN_OR_SOURCE"), "VS1B_PROVIDER_FAILED"),
        (LLMOutputTruncatedError(), "VS1B_OUTPUT_TRUNCATED"),
        (ValueError("PRIVATE_TOKEN_OR_SOURCE"), "VS1B_RAW_VALIDATION_FAILED"),
        ({"private": "PRIVATE_TOKEN_OR_SOURCE"}, "VS1B_RAW_VALIDATION_FAILED"),
    ],
)
def test_provider_failure_has_no_candidate_or_private_error_content(inputs, outcome, code):
    result, fake = run(inputs, provider=RecordingFakeProvider(outcome))
    assert_failure(result, fake, code, 1)
    assert "PRIVATE_TOKEN_OR_SOURCE" not in result.model_dump_json()


@pytest.mark.parametrize(
    "case",
    [
        "punctuation",
        "speaker",
        "confidence",
        "evidence",
        "missing_line",
        "narrator_dialogue",
        "inner_voice_dialogue",
    ],
)
def test_fidelity_failures_discard_whole_bundle(inputs, case):
    raw = inputs[3]
    if case == "punctuation":
        raw.blocks[1].text = "门开了"
    elif case == "speaker":
        raw.blocks[1].speaker_id = "char:demo:0002"
    elif case == "confidence":
        raw.blocks[1].confidence = 0.99
    elif case == "evidence":
        raw.blocks[1].source_span_ids = ["src:doc_demo:0:99"]
    elif case == "missing_line":
        raw.blocks.pop()
    else:
        index = 3 if case == "narrator_dialogue" else 4
        raw.blocks[index].block_type = "DIALOGUE"
        raw.blocks[index].speaker_id = "char:demo:0001"
    result, fake = run(inputs)
    assert_failure(result, fake, "VS1B_NORMALIZATION_FAILED", 2 if case == "punctuation" else 1)


def test_whitespace_only_quote_tolerance_preserved(inputs):
    inputs[3].blocks[1].text = " 门 开 了。\n"
    result, _ = run(inputs)
    assert result.outcome == "READY_TO_PUBLISH"
    assert result.candidate.rolebooks[0].scenes[0].core.lines[0].text == " 门 开 了。\n"


def test_no_repair_policy_reports_quote_failure_without_a_second_dispatch(inputs):
    inputs[3].blocks[1].text = 'PRIVATE_QUOTE_MISMATCH'
    before = inputs[3].model_dump_json()
    result, fake = run(inputs, allow_quote_repair=False)
    assert_failure(result, fake, 'VS1B_QUOTE_FIDELITY_FAILED', 1)
    assert result.state.errors[-1].detail == {
        'logical_calls': 1, 'cause_type': 'QuoteFidelityError', 'block_ordinal': 2,
        'quote_rule': 'BOUND_QUOTE_NOT_EXACT',
    }
    assert 'PRIVATE_QUOTE_MISMATCH' not in result.model_dump_json()
    assert inputs[3].model_dump_json() == before


def test_no_repair_policy_does_not_block_valid_first_response(inputs):
    result, fake = run(inputs, allow_quote_repair=False)
    assert result.outcome == 'READY_TO_PUBLISH'
    assert result.logical_calls == len(fake.calls) == 1
    assert result.state.screenplay_artifact_id is None


@pytest.mark.parametrize('policy', [None, 0, 1, 'false'])
def test_no_repair_policy_must_be_boolean(inputs, policy):
    result, fake = run(inputs, allow_quote_repair=policy)
    assert_failure(result, fake, 'SINGLE_SCENE_CONTEXT_INVALID', 0)


def test_derive_exception_has_no_partial_bundle(inputs, monkeypatch):
    def broken(*args):
        raise RuntimeError("PRIVATE_TOKEN_OR_SOURCE")

    monkeypatch.setattr(execution, "derive_rolebook", broken)
    result, fake = run(inputs)
    assert_failure(result, fake, "SINGLE_SCENE_STAGE_FAILED", 1)
    assert result.state.errors[-1].phase is Phase.DERIVE
    assert "PRIVATE_TOKEN_OR_SOURCE" not in result.model_dump_json()


def test_rolebook_drift_fails_verify_and_exposes_only_diagnostics(inputs, monkeypatch):
    original = execution.derive_rolebook

    def drift(screenplay, speaker):
        book = original(screenplay, speaker)
        book.scenes[0].core.lines[0].text = "篡改台词。"
        return book

    monkeypatch.setattr(execution, "derive_rolebook", drift)
    result, fake = run(inputs)
    assert_failure(result, fake, "SINGLE_SCENE_VERIFY_FAILED", 1)
    assert result.state.phase is Phase.VERIFY
    assert result.validation is not None and not result.validation.passed
    assert "ROLEBOOK_LINE_TEXT_MISMATCH" in {i.issue_code for i in result.validation.issues}


def test_warning_is_preserved_but_not_a_failed_report(inputs, monkeypatch):
    original = execution.validate_evidence_integrity

    def warning(**kwargs):
        report = original(**kwargs)
        if kwargs["screenplay"].scenes:
            return ValidationReport(
                issues=[
                    *report.issues,
                    ValidationIssue(
                        issue_code="TEST_WARNING",
                        severity="WARNING",
                        message="Test warning.",
                        affected_ids=[SCENE_ID],
                        repairable=False,
                    ),
                ]
            )
        return report

    monkeypatch.setattr(execution, "validate_evidence_integrity", warning)
    result, _ = run(inputs)
    assert result.outcome == "READY_TO_PUBLISH"
    assert result.candidate.validation.passed
    assert [i.issue_code for i in result.candidate.validation.issues] == [
        "TEST_WARNING", "SOURCE_ORDER_SCOPE_LIMITED",
    ]
    assert result.state.validation_issues == result.candidate.validation.issues


def test_snapshot_isolated_from_callers_mutation_during_provider_await(inputs):
    state, structure, spans, raw = inputs

    class MutatingProvider(RecordingFakeProvider):
        async def generate_json(self, **kwargs):
            structure.dialogues[0].text = "Changed after dispatch."
            structure.dialogues[0].review_status = ReviewStatus.PENDING
            state.structure_artifact_id = "structure:demo:v3"
            spans[1].original_text = "Changed after dispatch."
            return await super().generate_json(**kwargs)

    result, _ = run(inputs, provider=MutatingProvider(raw))
    assert result.outcome == "READY_TO_PUBLISH"
    assert result.candidate.structure_artifact_id == VERSION
    assert result.candidate.rolebooks[0].scenes[0].core.lines[0].text == "门开了。"
    # This intentionally does NOT publish: C must CAS against the now changed input.


def test_cancellation_propagates_for_c_job_cleanup(inputs):
    with pytest.raises(asyncio.CancelledError):
        run(inputs, provider=RecordingFakeProvider(asyncio.CancelledError()))


def test_incomplete_or_false_success_result_cannot_be_constructed(inputs):
    result, _ = run(inputs)
    data = result.model_dump(mode="python")
    data["state"]["lifecycle_status"] = "COMPLETED"
    with pytest.raises(ValidationError):
        SingleSceneExecutionResult.model_validate(data)
    data = result.candidate.model_dump(mode="python")
    data["rolebooks"] = []
    with pytest.raises(ValidationError):
        SingleSceneCandidate.model_validate(data)
    data = result.model_dump(mode="python")
    data["outcome"] = "FAILED"
    with pytest.raises(ValidationError):
        SingleSceneExecutionResult.model_validate(data)


def test_no_dialogue_rolebooks_for_silent_cast(inputs):
    state, structure, spans, raw = inputs
    structure.characters.append(
        structure.characters[0].model_copy(
            update={"id": "char:demo:0003", "canonical_name": "赵"},
        )
    )
    structure.scenes[0].cast_ids.append("char:demo:0003")
    result, _ = run((state, structure, spans, raw))
    assert result.outcome == "READY_TO_PUBLISH"
    assert len(result.candidate.rolebooks) == 2


def test_narration_only_scene_has_no_fabricated_rolebooks(inputs):
    inputs[1].dialogues = inputs[1].dialogues[2:]
    inputs[3].blocks = [inputs[3].blocks[0], *inputs[3].blocks[3:]]
    result, _ = run(inputs)
    assert result.outcome == "READY_TO_PUBLISH"
    assert result.candidate.rolebooks == []
    assert result.candidate.validation.passed


def test_unexpected_normalizer_exception_still_counts_actual_provider_call(inputs, monkeypatch):
    from packages.agent import vs1b

    def broken(*args, **kwargs):
        raise RuntimeError("PRIVATE_TOKEN_OR_SOURCE")

    monkeypatch.setattr(vs1b, "normalize_screenplay_scene", broken)
    result, fake = run(inputs)
    assert_failure(result, fake, "SINGLE_SCENE_STAGE_FAILED", 1)
    assert "PRIVATE_TOKEN_OR_SOURCE" not in result.model_dump_json()


def test_invalid_target_format_rejected_without_provider(inputs):
    result, fake = run(inputs, target_format="   ")
    assert_failure(result, fake, "VS1B_CONTEXT_INVALID", 0)


def test_unexpected_prompt_builder_exception_does_not_invent_a_provider_call(inputs, monkeypatch):
    from packages.prompts import screenplay_generate_v0_1

    def broken(*args, **kwargs):
        raise RuntimeError("PRIVATE_TOKEN_OR_SOURCE")

    monkeypatch.setattr(screenplay_generate_v0_1, "build_messages", broken)
    result, fake = run(inputs)
    assert_failure(result, fake, "SINGLE_SCENE_STAGE_FAILED", 0)
    assert "PRIVATE_TOKEN_OR_SOURCE" not in result.model_dump_json()


def test_helper_cannot_dispatch_a_second_logical_provider_call(inputs, monkeypatch):
    original = execution.run_vs1b_one_scene

    async def repeated(*args, **kwargs):
        await original(*args, **kwargs)
        return await original(*args, **kwargs)

    monkeypatch.setattr(execution, "run_vs1b_one_scene", repeated)
    result, fake = run(inputs)
    assert_failure(result, fake, "VS1B_PROVIDER_FAILED", 1)


def test_result_rejects_cross_run_binding_and_fabricated_result_pointer(inputs):
    result, _ = run(inputs)
    data = result.model_dump(mode="python")
    data["candidate"]["run_id"] = "run:demo:other"
    with pytest.raises(ValidationError):
        SingleSceneExecutionResult.model_validate(data)
    data = result.model_dump(mode="python")
    data["state"]["screenplay_artifact_id"] = "screenplay:demo:invented"
    with pytest.raises(ValidationError):
        SingleSceneExecutionResult.model_validate(data)

from __future__ import annotations

import pytest

from packages.agent import (
    AgentState,
    RunLifecycleStatus,
    accept_dialogue_review,
    prepare_adapt_scene,
)
from packages.domain import (
    Character,
    CorrectionScope,
    CorrectionType,
    DialogueLine,
    EvidenceLevel,
    Phase,
    ReassignSpeakerCorrectionRule,
    ReassignSpeakerPayload,
    ReviewStatus,
    Scene,
    SourceSpan,
    SpeakerType,
    StoryStructure,
)

SCENE = "scene:demo:0001"
LINE = f"line:{SCENE}:0001"
CHAR = "char:demo:0001"
DECISION = "rule:demo:0001"


def context():
    span = SourceSpan(
        id="src:doc:0:0", document_id="doc", chapter_index=0, paragraph_index=0,
        original_text="hello", normalized_text="hello",
    )
    story = StoryStructure(
        characters=[Character(id=CHAR, canonical_name="A")],
        scenes=[Scene(
            id=SCENE, chapter_id="chapter:demo:0001", cast_ids=[CHAR],
            source_span_ids=[span.id], summary="A scene", confidence=0.9,
        )],
        dialogues=[DialogueLine(
            id=LINE, scene_id=SCENE, speaker_id=CHAR, speaker_type=SpeakerType.CHARACTER,
            text="hello", source_span_ids=[span.id], evidence_level=EvidenceLevel.E1,
            confidence=0.6, review_status=ReviewStatus.PENDING,
        )],
    )
    state = AgentState(
        run_id="run:demo:1", project_id="demo", source_artifact_id="source:demo:1",
        structure_artifact_id="structure:demo:v1", phase=Phase.REVIEW,
        lifecycle_status=RunLifecycleStatus.WAITING_REVIEW, pending_review_ids=[LINE],
    )
    return state, story, span


def accept(state, story, **kwargs):
    return accept_dialogue_review(
        state, story, review_id=LINE, decision_id=DECISION,
        expected_speaker_id=kwargs.pop("expected_speaker_id", CHAR), **kwargs,
    )


def rule():
    return ReassignSpeakerCorrectionRule(
        id=DECISION, project_id="demo", type=CorrectionType.REASSIGN_SPEAKER,
        scope=CorrectionScope.DIALOGUE,
        payload=ReassignSpeakerPayload(
            dialogue_line_id=LINE, from_character_id=None, to_character_id=CHAR,
        ),
        affected_ids=[LINE], created_by="reviewer", version=1,
    )


def test_confirmation_survives_json_reload_and_enters_adapt_without_mutation():
    state, story, span = context()
    original = (state.model_dump(), story.model_dump())
    result = accept(state, story)
    assert (state.model_dump(), story.model_dump()) == original
    assert result.structure.dialogues[0].review_status is ReviewStatus.APPROVED
    assert result.structure.dialogues[0].confidence == 0.6
    assert result.state.pending_review_ids == []
    assert result.state.phase is Phase.ADAPT
    assert result.state.lifecycle_status is RunLifecycleStatus.PENDING
    assert result.state.structure_artifact_id is None
    restored_state = AgentState.model_validate_json(result.state.model_dump_json())
    restored_story = StoryStructure.model_validate_json(result.structure.model_dump_json())
    plan = prepare_adapt_scene(
        restored_state, scene=restored_story.scenes[0], structure=restored_story,
        source_spans=[span], target_format="short_drama",
    )
    assert plan.task_status == "READY"


def test_unknown_speaker_requires_correction_then_is_approved():
    state, story, _ = context()
    story.dialogues[0].speaker_id = None
    story.dialogues[0].speaker_type = SpeakerType.UNKNOWN
    with pytest.raises(ValueError, match="cannot be confirmed"):
        accept(state, story, expected_speaker_id=None)
    result = accept(state, story, expected_speaker_id=None, correction=rule())
    line = result.structure.dialogues[0]
    assert line.speaker_id == CHAR
    assert line.speaker_type is SpeakerType.CHARACTER
    assert line.review_status is ReviewStatus.APPROVED
    assert line.text == story.dialogues[0].text
    assert line.source_span_ids == story.dialogues[0].source_span_ids


def test_untracked_pending_line_keeps_review_and_valid_checkpoint():
    state, story, span = context()
    other = story.dialogues[0].model_copy(update={"id": f"line:{SCENE}:0002"})
    story.dialogues.append(other)
    state.pending_review_ids.append("review:alias:1")
    result = accept(state, story)
    assert result.state.pending_review_ids == ["review:alias:1", other.id]
    assert result.state.lifecycle_status is RunLifecycleStatus.WAITING_REVIEW
    restored = AgentState.model_validate_json(result.state.model_dump_json())
    plan = prepare_adapt_scene(
        restored, scene=story.scenes[0], structure=result.structure,
        source_spans=[span], target_format="short_drama",
    )
    assert plan.task_status == "NOT_RUN"
    assert plan.messages is None


def test_previous_outputs_are_invalidated_and_detached():
    state, story, _ = context()
    state.screenplay_artifact_id = "screenplay:demo:v1"
    state.rolebook_artifact_ids = ["rolebook:demo:v1", "rolebook:demo:v1"]
    result = accept(state, story)
    assert result.stale_artifact_ids == ["screenplay:demo:v1", "rolebook:demo:v1"]
    assert result.state.screenplay_artifact_id is None
    assert result.state.rolebook_artifact_ids == []


@pytest.mark.parametrize("change", [
    "foreign_project", "stale_speaker", "duplicate_line", "outside_cast",
    "already_decided", "not_pending", "wrong_line_id", "wrong_correction",
    "duplicate_character", "terminal_run",
])
def test_invalid_acceptance_is_rejected_without_mutating_inputs(change):
    state, story, _ = context()
    kwargs = {}
    if change == "foreign_project":
        state.project_id = "other"
    elif change == "stale_speaker":
        kwargs["expected_speaker_id"] = None
    elif change == "duplicate_line":
        story.dialogues.append(story.dialogues[0].model_copy(deep=True))
    elif change == "outside_cast":
        story.scenes[0].cast_ids = []
    elif change == "already_decided":
        state.correction_rule_ids = [DECISION]
    elif change == "not_pending":
        story.dialogues[0].review_status = ReviewStatus.APPROVED
    elif change == "wrong_line_id":
        story.dialogues[0].scene_id = "scene:demo:0002"
        story.scenes[0].id = "scene:demo:0002"
    elif change == "wrong_correction":
        kwargs["correction"] = rule()
    elif change == "duplicate_character":
        story.characters.append(story.characters[0].model_copy())
    elif change == "terminal_run":
        state.lifecycle_status = RunLifecycleStatus.COMPLETED
    original = (state.model_dump(), story.model_dump())
    with pytest.raises(ValueError):
        accept(state, story, **kwargs)
    assert (state.model_dump(), story.model_dump()) == original


def test_repeat_acceptance_cannot_apply_the_decision_twice():
    state, story, _ = context()
    first = accept(state, story)
    with pytest.raises(ValueError):
        accept(first.state, first.structure)
    assert first.state.correction_rule_ids == [DECISION]

"""Accept a pending dialogue review as one pure structure/state operation."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from packages.agent.corrections import apply_correction, record_correction_resolution
from packages.agent.state import AgentState, RunLifecycleStatus
from packages.domain import (
    Phase,
    ReassignSpeakerCorrectionRule,
    ReviewStatus,
    SpeakerType,
    StoryStructure,
    make_dialogue_line_id,
)


class DialogueReviewAcceptance(BaseModel):
    """In-memory write set; the storage adapter must bind a new structure artifact."""

    model_config = ConfigDict(extra="forbid")

    structure: StoryStructure
    state: AgentState
    stale_artifact_ids: list[str]


def accept_dialogue_review(
    state: AgentState,
    structure: StoryStructure,
    *,
    review_id: str,
    decision_id: str,
    expected_speaker_id: str | None,
    correction: ReassignSpeakerCorrectionRule | None = None,
) -> DialogueReviewAcceptance:
    """Confirm or reassign one pending line, then reconcile all remaining reviews.

    No persistence or Provider call occurs. Duplicate decisions are rejected;
    C's adapter must replay its committed request receipt before invoking this
    function. It must save the returned structure, bind its new artifact ID,
    and commit the state, receipt and stale artifact markers together.
    """

    if state.phase is not Phase.REVIEW or state.lifecycle_status not in {
        RunLifecycleStatus.RUNNING, RunLifecycleStatus.WAITING_REVIEW,
    }:
        raise ValueError("Review acceptance requires an active REVIEW run")
    if not decision_id.strip() or decision_id != decision_id.strip():
        raise ValueError("decision_id must be non-empty and trimmed")
    if decision_id in state.correction_rule_ids:
        raise ValueError("Decision already applied; replay the persisted receipt")
    if review_id not in state.pending_review_ids:
        raise ValueError("Review is not pending in the run")
    lines = [line for line in structure.dialogues if line.id == review_id]
    if len(lines) != 1 or lines[0].review_status is not ReviewStatus.PENDING:
        raise ValueError("Expected one pending canonical dialogue line")
    line = lines[0]
    scenes = [scene for scene in structure.scenes if scene.id == line.scene_id]
    if len(scenes) != 1 or not line.scene_id.startswith(f"scene:{state.project_id}:"):
        raise ValueError("Review scene is ambiguous or belongs to another project")
    suffix = review_id.removeprefix(f"line:{line.scene_id}:")
    if (
        not suffix.isdecimal() or int(suffix) < 1
        or make_dialogue_line_id(line.scene_id, int(suffix)) != review_id
    ):
        raise ValueError("Review line ID does not match its canonical scene")
    if line.speaker_id != expected_speaker_id:
        raise ValueError("Review input changed; reload the current structure")
    if correction is not None:
        if not isinstance(correction, ReassignSpeakerCorrectionRule):
            raise ValueError("Only a speaker correction can resolve a dialogue review")
        if (
            correction.id != decision_id
            or correction.project_id != state.project_id
            or correction.payload.dialogue_line_id != review_id
            or correction.payload.from_character_id != expected_speaker_id
        ):
            raise ValueError("Correction does not match this review decision")
        corrected = apply_correction(structure, correction)
    else:
        corrected = structure.model_copy(deep=True)

    accepted = next(item for item in corrected.dialogues if item.id == review_id)
    if accepted.speaker_type is SpeakerType.CHARACTER:
        characters = [item for item in corrected.characters if item.id == accepted.speaker_id]
        if (
            len(characters) != 1
            or accepted.speaker_id not in scenes[0].cast_ids
            or not accepted.speaker_id.startswith(f"char:{state.project_id}:")
        ):
            raise ValueError("Accepted speaker must be a unique Character in the Scene cast")
    elif accepted.speaker_type is SpeakerType.UNKNOWN or accepted.speaker_id is not None:
        raise ValueError("Unknown or inconsistent speaker cannot be confirmed")
    accepted.review_status = ReviewStatus.APPROVED
    corrected = StoryStructure.model_validate(corrected.model_dump(mode="python"))

    resolved = record_correction_resolution(
        state, review_id=review_id, correction_rule_id=decision_id,
    )
    pending = list(dict.fromkeys([
        *resolved.pending_review_ids,
        *(item.id for item in corrected.dialogues if item.review_status is ReviewStatus.PENDING),
    ]))
    stale = list(dict.fromkeys([
        *([state.screenplay_artifact_id] if state.screenplay_artifact_id else []),
        *state.rolebook_artifact_ids,
    ]))
    data = resolved.model_dump(mode="python")
    data.update(
        pending_review_ids=pending,
        phase=Phase.REVIEW if pending else Phase.ADAPT,
        task=None,
        lifecycle_status=(
            RunLifecycleStatus.WAITING_REVIEW if pending else RunLifecycleStatus.PENDING
        ),
        structure_artifact_id=None,
        screenplay_artifact_id=None,
        rolebook_artifact_ids=[],
    )
    return DialogueReviewAcceptance(
        structure=corrected,
        state=AgentState.model_validate(data),
        stale_artifact_ids=stale,
    )

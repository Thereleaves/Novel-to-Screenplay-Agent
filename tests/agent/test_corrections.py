from __future__ import annotations

from typing import cast

import pytest

from packages.agent import (
    AgentState,
    RunLifecycleStatus,
    apply_correction,
    get_affected_artifacts,
    needs_review,
    next_phase,
    record_correction_resolution,
)
from packages.domain import (
    AliasRemapCorrectionRule,
    AliasRemapPayload,
    Character,
    CorrectionRule,
    CorrectionScope,
    CorrectionType,
    DialogueLine,
    EvidenceLevel,
    Phase,
    ReassignSpeakerCorrectionRule,
    ReassignSpeakerPayload,
    ReviewStatus,
    Scene,
    SpeakerType,
    StoryStructure,
)

PROJECT_ID = "project:demo"
SOURCE_CHARACTER_ID = "char:project:demo:0001"
TARGET_CHARACTER_ID = "char:project:demo:0002"
OTHER_CHARACTER_ID = "char:project:demo:0003"
SCENE_ID = "scene:project:demo:0001"
LINE_ID = "line:scene:project:demo:0001:0001"


def make_structure() -> StoryStructure:
    return StoryStructure(
        characters=[
            Character(
                id=SOURCE_CHARACTER_ID,
                canonical_name="林澈",
                aliases=["小林", "林先生"],
            ),
            Character(
                id=TARGET_CHARACTER_ID,
                canonical_name="苏晚",
                aliases=["苏小姐"],
            ),
            Character(
                id=OTHER_CHARACTER_ID,
                canonical_name="周叔",
                aliases=["老周"],
            ),
        ],
        scenes=[
            Scene(
                id=SCENE_ID,
                chapter_id="chapter:demo:0001",
                source_span_ids=["src:demo:0:0"],
                cast_ids=[SOURCE_CHARACTER_ID, TARGET_CHARACTER_ID],
                summary="两人在巷口相遇。",
                beats=["林澈开口。"],
                confidence=0.9,
            )
        ],
        dialogues=[
            DialogueLine(
                id=LINE_ID,
                scene_id=SCENE_ID,
                speaker_id=SOURCE_CHARACTER_ID,
                speaker_type=SpeakerType.CHARACTER,
                text="你终于来了。",
                emotion="紧张",
                cue_before="雨声渐急。",
                source_span_ids=["src:demo:0:1"],
                evidence_level=EvidenceLevel.E1,
                confidence=0.8,
                review_status=ReviewStatus.PENDING,
            )
        ],
    )


def make_alias_rule(
    *,
    alias: str = "小林",
    from_character_id: str | None = SOURCE_CHARACTER_ID,
    to_character_id: str = TARGET_CHARACTER_ID,
) -> AliasRemapCorrectionRule:
    return AliasRemapCorrectionRule(
        id="rule:project:demo:0001",
        project_id=PROJECT_ID,
        type=CorrectionType.ALIAS_REMAP,
        scope=CorrectionScope.PROJECT,
        payload=AliasRemapPayload(
            alias=alias,
            from_character_id=from_character_id,
            to_character_id=to_character_id,
        ),
        affected_ids=[SOURCE_CHARACTER_ID, TARGET_CHARACTER_ID],
        created_by="reviewer:demo",
        version=1,
    )


def make_speaker_rule(
    *,
    dialogue_line_id: str = LINE_ID,
    from_character_id: str | None = SOURCE_CHARACTER_ID,
    to_character_id: str = TARGET_CHARACTER_ID,
) -> ReassignSpeakerCorrectionRule:
    return ReassignSpeakerCorrectionRule(
        id="rule:project:demo:0002",
        project_id=PROJECT_ID,
        type=CorrectionType.REASSIGN_SPEAKER,
        scope=CorrectionScope.DIALOGUE,
        payload=ReassignSpeakerPayload(
            dialogue_line_id=dialogue_line_id,
            from_character_id=from_character_id,
            to_character_id=to_character_id,
        ),
        affected_ids=[dialogue_line_id],
        created_by="reviewer:demo",
        version=1,
    )


def make_state(**overrides: object) -> AgentState:
    data: dict[str, object] = {
        "run_id": "run:demo:0001",
        "project_id": PROJECT_ID,
        "phase": Phase.REVIEW,
        "lifecycle_status": RunLifecycleStatus.RUNNING,
        "source_artifact_id": "source:project:demo:v1",
        "structure_artifact_id": "structure:project:demo:v1",
    }
    data.update(overrides)
    return AgentState.model_validate(data)


def character(structure: StoryStructure, character_id: str) -> Character:
    return next(item for item in structure.characters if item.id == character_id)


def test_alias_remap_moves_alias_without_mutating_structure_or_ids() -> None:
    structure = make_structure()
    before = structure.model_dump()

    corrected = apply_correction(structure, make_alias_rule())

    assert structure.model_dump() == before
    assert "小林" not in character(corrected, SOURCE_CHARACTER_ID).aliases
    assert character(corrected, TARGET_CHARACTER_ID).aliases == ["苏小姐", "小林"]
    assert [item.id for item in corrected.characters] == [
        item.id for item in structure.characters
    ]
    assert corrected.scenes == structure.scenes
    assert corrected.dialogues == structure.dialogues


def test_alias_remap_without_source_does_not_remove_other_character_alias() -> None:
    structure = make_structure()

    corrected = apply_correction(
        structure, make_alias_rule(from_character_id=None)
    )

    assert "小林" in character(corrected, SOURCE_CHARACTER_ID).aliases
    assert "小林" in character(corrected, TARGET_CHARACTER_ID).aliases


def test_alias_remap_target_already_contains_alias_does_not_duplicate() -> None:
    structure = make_structure()
    character(structure, TARGET_CHARACTER_ID).aliases.append("小林")

    corrected = apply_correction(
        structure, make_alias_rule(from_character_id=None)
    )

    assert character(corrected, TARGET_CHARACTER_ID).aliases.count("小林") == 1


def test_alias_remap_rejects_source_without_alias() -> None:
    with pytest.raises(ValueError, match="does not belong"):
        apply_correction(
            make_structure(),
            make_alias_rule(from_character_id=OTHER_CHARACTER_ID),
        )


def test_alias_remap_rejects_unknown_source_character() -> None:
    with pytest.raises(ValueError, match="unknown source character"):
        apply_correction(
            make_structure(),
            make_alias_rule(from_character_id="char:missing"),
        )


def test_alias_remap_rejects_unknown_target_character() -> None:
    with pytest.raises(ValueError, match="unknown target character"):
        apply_correction(
            make_structure(),
            make_alias_rule(to_character_id="char:missing"),
        )


def test_alias_remap_repeat_application_is_deterministic() -> None:
    rule = make_alias_rule()
    corrected = apply_correction(make_structure(), rule)

    assert apply_correction(corrected, rule) == corrected


def test_reassign_speaker_changes_only_speaker_reference_and_type() -> None:
    structure = make_structure()
    before = structure.model_dump()

    corrected = apply_correction(structure, make_speaker_rule())

    assert structure.model_dump() == before
    line = corrected.dialogues[0]
    assert line.speaker_id == TARGET_CHARACTER_ID
    assert line.speaker_type is SpeakerType.CHARACTER
    assert line.model_dump(exclude={"speaker_id", "speaker_type"}) == (
        structure.dialogues[0].model_dump(exclude={"speaker_id", "speaker_type"})
    )
    assert corrected.characters == structure.characters
    assert corrected.scenes == structure.scenes


def test_reassign_speaker_rejects_source_mismatch() -> None:
    with pytest.raises(ValueError, match="does not match correction source"):
        apply_correction(
            make_structure(),
            make_speaker_rule(from_character_id=OTHER_CHARACTER_ID),
        )


def test_reassign_speaker_rejects_unknown_source_character() -> None:
    with pytest.raises(ValueError, match="unknown source character"):
        apply_correction(
            make_structure(),
            make_speaker_rule(from_character_id="char:missing"),
        )


def test_reassign_speaker_rejects_unknown_dialogue_line() -> None:
    with pytest.raises(ValueError, match="unknown dialogue line"):
        apply_correction(
            make_structure(),
            make_speaker_rule(dialogue_line_id="line:missing"),
        )


def test_reassign_speaker_rejects_unknown_target_character() -> None:
    with pytest.raises(ValueError, match="unknown target character"):
        apply_correction(
            make_structure(),
            make_speaker_rule(to_character_id="char:missing"),
        )


def test_reassign_speaker_repeat_application_is_deterministic() -> None:
    rule = make_speaker_rule()
    corrected = apply_correction(make_structure(), rule)

    assert apply_correction(corrected, rule) == corrected


def test_reassign_speaker_sets_character_type_when_source_is_unspecified() -> None:
    structure = make_structure()
    structure.dialogues[0].speaker_id = None
    structure.dialogues[0].speaker_type = SpeakerType.UNKNOWN

    corrected = apply_correction(
        structure, make_speaker_rule(from_character_id=None)
    )

    assert corrected.dialogues[0].speaker_id == TARGET_CHARACTER_ID
    assert corrected.dialogues[0].speaker_type is SpeakerType.CHARACTER


def test_record_correction_resolution_is_pure_and_records_rule_once() -> None:
    state = make_state(
        pending_review_ids=["review-001", "review-002"],
        correction_rule_ids=["rule:project:demo:0001"],
    )
    before = state.model_dump()

    resolved = record_correction_resolution(
        state,
        review_id="review-001",
        correction_rule_id="rule:project:demo:0001",
    )

    assert state.model_dump() == before
    assert resolved.pending_review_ids == ["review-002"]
    assert resolved.correction_rule_ids == ["rule:project:demo:0001"]
    assert resolved.phase is state.phase
    assert resolved.lifecycle_status is state.lifecycle_status


def test_record_correction_resolution_rejects_unknown_review() -> None:
    with pytest.raises(ValueError, match="pending review not found"):
        record_correction_resolution(
            make_state(pending_review_ids=["review-001"]),
            review_id="review-missing",
            correction_rule_id="rule:project:demo:0001",
        )


def test_multiple_reviews_keep_review_phase() -> None:
    resolved = record_correction_resolution(
        make_state(pending_review_ids=["review-001", "review-002"]),
        review_id="review-001",
        correction_rule_id="rule:project:demo:0001",
    )

    assert needs_review(resolved) is True
    assert next_phase(resolved) is Phase.REVIEW


def test_last_review_correction_advances_review_to_adapt() -> None:
    rule = make_speaker_rule()
    corrected = apply_correction(make_structure(), rule)
    resolved = record_correction_resolution(
        make_state(pending_review_ids=["review-001"]),
        review_id="review-001",
        correction_rule_id=rule.id,
    )

    assert corrected.dialogues[0].speaker_id == TARGET_CHARACTER_ID
    assert resolved.pending_review_ids == []
    assert resolved.correction_rule_ids == [rule.id]
    assert needs_review(resolved) is False
    assert next_phase(resolved) is Phase.ADAPT


def test_affected_artifacts_excludes_source_and_structure() -> None:
    state = make_state()

    assert get_affected_artifacts(state, make_alias_rule()) == []


def test_affected_artifacts_returns_screenplay_only() -> None:
    state = make_state(screenplay_artifact_id="screenplay:project:demo:v1")

    assert get_affected_artifacts(state, make_speaker_rule()) == [
        "screenplay:project:demo:v1"
    ]


def test_affected_artifacts_returns_rolebooks_without_screenplay() -> None:
    state = make_state(rolebook_artifact_ids=["rolebook:one", "rolebook:two"])

    assert get_affected_artifacts(state, make_alias_rule()) == [
        "rolebook:one",
        "rolebook:two",
    ]


def test_affected_artifacts_has_stable_order_and_no_duplicates() -> None:
    state = make_state(
        screenplay_artifact_id="screenplay:project:demo:v1",
        rolebook_artifact_ids=[
            "rolebook:one",
            "screenplay:project:demo:v1",
            "rolebook:two",
            "rolebook:one",
        ],
    )

    assert get_affected_artifacts(state, make_speaker_rule()) == [
        "screenplay:project:demo:v1",
        "rolebook:one",
        "rolebook:two",
    ]


def test_unsupported_rule_is_rejected() -> None:
    unsupported = cast(CorrectionRule, object())

    with pytest.raises(ValueError, match="unsupported correction rule"):
        apply_correction(make_structure(), unsupported)
    with pytest.raises(ValueError, match="unsupported correction rule"):
        get_affected_artifacts(make_state(), unsupported)

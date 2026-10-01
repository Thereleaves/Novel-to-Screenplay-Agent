"""A5.1b mechanics against the merged B Golden fixture without a model call."""

from __future__ import annotations

from packages.agent import StructureCoreNormalizationResult, assemble_story_structure
from packages.agent.dialogue_normalization import (
    RawDialogueLine,
    RawDialogueSet,
    normalize_dialogue_set,
)
from packages.domain import ReviewStatus, SpeakerType, StoryStructure
from scripts.vs0_fixture import load_golden_inputs


def _test_only_raw_projection(lines) -> RawDialogueSet:
    """Project canonical fixture lines to raw shape to test only adapter mechanics."""

    return RawDialogueSet(
        lines=[
            RawDialogueLine(
                text=line.text,
                span_ids=list(line.source_span_ids),
                speaker_id=line.speaker_id,
                speaker_type=line.speaker_type.value,
                evidence_level=line.evidence_level.value,
                confidence=line.confidence,
                cue_before=line.cue_before,
                emotion=line.emotion,
                reasoning="TEST_ONLY_CANONICAL_TO_RAW_PROJECTION",
                review_reason=(
                    "TEST_ONLY pending-review projection"
                    if line.review_status is ReviewStatus.PENDING
                    else None
                ),
            )
            for line in lines
        ]
    )


def test_a5_1b_mechanically_normalizes_and_assembles_latest_golden() -> None:
    inputs = load_golden_inputs()
    expected = inputs.structure
    spans = inputs.document.spans
    expected_before = expected.model_dump(mode="json")
    core = StructureCoreNormalizationResult(
        structure=StoryStructure(
            characters=expected.characters,
            scenes=expected.scenes,
            dialogues=[],
        )
    )
    results = []
    for scene in expected.scenes:
        expected_lines = [line for line in expected.dialogues if line.scene_id == scene.id]
        raw = _test_only_raw_projection(expected_lines)
        first = normalize_dialogue_set(raw, scene, expected.characters, spans)
        second = normalize_dialogue_set(raw, scene, expected.characters, spans)
        assert first == second
        results.append(first)

    assembled = assemble_story_structure(core, results)
    expected_pending = [
        line.id
        for line in expected.dialogues
        if line.review_status is ReviewStatus.PENDING
    ]
    actual_pending = [
        line_id
        for result in results
        for line_id in result.pending_review_ids
    ]
    scene_by_id = {scene.id: scene for scene in assembled.scenes}
    character_ids = {character.id for character in assembled.characters}
    span_ids = {span.id for span in spans}
    speaker_cast_violations = [
        line.id
        for line in assembled.dialogues
        if line.speaker_type is SpeakerType.CHARACTER
        and line.speaker_id not in scene_by_id[line.scene_id].cast_ids
    ]
    invalid_span_references = [
        line.id
        for line in assembled.dialogues
        if not set(line.source_span_ids).issubset(span_ids)
        or not set(line.source_span_ids).issubset(
            scene_by_id[line.scene_id].source_span_ids
        )
    ]

    assert len(assembled.scenes) == 4
    assert len(assembled.dialogues) == len(expected.dialogues) == 173
    assert assembled == expected
    assert assembled.characters == expected.characters
    assert assembled.scenes == expected.scenes
    assert [line.id for line in assembled.dialogues] == [
        line.id for line in expected.dialogues
    ]
    assert actual_pending == expected_pending
    assert speaker_cast_violations == []
    assert invalid_span_references == []
    assert all(
        line.speaker_id is None or line.speaker_id in character_ids
        for line in assembled.dialogues
    )
    assert expected.model_dump(mode="json") == expected_before

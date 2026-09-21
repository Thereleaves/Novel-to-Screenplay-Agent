from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.agent import (
    derive_rolebook,
    validate_evidence_integrity,
    validate_references,
    validate_rolebook_consistency,
)
from packages.domain import (
    CanonicalScreenplay,
    Character,
    DialogueLine,
    Rolebook,
    RolebookLineReference,
    Scene,
    ScreenplayBlock,
    ScreenplayScene,
    SourceSpan,
    StoryStructure,
)

CHAR_A = "char:demo:0001"
CHAR_B = "char:demo:0002"
SCENE_1 = "scene:demo:0001"
SCENE_2 = "scene:demo:0002"
SCREENPLAY_SCENE_1 = "screenplay-scene:demo:0001"
SCREENPLAY_SCENE_2 = "screenplay-scene:demo:0002"
LINE_1 = f"line:{SCENE_1}:0001"
LINE_2 = f"line:{SCENE_1}:0002"
LINE_3 = f"line:{SCENE_1}:0003"
LINE_4 = f"line:{SCENE_2}:0001"


def _span(index: int) -> SourceSpan:
    return SourceSpan(
        id=f"src:demo:0:{index}",
        document_id="demo",
        chapter_index=0,
        paragraph_index=index,
        original_text=f"paragraph {index}",
        normalized_text=f"paragraph {index}",
    )


def _dialogue(
    line_id: str,
    scene_id: str,
    speaker_id: str,
    span_index: int,
    text: str,
) -> DialogueLine:
    return DialogueLine(
        id=line_id,
        scene_id=scene_id,
        speaker_id=speaker_id,
        speaker_type="CHARACTER",
        text=text,
        source_span_ids=[_span(span_index).id],
        evidence_level="E1",
        confidence=1,
        review_status="APPROVED",
    )


def _block(
    ordinal: int,
    scene_id: str,
    *,
    block_type: str,
    text: str,
    span_index: int,
    line_id: str | None = None,
    speaker_id: str | None = None,
) -> ScreenplayBlock:
    return ScreenplayBlock(
        id=f"block:{scene_id}:{ordinal:04d}",
        scene_id=scene_id,
        block_type=block_type,
        line_id=line_id,
        speaker_id=speaker_id,
        text=text,
        source_span_ids=[_span(span_index).id],
        transformation_type="QUOTE" if block_type == "DIALOGUE" else "VISUALIZE",
        confidence=1,
    )


def _artifacts() -> tuple[list[SourceSpan], StoryStructure, CanonicalScreenplay]:
    spans = [_span(index) for index in range(4)]
    structure = StoryStructure(
        characters=[
            Character(id=CHAR_A, canonical_name="A", aliases=["Captain"]),
            Character(id=CHAR_B, canonical_name="B", aliases=["Doctor"]),
        ],
        scenes=[
            Scene(
                id=SCENE_1,
                chapter_id="chapter:demo:0",
                source_span_ids=[span.id for span in spans[:3]],
                cast_ids=[CHAR_A, CHAR_B],
                summary="First scene.",
                confidence=1,
            ),
            Scene(
                id=SCENE_2,
                chapter_id="chapter:demo:0",
                source_span_ids=[spans[3].id],
                cast_ids=[CHAR_A],
                summary="Second scene.",
                confidence=1,
            ),
        ],
        dialogues=[
            _dialogue(LINE_1, SCENE_1, CHAR_A, 0, "A one."),
            _dialogue(LINE_2, SCENE_1, CHAR_B, 1, "B one."),
            _dialogue(LINE_3, SCENE_1, CHAR_A, 2, "A two."),
            _dialogue(LINE_4, SCENE_2, CHAR_A, 3, "A three."),
        ],
    )
    screenplay = CanonicalScreenplay(
        id="screenplay:demo",
        project_id="demo",
        scenes=[
            ScreenplayScene(
                id=SCREENPLAY_SCENE_1,
                source_scene_id=SCENE_1,
                cast_ids=[CHAR_A, CHAR_B],
                blocks=[
                    _block(
                        1,
                        SCREENPLAY_SCENE_1,
                        block_type="ACTION",
                        text="Door opens.",
                        span_index=0,
                    ),
                    _block(
                        2,
                        SCREENPLAY_SCENE_1,
                        block_type="DIALOGUE",
                        text="A one.",
                        span_index=0,
                        line_id=LINE_1,
                        speaker_id=CHAR_A,
                    ),
                    _block(
                        3,
                        SCREENPLAY_SCENE_1,
                        block_type="DIALOGUE",
                        text="B one.",
                        span_index=1,
                        line_id=LINE_2,
                        speaker_id=CHAR_B,
                    ),
                    _block(
                        4,
                        SCREENPLAY_SCENE_1,
                        block_type="DIALOGUE",
                        text="A two.",
                        span_index=2,
                        line_id=LINE_3,
                        speaker_id=CHAR_A,
                    ),
                ],
            ),
            ScreenplayScene(
                id=SCREENPLAY_SCENE_2,
                source_scene_id=SCENE_2,
                cast_ids=[CHAR_A],
                blocks=[
                    _block(
                        1,
                        SCREENPLAY_SCENE_2,
                        block_type="DIALOGUE",
                        text="A three.",
                        span_index=3,
                        line_id=LINE_4,
                        speaker_id=CHAR_A,
                    )
                ],
            ),
        ],
    )
    return spans, structure, screenplay


def _codes(report) -> set[str]:
    return {issue.issue_code for issue in report.issues}


def test_derive_rolebook_copies_lines_order_and_nearest_cues() -> None:
    _, _, screenplay = _artifacts()

    rolebook = derive_rolebook(screenplay, CHAR_A)

    assert rolebook.id == f"rolebook:demo:{CHAR_A}"
    assert [scene.core.scene_id for scene in rolebook.scenes] == [
        SCREENPLAY_SCENE_1,
        SCREENPLAY_SCENE_2,
    ]
    assert [scene.core.scene_order for scene in rolebook.scenes] == [0, 1]
    assert [line.line_id for scene in rolebook.scenes for line in scene.core.lines] == [
        LINE_1,
        LINE_3,
        LINE_4,
    ]
    first_scene_lines = rolebook.scenes[0].core.lines
    assert first_scene_lines[0].text == "A one."
    assert first_scene_lines[0].cue_anchor is not None
    assert first_scene_lines[0].cue_anchor.line_id is None
    assert first_scene_lines[0].cue_anchor.text == "Door opens."
    assert first_scene_lines[1].cue_anchor is not None
    assert first_scene_lines[1].cue_anchor.line_id == LINE_2
    assert first_scene_lines[1].cue_anchor.text == "B one."
    assert rolebook.scenes[1].core.lines[0].cue_anchor is None


def test_derive_rolebook_is_deterministic_and_does_not_mutate_screenplay() -> None:
    _, _, screenplay = _artifacts()
    before = screenplay.model_dump(mode="json")

    first = derive_rolebook(screenplay, CHAR_A)
    second = derive_rolebook(screenplay, CHAR_A)

    assert first == second
    assert screenplay.model_dump(mode="json") == before


def test_derive_rolebook_rejects_missing_or_duplicate_selected_line_id() -> None:
    _, _, screenplay = _artifacts()
    missing = screenplay.model_copy(deep=True)
    missing.scenes[0].blocks[1].line_id = None
    with pytest.raises(ValueError, match="non-empty line_id"):
        derive_rolebook(missing, CHAR_A)

    duplicate = screenplay.model_copy(deep=True)
    duplicate.scenes[0].blocks[3].line_id = LINE_1
    with pytest.raises(ValueError, match="line_id must be unique"):
        derive_rolebook(duplicate, CHAR_A)


def test_reference_validation_passes_for_consistent_artifacts() -> None:
    spans, structure, screenplay = _artifacts()
    rolebooks = [derive_rolebook(screenplay, CHAR_A), derive_rolebook(screenplay, CHAR_B)]

    report = validate_references(
        source_spans=spans,
        structure=structure,
        screenplay=screenplay,
        rolebooks=rolebooks,
    )

    assert report.passed is True
    assert report.issues == []


def test_reference_validation_reports_exact_invalid_ids_and_line_requirements() -> None:
    spans, structure, screenplay = _artifacts()
    broken_structure = structure.model_copy(deep=True)
    broken_structure.scenes[0].cast_ids.append("char:missing")
    broken_structure.scenes[0].cast_ids.remove(CHAR_B)
    broken_structure.dialogues[0].scene_id = "scene:missing"
    broken_structure.dialogues[1].source_span_ids = ["src:demo:0:999"]
    broken_screenplay = screenplay.model_copy(deep=True)
    broken_screenplay.scenes[0].cast_ids.remove(CHAR_B)
    broken_screenplay.scenes[0].blocks[0].scene_id = "screenplay-scene:wrong"
    broken_screenplay.scenes[0].blocks[0].speaker_id = "char:missing"
    broken_screenplay.scenes[0].blocks[1].line_id = None
    broken_screenplay.scenes[0].blocks[3].source_span_ids = ["src:demo:0:999"]

    report = validate_references(
        source_spans=spans,
        structure=broken_structure,
        screenplay=broken_screenplay,
    )

    assert report.passed is False
    assert {
        "UNKNOWN_SCENE_CAST_CHARACTER",
        "UNKNOWN_DIALOGUE_SCENE",
        "UNKNOWN_DIALOGUE_SOURCE_SPAN",
        "DIALOGUE_SPEAKER_NOT_IN_SCENE_CAST",
        "SCREENPLAY_BLOCK_SCENE_MISMATCH",
        "SCREENPLAY_DIALOGUE_LINE_ID_MISSING",
        "UNKNOWN_SCREENPLAY_BLOCK_SPEAKER",
        "UNKNOWN_SCREENPLAY_BLOCK_SOURCE_SPAN",
        "SCREENPLAY_SPEAKER_NOT_IN_CAST",
    } <= _codes(report)


def test_reference_validation_detects_duplicate_ids() -> None:
    spans, structure, screenplay = _artifacts()
    duplicate_structure = structure.model_copy(deep=True)
    duplicate_structure.characters.append(structure.characters[0].model_copy(deep=True))
    duplicate_structure.scenes.append(structure.scenes[0].model_copy(deep=True))
    duplicate_structure.dialogues.append(structure.dialogues[0].model_copy(deep=True))
    duplicate_screenplay = screenplay.model_copy(deep=True)
    duplicate_screenplay.scenes[1].blocks[0].id = screenplay.scenes[0].blocks[0].id

    report = validate_references(
        source_spans=[*spans, spans[0].model_copy(deep=True)],
        structure=duplicate_structure,
        screenplay=duplicate_screenplay,
    )

    assert {
        "DUPLICATE_SOURCE_SPAN_ID",
        "DUPLICATE_CHARACTER_ID",
        "DUPLICATE_SCENE_ID",
        "DUPLICATE_DIALOGUE_LINE_ID",
        "DUPLICATE_SCREENPLAY_BLOCK_ID",
    } <= _codes(report)


def test_alias_ownership_normalizes_whitespace_without_fuzzy_matching() -> None:
    spans, structure, screenplay = _artifacts()
    normalized_conflict = structure.model_copy(deep=True)
    normalized_conflict.characters[0].aliases = ["  Captain\t"]
    normalized_conflict.characters[1].canonical_name = "Captain"
    report = validate_references(
        source_spans=spans,
        structure=normalized_conflict,
        screenplay=screenplay,
    )
    assert "ALIAS_OWNERSHIP_CONFLICT" in _codes(report)

    fuzzy_distinct = structure.model_copy(deep=True)
    fuzzy_distinct.characters[0].aliases = ["Captain"]
    fuzzy_distinct.characters[1].canonical_name = "Captains"
    report = validate_references(
        source_spans=spans,
        structure=fuzzy_distinct,
        screenplay=screenplay,
    )
    assert "ALIAS_OWNERSHIP_CONFLICT" not in _codes(report)


def test_character_name_and_alias_duplicates_use_normalized_whitespace() -> None:
    spans, structure, screenplay = _artifacts()
    duplicated = structure.model_copy(deep=True)
    duplicated.characters[0].canonical_name = "  Same   Name "
    duplicated.characters[1].canonical_name = "Same Name"
    duplicated.characters[0].aliases = ["Captain", " Captain\t"]

    report = validate_references(
        source_spans=spans,
        structure=duplicated,
        screenplay=screenplay,
    )

    assert {
        "DUPLICATE_CANONICAL_NAME",
        "DUPLICATE_CHARACTER_ALIAS",
    } <= _codes(report)


def test_rolebook_consistency_passes_at_full_coverage() -> None:
    _, _, screenplay = _artifacts()
    rolebooks = [derive_rolebook(screenplay, CHAR_A), derive_rolebook(screenplay, CHAR_B)]

    report = validate_rolebook_consistency(screenplay=screenplay, rolebooks=rolebooks)

    assert report.passed is True
    assert report.issues == []


def test_rolebook_consistency_detects_missing_line_text_and_cue_drift() -> None:
    _, _, screenplay = _artifacts()
    rolebook = derive_rolebook(screenplay, CHAR_A).model_copy(deep=True)
    first_scene = rolebook.scenes[0].core
    first_scene.lines[0].text = "drifted"
    first_scene.lines[0].cue_anchor = None
    first_scene.lines = first_scene.lines[:1]
    first_scene.line_ids = first_scene.line_ids[:1]

    report = validate_rolebook_consistency(screenplay=screenplay, rolebooks=[rolebook])

    assert {
        "ROLEBOOK_LINE_MISSING",
        "ROLEBOOK_LINE_ORDER_MISMATCH",
        "ROLEBOOK_LINE_TEXT_MISMATCH",
        "ROLEBOOK_CUE_MISMATCH",
    } <= _codes(report)


def test_rolebook_consistency_detects_extra_and_duplicate_lines() -> None:
    _, _, screenplay = _artifacts()
    rolebook = derive_rolebook(screenplay, CHAR_A).model_copy(deep=True)
    first_scene = rolebook.scenes[0].core
    first_scene.lines.append(first_scene.lines[0].model_copy(deep=True))
    first_scene.line_ids.append(LINE_1)
    first_scene.lines.append(
        RolebookLineReference(line_id="line:extra", text="extra")
    )
    first_scene.line_ids.append("line:extra")

    report = validate_rolebook_consistency(screenplay=screenplay, rolebooks=[rolebook])

    assert {
        "ROLEBOOK_LINE_EXTRA",
        "ROLEBOOK_LINE_DUPLICATED",
        "ROLEBOOK_LINE_ORDER_MISMATCH",
    } <= _codes(report)


def test_evidence_integrity_passes_for_valid_refs_and_justified_addition() -> None:
    spans, structure, screenplay = _artifacts()
    with_addition = screenplay.model_copy(deep=True)
    with_addition.scenes[0].blocks.append(
        ScreenplayBlock(
            id=f"block:{SCREENPLAY_SCENE_1}:0005",
            scene_id=SCREENPLAY_SCENE_1,
            block_type="ACTION",
            text="A new visual beat.",
            source_span_ids=[],
            transformation_type="ADDITION",
            rationale="A shootable transition that adds no plot fact.",
        )
    )

    report = validate_evidence_integrity(
        source_spans=spans,
        structure=structure,
        screenplay=with_addition,
    )

    assert report.passed is True
    assert report.issues == []


def test_domain_rejects_unjustified_evidence_free_block_before_validator() -> None:
    with pytest.raises(ValidationError):
        ScreenplayBlock(
            id="block:invalid",
            scene_id=SCREENPLAY_SCENE_1,
            block_type="ACTION",
            text="Unsupported action.",
            source_span_ids=[],
            transformation_type="ADDITION",
        )


def test_evidence_integrity_detects_missing_unknown_duplicate_and_outside_refs() -> None:
    spans, structure, screenplay = _artifacts()
    broken_structure = structure.model_copy(deep=True)
    broken_structure.dialogues[0].source_span_ids = []
    broken_structure.dialogues[1].source_span_ids = [spans[3].id]
    broken_screenplay = screenplay.model_copy(deep=True)
    broken_screenplay.scenes[0].blocks[0].source_span_ids = [
        spans[3].id,
        spans[3].id,
        "src:demo:0:999",
    ]

    report = validate_evidence_integrity(
        source_spans=spans,
        structure=broken_structure,
        screenplay=broken_screenplay,
    )

    assert report.passed is False
    assert {
        "DIALOGUE_EVIDENCE_MISSING",
        "DIALOGUE_EVIDENCE_OUTSIDE_SCENE",
        "DUPLICATE_SCREENPLAY_EVIDENCE_SPAN",
        "UNKNOWN_SCREENPLAY_EVIDENCE_SPAN",
        "SCREENPLAY_EVIDENCE_OUTSIDE_SCENE",
    } <= _codes(report)


def test_validation_does_not_mutate_inputs() -> None:
    spans, structure, screenplay = _artifacts()
    rolebook: Rolebook = derive_rolebook(screenplay, CHAR_A)
    before = (
        [span.model_dump(mode="json") for span in spans],
        structure.model_dump(mode="json"),
        screenplay.model_dump(mode="json"),
        rolebook.model_dump(mode="json"),
    )

    validate_references(
        source_spans=spans,
        structure=structure,
        screenplay=screenplay,
        rolebooks=[rolebook],
    )
    validate_rolebook_consistency(screenplay=screenplay, rolebooks=[rolebook])
    validate_evidence_integrity(
        source_spans=spans,
        structure=structure,
        screenplay=screenplay,
    )

    assert (
        [span.model_dump(mode="json") for span in spans],
        structure.model_dump(mode="json"),
        screenplay.model_dump(mode="json"),
        rolebook.model_dump(mode="json"),
    ) == before

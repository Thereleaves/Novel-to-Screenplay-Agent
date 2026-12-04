from __future__ import annotations

from copy import deepcopy

import pytest
from pydantic import ValidationError

from packages.agent import StructureCoreNormalizationResult
from packages.agent.dialogue_normalization import (
    AlternativeSpeaker,
    DialogueNormalizationResult,
    RawDialogueLine,
    RawDialogueSet,
    assemble_story_structure,
    normalize_dialogue_set,
)
from packages.domain import (
    Character,
    EvidenceLevel,
    ReviewStatus,
    Scene,
    SourceSpan,
    SpeakerType,
    StoryStructure,
)

SCENE_ID = "scene:proj_test:0001"
ALICE_ID = "char:proj_test:0001"
BOB_ID = "char:proj_test:0002"


@pytest.mark.parametrize('kind', ['CHARACTER', 'UNKNOWN', 'NARRATOR', 'INNER_VOICE'])
def test_invented_placeholder_is_rejected_for_every_speaker_type(kind):
    line = _line('（甲说的话，原文未引出具体内容）', 0,
                 speaker_type=kind, speaker_id=ALICE_ID if kind == 'CHARACTER' else None)
    with pytest.raises(ValueError, match='INVENTED_SPEECH_PLACEHOLDER'):
        _normalize(RawDialogueSet(lines=[line]))


def test_literal_source_discussion_of_missing_text_is_not_rejected():
    text = '原文未引出具体内容'
    spans = [_span(i) for i in range(3)]
    spans[0].normalized_text = f'甲说：“{text}”。'
    spans[0].original_text = spans[0].normalized_text
    result = normalize_dialogue_set(RawDialogueSet(lines=[_line(text, 0)]),
                                    _scene(), _characters(), spans)
    assert result.dialogue_lines[0].text == text


def _span(index: int) -> SourceSpan:
    return SourceSpan(
        id=f"src:doc_test:0:{index}",
        document_id="doc_test",
        chapter_index=0,
        paragraph_index=index,
        original_text=f"paragraph {index}",
        normalized_text=f"paragraph {index}",
    )


def _characters() -> list[Character]:
    return [
        Character(id=ALICE_ID, canonical_name="Alice"),
        Character(id=BOB_ID, canonical_name="Bob"),
    ]


def _scene() -> Scene:
    return Scene(
        id=SCENE_ID,
        chapter_id="chapter:proj_test:0001",
        source_span_ids=[_span(index).id for index in range(3)],
        cast_ids=[ALICE_ID, BOB_ID],
        summary="Two people meet.",
        confidence=0.95,
    )


def _line(
    text: str,
    span_index: int,
    *,
    speaker_id: str | None = ALICE_ID,
    speaker_type: str = "CHARACTER",
    confidence: float = 0.90,
    alternatives: list[AlternativeSpeaker] | None = None,
) -> RawDialogueLine:
    return RawDialogueLine(
        text=text,
        span_ids=[_span(span_index).id],
        speaker_id=speaker_id,
        speaker_type=speaker_type,
        evidence_level="E1",
        confidence=confidence,
        cue_before="A cue.",
        emotion="calm",
        reasoning="Explicit attribution in the source.",
        alternative_speakers=alternatives or [],
        review_reason="Review ambiguous attribution." if alternatives else None,
    )


def _normalize(raw: RawDialogueSet) -> DialogueNormalizationResult:
    return normalize_dialogue_set(
        raw,
        _scene(),
        _characters(),
        [_span(index) for index in range(3)],
    )


def test_valid_raw_dialogue_is_ordered_and_receives_canonical_ids() -> None:
    raw = RawDialogueSet(
        lines=[
            _line("Later", 2, speaker_id=BOB_ID),
            _line("First", 0),
            _line("Same span second", 0, speaker_id=BOB_ID),
        ]
    )
    before = deepcopy(raw.model_dump(mode="json"))

    first = _normalize(raw)
    second = _normalize(raw)

    assert first == second
    assert raw.model_dump(mode="json") == before
    assert [line.text for line in first.dialogue_lines] == [
        "First",
        "Same span second",
        "Later",
    ]
    assert [line.id for line in first.dialogue_lines] == [
        f"line:{SCENE_ID}:0001",
        f"line:{SCENE_ID}:0002",
        f"line:{SCENE_ID}:0003",
    ]
    assert all(line.scene_id == SCENE_ID for line in first.dialogue_lines)
    assert first.pending_review_ids == []


def test_raw_model_rejects_fake_ids_scene_links_and_raw_review_status() -> None:
    payload = _line("Hello", 0).model_dump()
    payload.update(
        {
            "id": "line:model:9999",
            "scene_id": "scene:model:9999",
            "review_status": "NOT_REQUIRED",
        }
    )

    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        RawDialogueLine.model_validate(payload)


def test_raw_model_requires_reasoning_and_rejects_type_coercion() -> None:
    payload = _line("Hello", 0).model_dump()
    payload["reasoning"] = "  "
    with pytest.raises(ValidationError, match="non-blank"):
        RawDialogueLine.model_validate(payload)

    payload = _line("Hello", 0).model_dump()
    payload["text"] = 123
    with pytest.raises(ValidationError, match="valid string"):
        RawDialogueLine.model_validate(payload)


def test_character_speaker_policy_and_confidence_review_routing() -> None:
    result = _normalize(
        RawDialogueSet(
            lines=[
                _line("Certain", 0, confidence=0.70),
                _line("Needs review", 1, speaker_id=BOB_ID, confidence=0.69),
            ]
        )
    )

    assert [line.speaker_type for line in result.dialogue_lines] == [
        SpeakerType.CHARACTER,
        SpeakerType.CHARACTER,
    ]
    assert [line.review_status for line in result.dialogue_lines] == [
        ReviewStatus.NOT_REQUIRED,
        ReviewStatus.PENDING,
    ]
    assert result.pending_review_ids == [f"line:{SCENE_ID}:0002"]


def test_character_without_speaker_is_rejected() -> None:
    with pytest.raises(ValueError, match="CHARACTER requires speaker_id"):
        _normalize(
            RawDialogueSet(
                lines=[_line("Unknown", 0, speaker_id=None, speaker_type="CHARACTER")]
            )
        )


def test_speaker_outside_scene_cast_is_rejected_without_cast_expansion() -> None:
    with pytest.raises(ValueError, match="not in scene.cast_ids"):
        _normalize(
            RawDialogueSet(
                lines=[_line("Intruder", 0, speaker_id="char:proj_test:9999")]
            )
        )


def test_unknown_speaker_is_pending_and_keeps_final_line_id() -> None:
    result = _normalize(
        RawDialogueSet(
            lines=[
                _line(
                    "Who said this?",
                    0,
                    speaker_id=None,
                    speaker_type="UNKNOWN",
                    confidence=0.20,
                )
            ]
        )
    )

    line = result.dialogue_lines[0]
    assert line.speaker_id is None
    assert line.speaker_type is SpeakerType.UNKNOWN
    assert line.review_status is ReviewStatus.PENDING
    assert result.pending_review_ids == [line.id]


@pytest.mark.parametrize("speaker_type", ["NARRATOR", "INNER_VOICE"])
def test_low_confidence_non_character_speaker_requires_review(speaker_type: str) -> None:
    result = _normalize(
        RawDialogueSet(
            lines=[
                _line(
                    "Narrative voice",
                    0,
                    speaker_id=None,
                    speaker_type=speaker_type,
                    confidence=0.10,
                )
            ]
        )
    )

    assert result.dialogue_lines[0].review_status is ReviewStatus.PENDING
    assert result.pending_review_ids == [result.dialogue_lines[0].id]
    assert 'NON_CHARACTER_LOW_CONFIDENCE' in result.review_payloads[0].source_form_review_reasons


@pytest.mark.parametrize("speaker_type", ["UNKNOWN", "NARRATOR", "INNER_VOICE"])
def test_non_character_with_speaker_id_is_rejected(speaker_type: str) -> None:
    with pytest.raises(ValueError, match="requires speaker_id to be null"):
        _normalize(
            RawDialogueSet(
                lines=[_line("Invalid", 0, speaker_type=speaker_type)]
            )
        )


def test_unknown_and_out_of_scene_source_spans_are_rejected() -> None:
    unknown = _line("Unknown source", 0)
    unknown.span_ids = ["src:doc_test:0:99"]
    with pytest.raises(ValueError, match="unknown SourceSpan"):
        _normalize(RawDialogueSet(lines=[unknown]))

    outside = _line("Outside scene", 0)
    outside.span_ids = ["src:doc_test:0:3"]
    with pytest.raises(ValueError, match="outside current Scene"):
        normalize_dialogue_set(
            RawDialogueSet(lines=[outside]),
            _scene(),
            _characters(),
            [_span(index) for index in range(4)],
        )


def test_multi_span_evidence_must_be_unique_and_source_ordered() -> None:
    duplicate = _line("Duplicate", 0)
    duplicate.span_ids = [_span(0).id, _span(0).id]
    with pytest.raises(ValueError, match="must be unique"):
        _normalize(RawDialogueSet(lines=[duplicate]))

    reversed_line = _line("Reversed", 0)
    reversed_line.span_ids = [_span(1).id, _span(0).id]
    with pytest.raises(ValueError, match="must follow source order"):
        _normalize(RawDialogueSet(lines=[reversed_line]))


def test_raw_only_metadata_is_stripped_from_canonical_dialogue() -> None:
    result = _normalize(
        RawDialogueSet(
            lines=[
                _line(
                    "Ambiguous",
                    0,
                    speaker_id=None,
                    speaker_type="UNKNOWN",
                    confidence=0.30,
                    alternatives=[
                        AlternativeSpeaker(character_id=ALICE_ID, probability=0.6),
                        AlternativeSpeaker(character_id=BOB_ID, probability=0.4),
                    ],
                )
            ]
        )
    )

    canonical = result.dialogue_lines[0].model_dump()
    assert "alternative_speakers" not in canonical
    assert "review_reason" not in canonical
    assert "reasoning" not in canonical
    assert result.review_payloads[0].line_id == result.dialogue_lines[0].id
    assert [item.character_id for item in result.review_payloads[0].alternatives] == [
        ALICE_ID,
        BOB_ID,
    ]


def test_alternative_speaker_outside_scene_cast_is_rejected() -> None:
    with pytest.raises(ValueError, match=r"alternative_speakers\[0\].*scene.cast_ids"):
        _normalize(
            RawDialogueSet(
                lines=[
                    _line(
                        "Ambiguous",
                        0,
                        speaker_id=None,
                        speaker_type="UNKNOWN",
                        alternatives=[
                            AlternativeSpeaker(
                                character_id="char:proj_test:9999",
                                probability=1.0,
                            )
                        ],
                    )
                ]
            )
        )


def test_assembly_preserves_core_and_validates_story_structure() -> None:
    characters = _characters()
    scene = _scene()
    core = StructureCoreNormalizationResult(
        structure=StoryStructure(characters=characters, scenes=[scene], dialogues=[]),
        pending_review_ids=[ALICE_ID],
    )
    result = _normalize(RawDialogueSet(lines=[_line("Hello", 0)]))
    before = core.model_dump(mode="json")

    assembled = assemble_story_structure(core, [result])

    assert core.model_dump(mode="json") == before
    assert assembled.characters == characters
    assert assembled.scenes == [scene]
    assert assembled.dialogues == result.dialogue_lines
    assert assembled.schema_version == "0.1"
    assert StoryStructure.model_validate(assembled.model_dump()) == assembled


def test_assembly_requires_exactly_one_result_for_each_canonical_scene() -> None:
    core = StructureCoreNormalizationResult(
        structure=StoryStructure(characters=_characters(), scenes=[_scene()], dialogues=[])
    )
    with pytest.raises(ValueError, match="missing dialogue result"):
        assemble_story_structure(core, [])

    result = _normalize(RawDialogueSet(lines=[]))
    with pytest.raises(ValueError, match="duplicate dialogue result"):
        assemble_story_structure(core, [result, result])


def test_assembly_rejects_prepopulated_core_dialogue() -> None:
    result = _normalize(RawDialogueSet(lines=[_line("Hello", 0)]))
    core = StructureCoreNormalizationResult(
        structure=StoryStructure(
            characters=_characters(),
            scenes=[_scene()],
            dialogues=result.dialogue_lines,
        )
    )

    with pytest.raises(ValueError, match="must not already contain dialogues"):
        assemble_story_structure(core, [result])


def test_canonical_field_semantics_are_mapped_exactly() -> None:
    result = _normalize(RawDialogueSet(lines=[_line("Hello", 0)]))
    line = result.dialogue_lines[0]

    assert line.text == "Hello"
    assert line.source_span_ids == [_span(0).id]
    assert line.evidence_level is EvidenceLevel.E1
    assert line.confidence == 0.90
    assert line.emotion == "calm"
    assert line.cue_before == "A cue."

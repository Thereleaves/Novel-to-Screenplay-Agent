"""Source-only conflict checks: bounded syntax, no model reasoning authority."""
from copy import deepcopy

import pytest

from packages.agent.dialogue_normalization import (
    RawDialogueLine,
    RawDialogueSet,
    assemble_story_structure,
    normalize_dialogue_set,
)
from packages.agent.speaker_evidence import explicit_speaker_ids
from packages.agent.structure_normalization import StructureCoreNormalizationResult
from packages.domain import Character, Scene, SourceSpan, StoryStructure

A, B = "char:p:0001", "char:p:0002"
CAST = [Character(id=A, canonical_name="孟禾"), Character(id=B, canonical_name="周岑", aliases=["小周", "他"])]


@pytest.mark.parametrize("source,expected", [
    ('“现在两颗都在这里。”周岑说。孟禾将镊子放下。', {B}),
    ('周岑说：“现在两颗都在这里。”', {B}),
    ('周岑问：“现在两颗都在这里。”', {B}),
    ('“现在两颗都在这里。”小周回答。', {B}),
    ('小周喊道：「现在两颗都在这里。」', {B}),
    ('周岑说："现在两颗都在这里。"', {B}),
    ('周岑没有说：“现在两颗都在这里。”', set()),
    ('“现在两颗都在这里。”他回答。', set()),
    ('孟禾问周岑：“现在两颗都在这里。”', set()),
    ('孟禾对周岑说：“现在两颗都在这里。”', set()),
    ('孟禾周岑说：“现在两颗都在这里。”', set()),
    ('“现在两颗都在这里。”周岑说的是另一件事。', set()),
    ('“现在两颗都在这里。”周岑说：“还有三颗。”', set()),
    ('“现在两颗都在这里。”周岑说，“还有三颗。”', set()),
    ('周岑说：“她昨天说过‘现在两颗都在这里。’”', set()),
    ('周岑说：“她昨天说过「现在两颗都在这里。」”', set()),
    ('孟禾说：“现在两颗都在这里。”\n周岑说：“现在两颗都在这里。”', set()),
    ('周岑说：“现在两颗都在这里。”后来她说：“未结束', set()),
    ('木牌上写着“现在两颗都在这里。”', set()),
])
def test_exact_named_cues_only(source, expected):
    assert explicit_speaker_ids("现在两颗都在这里。", [source], CAST, {A, B}) == expected


def test_alias_ambiguity_outside_cast_and_punctuation_do_not_guess():
    source = '“你好。”小周说。'
    ambiguous = [CAST[0].model_copy(update={"aliases": ["小周"]}), CAST[1]]
    assert not explicit_speaker_ids("你好。", [source], ambiguous, {B})
    assert not explicit_speaker_ids("你好。", [source], CAST, {A})
    assert not explicit_speaker_ids("你好！", [source], CAST, {A, B})
    assert explicit_speaker_ids("你 好。", [source], CAST, {A, B}) == {B}


@pytest.mark.parametrize("speaker,expected_review", [(A, "PENDING"), (B, "NOT_REQUIRED")])
def test_high_confidence_conflict_preserves_output_and_assembles(speaker, expected_review):
    span = SourceSpan(id="src:d:0:0", document_id="d", chapter_index=0, paragraph_index=0,
                      original_text='“现在两颗都在这里。”周岑说。',
                      normalized_text='“现在两颗都在这里。”周岑说。')
    scene = Scene(id="scene:p:0001", chapter_id="chapter:p:0001", source_span_ids=[span.id],
                  cast_ids=[A, B], summary="修表", confidence=0.95)
    raw = RawDialogueSet(lines=[RawDialogueLine(
        text="现在两颗都在这里。", span_ids=[span.id], speaker_id=speaker,
        speaker_type="CHARACTER", evidence_level="E1", confidence=0.95,
        reasoning="任意说明，不作为归属证据。",
    )])
    before = deepcopy(raw.model_dump())
    result = normalize_dialogue_set(raw, scene, CAST, [span])
    line = result.dialogue_lines[0]
    assert line.review_status.value == expected_review
    assert line.speaker_id == speaker and line.confidence == 0.95
    assert raw.model_dump() == before
    assert result.review_payloads[0].source_attribution_conflict is (speaker == A)
    if speaker == A:
        assert result.pending_review_ids == [line.id]
        assert result.review_payloads[0].review_reason.startswith("SOURCE_SPEAKER_CONFLICT")
    core = StructureCoreNormalizationResult(structure=StoryStructure(characters=CAST, scenes=[scene]))
    assert assemble_story_structure(core, [result]).dialogues == [line]
    if speaker == A:
        result.review_payloads[0].source_attribution_conflict = False
        with pytest.raises(ValueError, match="inconsistent review_status"):
            assemble_story_structure(core, [result])


def test_reasoning_does_not_trigger_speaker_guard_but_unverified_thought_needs_review():
    span = SourceSpan(id="src:d:0:0", document_id="d", chapter_index=0, paragraph_index=0,
                      original_text='“你好。”', normalized_text='“你好。”')
    scene = Scene(id="scene:p:0001", chapter_id="chapter:p:0001", source_span_ids=[span.id],
                  cast_ids=[A, B], summary="问候", confidence=0.95)
    for kind, speaker, status in [("CHARACTER", A, "NOT_REQUIRED"),
                                  ("UNKNOWN", None, "PENDING"),
                                  ("NARRATOR", None, "NOT_REQUIRED"),
                                  ("INNER_VOICE", None, "PENDING")]:
        raw = RawDialogueSet(lines=[RawDialogueLine(
            text="你好。", span_ids=[span.id], speaker_id=speaker, speaker_type=kind,
            evidence_level="E1", confidence=0.99, reasoning="周岑说，明确指向周岑。",
        )])
        result = normalize_dialogue_set(raw, scene, CAST, [span])
        assert result.dialogue_lines[0].review_status.value == status
        assert not result.review_payloads[0].source_attribution_conflict


def test_written_label_and_actual_speech_are_not_conflated():
    assert not explicit_speaker_ids("请勿倚靠。", ['木牌上写着“请勿倚靠。”'], CAST, {A, B})
    assert explicit_speaker_ids("请勿倚靠。", ['周岑说：“请勿倚靠。”'], CAST, {A, B}) == {B}

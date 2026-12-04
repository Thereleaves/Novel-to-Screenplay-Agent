"""Contrastive source-form regressions; no model or network calls."""
from copy import deepcopy

import pytest

from packages.agent.dialogue_normalization import (
    DialogueNormalizationResult,
    RawDialogueSet,
    assemble_story_structure,
    normalize_dialogue_set,
)
from packages.agent.dialogue_source_form import reported_subject_was_cut, source_form_review_reasons
from packages.agent.structure_normalization import StructureCoreNormalizationResult
from packages.domain import StoryStructure
from tests.agent.test_dialogue_normalization import _characters, _line, _scene, _span


@pytest.mark.parametrize('source', [
    '掌柜又说我干不了这事。', '班长说他干不了这事。', '她表示我们干不了这事。',
    '经理提到他们干不了这事。',
])
def test_reported_subject_fragment_is_rejected(source):
    assert reported_subject_was_cut('干不了这事。', [source])


@pytest.mark.parametrize('source', [
    '掌柜说：“干不了这事。”', '掌柜说：「干不了这事。」', '掌柜说：『干不了这事。』',
    '掌柜说："干不了这事。"', '她说：“掌柜又说我干不了这事。”',
    '她说：干不了这事。', '她说道，干不了这事。', '她心想，干不了这事。',
    '掌柜又说我干不了这事。她说：“干不了这事。”',  # Ambiguous occurrence: abstain.
    '“掌柜又说我干不了这事。',  # Broken quotation: abstain.
])
def test_do_not_reject_direct_speech_thought_or_ambiguous_occurrence(source):
    assert not reported_subject_was_cut('干不了这事。', [source])


@pytest.mark.parametrize('kind', ['CHARACTER', 'NARRATOR', 'INNER_VOICE', 'UNKNOWN'])
def test_cannot_bypass_fragment_guard_by_model_label_or_confidence(kind):
    source = '经理说他做不到。'
    span = _span(0).model_copy(update={'original_text': source, 'normalized_text': source})
    raw = RawDialogueSet(lines=[_line('做不到。', 0, speaker_type=kind,
        speaker_id=_characters()[0].id if kind == 'CHARACTER' else None, confidence=1.0)])
    raw.lines[0].cue_before = '经理说道：“'
    before = deepcopy(raw.model_dump())
    with pytest.raises(ValueError, match='REPORTED_SPEECH_SUBJECT_TRUNCATED'):
        normalize_dialogue_set(raw, _scene(), _characters(), [span, _span(1), _span(2)])
    assert raw.model_dump() == before


@pytest.mark.parametrize('prefix', ['她心想，', '他暗想', '我想，', '她在心里想：', '她默念：“', '她想道：「'])
def test_source_anchored_thought_is_not_flagged(prefix):
    closing = '”' if '“' in prefix else '」' if '「' in prefix else ''
    assert not source_form_review_reasons('不能放弃。', 'INNER_VOICE', 'E1', 0.95,
                                         [prefix + '不能放弃。' + closing])


@pytest.mark.parametrize('source', ['她说：“我想，不能放弃。”', '她说：“他心想：不能放弃。”',
                                     '她心想：“不能放弃。'])
def test_spoken_thinking_phrase_and_unbalanced_quote_do_not_verify_inner_voice(source):
    assert source_form_review_reasons('不能放弃。', 'INNER_VOICE', 'E1', 0.95, [source]) == [
        'INNER_VOICE_SOURCE_CUE_UNVERIFIED']


def test_inner_voice_cue_must_be_in_source_not_model_reasoning():
    source = '他说了几句；这回都是含混的字眼。'
    assert source_form_review_reasons('这回都是含混的字眼。', 'INNER_VOICE', 'E5', 0.99,
                                     [source]) == ['NON_CHARACTER_INFERRED_TYPE', 'INNER_VOICE_SOURCE_CUE_UNVERIFIED']
    assert source_form_review_reasons('这回都是含混的字眼。', 'NARRATOR', 'E1', 0.95, [source]) == []
    assert source_form_review_reasons('这回都是含混的字眼。', 'NARRATOR', 'E5', 0.5, [source]) == [
        'NON_CHARACTER_LOW_CONFIDENCE', 'NON_CHARACTER_INFERRED_TYPE']


def test_unquoted_speech_can_be_direct_but_say_comma_is_reviewable():
    for source in ['甲说：明天见。', '甲说道，明天见。', '甲回答：明天见。', '甲说：“明天见。”']:
        assert not source_form_review_reasons('明天见。', 'CHARACTER', 'E1', 0.95, [source])
    assert source_form_review_reasons('明天见。', 'CHARACTER', 'E1', 0.95, ['甲说，明天见。']) == [
        'UNQUOTED_SPEECH_FORM_UNVERIFIED']


def test_pending_type_preserves_original_and_assembly_rejects_stripped_reason():
    source = '他说了几句；这回都是含混的字眼。'
    span = _span(0).model_copy(update={'original_text': source, 'normalized_text': source})
    line = _line('这回都是含混的字眼。', 0, speaker_type='INNER_VOICE', speaker_id=None)
    line.evidence_level = 'E5'
    line.cue_before = '我心想'  # Fabricated cue must not suppress the gate.
    raw = RawDialogueSet(lines=[line])
    before = deepcopy(raw.model_dump())
    result = normalize_dialogue_set(raw, _scene(), _characters(), [span, _span(1), _span(2)])
    assert result.pending_review_ids == [result.dialogue_lines[0].id]
    assert raw.model_dump() == before
    core = StructureCoreNormalizationResult(structure=StoryStructure(characters=_characters(), scenes=[_scene()]))
    restored = DialogueNormalizationResult.model_validate_json(result.model_dump_json())
    assert assemble_story_structure(core, [restored]).dialogues[0].review_status.value == 'PENDING'
    restored.review_payloads[0].source_form_review_reasons = []
    with pytest.raises(ValueError, match='inconsistent review_status'):
        assemble_story_structure(core, [restored])


def test_old_payload_encoding_is_unchanged():
    raw = RawDialogueSet(lines=[_line('未定位的旧合成文字', 0)])
    result = normalize_dialogue_set(raw, _scene(), _characters(), [_span(i) for i in range(3)])
    assert 'source_form_review_reasons' not in result.model_dump()['review_payloads'][0]
    assert DialogueNormalizationResult.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize('prefix', ['自己想，', '她自己想：', '他停下来。自己想，', '我自己想：“'])
def test_reflexive_thought_requires_explicit_adjacent_source_marker(prefix):
    suffix = '”' if '“' in prefix else ''
    assert source_form_review_reasons('不能放弃。', 'INNER_VOICE', 'E1', .95,
                                     [prefix + '不能放弃。' + suffix]) == []


@pytest.mark.parametrize('source', [
    '她说：“自己想，不能放弃。”', '她说：“先等一等。自己想，不能放弃。”',
    '不是自己想，不能放弃。', '假如自己想，不能放弃。', '别人让自己想，不能放弃。',
    '自己想象，不能放弃。', '自己想要，不能放弃。', '自己想不能放弃。',
    '自己想：“不能放弃。', '自己想，不能放弃。她说：“不能放弃。”',
    '自己想，明天再说。不能放弃。',
])
def test_reflexive_cue_does_not_accept_spoken_negated_hypothetical_or_ambiguous_text(source):
    assert 'INNER_VOICE_SOURCE_CUE_UNVERIFIED' in source_form_review_reasons(
        '不能放弃。', 'INNER_VOICE', 'E1', .95, [source])


def test_reflexive_cue_neither_assigns_owner_nor_removes_other_review_reasons():
    source = '自己想，不能放弃。'
    line = _line('不能放弃。', 0, speaker_type='INNER_VOICE', speaker_id=None)
    line.evidence_level, line.confidence = 'E5', .65
    raw = RawDialogueSet(lines=[line])
    span = _span(0).model_copy(update={'original_text': source, 'normalized_text': source})
    before = raw.model_dump()
    result = normalize_dialogue_set(raw, _scene(), _characters(), [span, _span(1), _span(2)])
    assert raw.model_dump() == before
    assert result.dialogue_lines[0].speaker_id is None
    assert result.dialogue_lines[0].speaker_type.value == 'INNER_VOICE'
    assert result.pending_review_ids == [result.dialogue_lines[0].id]
    assert result.review_payloads[0].source_form_review_reasons == [
        'NON_CHARACTER_LOW_CONFIDENCE', 'NON_CHARACTER_INFERRED_TYPE']

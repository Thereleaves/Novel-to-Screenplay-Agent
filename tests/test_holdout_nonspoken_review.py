from types import SimpleNamespace

import pytest

from packages.agent.dialogue_form_review import DialogueFormDecision
from scripts import review_holdout_nonspoken_successor as runner


def values():
    line = SimpleNamespace(id='line:scene:p:0001:0001', text='此事令人不安。',
        source_span_ids=['src:d:0:0'], speaker_type=SimpleNamespace(value='INNER_VOICE'),
        speaker_id=None, review_status=SimpleNamespace(value='PENDING'),
        model_dump=lambda **kwargs: {'id': 'line:scene:p:0001:0001', 'text': '此事令人不安。'})
    spans = [SimpleNamespace(id='src:d:0:0', normalized_text='我想，此事令人不安。')]
    return line, spans


def test_decision_retains_full_source_and_explicit_nonspoken_form():
    line, spans = values()
    decision = runner.make_decision(line, spans, cue='我想，', reason='原文心理叙述，不是现场人物说话。', index=1)
    parsed = DialogueFormDecision.model_validate(decision)
    assert parsed.target_form == 'NON_SPOKEN_REFERENCE'
    assert parsed.citations[0].quote == spans[0].normalized_text
    assert line.text == '此事令人不安。'


@pytest.mark.parametrize('change', ['type', 'speaker', 'approved', 'text', 'cue'])
def test_changed_source_or_line_is_not_reviewed(change):
    line, spans = values()
    if change == 'type':
        line.speaker_type.value = 'CHARACTER'
    elif change == 'speaker':
        line.speaker_id = 'char:p:0001'
    elif change == 'approved':
        line.review_status.value = 'APPROVED'
    elif change == 'text':
        line.text = '新增台词'
    elif change == 'cue':
        spans[0].normalized_text = '他说，此事令人不安。'
    with pytest.raises(ValueError, match='NON_SPOKEN_REVIEW_SOURCE_OR_LINE_CHANGED'):
        runner.make_decision(line, spans, cue='我想，', reason='不得自动放行变化来源。', index=1)


def test_parent_change_blocks_all_work(monkeypatch):
    monkeypatch.setattr(runner, 'sha', lambda path: 'changed')
    with pytest.raises(ValueError, match='PARENT_EVIDENCE_CHANGED'):
        runner.execute(save=True)

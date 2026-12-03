"""Offline checks; private full-source evidence is optional in a clean CI checkout."""
from copy import deepcopy

import pytest

from scripts.review_natural_10k_performance import EDITS, prepare, validate_actions
from scripts.run_natural_10k_final import DIRECTORY, FinalBudget, sha


@pytest.fixture
def minimal():
    block = {'id': 'b1', 'scene_id': 's1', 'text': '他开门。', 'block_type': 'ACTION', 'source_span_ids': ['p1']}
    state = {'generation_result': {'candidate': {'screenplay': {'scenes': [{'blocks': [block]}]}}},
             'source_spans': [{'id': 'p1', 'normalized_text': '他开门。'}]}
    actions = [{'block_id': 'b1', 'scene_id': 's1', 'before': '他开门。', 'text': '【本场动作】他开门。',
                'note': '明确保留原动作', 'citations': [{'span_id': 'p1', 'quote': '他开门。'}]}]
    return state, actions


def test_valid_edit_does_not_mutate_candidate(minimal):
    state, actions = minimal
    original = deepcopy(state)
    validate_actions(state, actions)
    assert state == original


@pytest.mark.parametrize('damage', ['missing', 'duplicate', 'before', 'scene', 'foreign', 'quote', 'empty', 'note'])
def test_reject_unbound_editorial_actions(minimal, damage):
    state, actions = minimal
    if damage == 'missing': actions.clear()
    elif damage == 'duplicate': actions.append(deepcopy(actions[0]))
    elif damage == 'before': actions[0]['before'] = '旧候选不同。'
    elif damage == 'scene': actions[0]['scene_id'] = 's2'
    elif damage == 'foreign': actions[0]['citations'][0]['span_id'] = 'p2'
    elif damage == 'quote': actions[0]['citations'][0]['quote'] = '他笑了。'
    elif damage == 'empty': actions[0]['text'] = '  '
    else: actions[0]['note'] = ''
    with pytest.raises(ValueError): validate_actions(state, actions)


def test_explicit_rejections_are_not_generic_pronoun_replacement():
    assert '连殳的祖母' in EDITS['0003:0002']
    assert '魏连殳想着' in EDITS['0017:0034']
    assert '申飞记起连殳' in EDITS['0019:0009']
    assert '原话' not in EDITS['0009:0015']
    assert '他旋好了' not in EDITS['0019:0002']
    assert '不是确认的原因' in EDITS['0024:0006']
    assert '不能把此猜想演成死亡事实' in EDITS['0024:0008']


@pytest.mark.skipif(not (DIRECTORY / 'performance-draft.json').is_file(), reason='private real-model evidence not in Git')
def test_real_final_edits_preserve_checkpoint_budget_and_dialogue():
    before = FinalBudget(DIRECTORY / 'budget.sqlite').status()
    hashes = {p: sha(p) for p in DIRECTORY.glob('*.sqlite')}
    state, receipt = prepare()
    assert receipt['dialogue_text_speaker_order'] == 'PASS'
    assert (receipt['spoken_records'], receipt['nonspoken_records']) == (76, 7)
    assert receipt['narrative_decisions'] == 181
    assert len(receipt['reviewed_citation_narrowing']) == 1
    assert state['performance_review']['reviewer'] == 'AGENT'
    assert not receipt['human_signoff'] and not receipt['published']
    assert all(sha(p) == digest for p, digest in hashes.items())
    assert FinalBudget(DIRECTORY / 'budget.sqlite').status() == before

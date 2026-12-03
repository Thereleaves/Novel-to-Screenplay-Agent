from copy import deepcopy

import pytest

from packages.agent.rehearsal_projection import project_rehearsal, state_digest


@pytest.fixture
def sample():
    blocks = [{'id': 'b1', 'scene_id': 's1', 'block_type': 'ACTION', 'text': '他从前失业。'},
              {'id': 'b2', 'scene_id': 's1', 'block_type': 'DIALOGUE',
               'speaker_id': 'c1', 'text': '请坐。'}]
    state = {'generation_result': {'candidate': {'screenplay': {'scenes': [
        {'id': 's1', 'blocks': blocks}]}}}}
    plan = {'parent_sha256': state_digest(state), 'scene_ids': ['s1'], 'decisions': [
        {'block_id': b['id'], 'before': b['text'], 'route': 'BODY', 'text': b['text'],
         'essential': False, 'reason': '保留来源'} for b in blocks]}
    return state, plan


def test_projection_is_nonmutating_and_not_semantic_approval(sample):
    state, plan = sample
    before = deepcopy(state)
    result = project_rehearsal(state, plan)
    assert state == before
    assert result['status'] == 'EDITORIAL_REVIEW_REQUIRED'
    assert not result['semantic_certified']
    assert result['body'][1]['speaker_id'] == 'c1'


@pytest.mark.parametrize('essential,expected', [(False, 'EDITORIAL_REVIEW_REQUIRED'), (True, 'BLOCKED')])
def test_support_does_not_count_as_audience_presentation(sample, essential, expected):
    state, plan = sample
    plan['decisions'][0].update(route='SUPPORT', text=None, essential=essential)
    result = project_rehearsal(state, plan)
    assert result['status'] == expected
    assert len(result['body']) == 1
    assert result['appendix'][0]['original'] == '他从前失业。'


def test_pending_is_never_ready(sample):
    state, plan = sample
    plan['decisions'][0].update(route='PENDING', text=None)
    assert project_rehearsal(state, plan)['status'] == 'BLOCKED'


@pytest.mark.parametrize('damage', ['parent', 'missing', 'duplicate', 'order', 'before',
                                  'dialogue', 'omit_dialogue', 'scope', 'empty', 'route'])
def test_reject_unbound_or_silent_changes(sample, damage):
    state, plan = sample
    if damage == 'parent': plan['parent_sha256'] = 'bad'
    elif damage == 'missing': plan['decisions'].pop()
    elif damage == 'duplicate': plan['decisions'].append(plan['decisions'][0])
    elif damage == 'order': plan['decisions'].reverse()
    elif damage == 'before': plan['decisions'][0]['before'] = 'other'
    elif damage == 'dialogue': plan['decisions'][1]['text'] = '你好。'
    elif damage == 'omit_dialogue': plan['decisions'][1].update(route='SUPPORT', text=None)
    elif damage == 'scope': plan['scene_ids'] = ['unknown']
    elif damage == 'empty': plan['decisions'][0]['text'] = ''
    else: plan['decisions'][0]['route'] = 'DELETE'
    with pytest.raises(ValueError):
        project_rehearsal(state, plan)

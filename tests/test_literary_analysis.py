import json
from copy import deepcopy

import pytest

from scripts.check_literary_analysis import audit
from scripts.run_literary_trial import SOURCE, validate


def sample():
    oracle = json.loads(SOURCE.with_suffix('.expected.json').read_text())
    story = {'characters': [{'id': name, 'canonical_name': name} for name in ['我', '孔乙己', '掌柜']],
             'dialogues': [{'speaker_id': d['speaker'], 'speaker_type': 'CHARACTER', 'text': d['text']}
                           for d in oracle['dialogues']]}
    story['dialogues'] += [{'speaker_id': None, 'speaker_type': 'INNER_VOICE',
        'text': text.removeprefix('我想，').removeprefix('我暗想')}
        for text in oracle['non_spoken_thoughts']]
    story['scenes'] = [{'cast_ids': ['孔乙己', '我']}]
    return story, oracle, SOURCE.read_text()


def test_literal_pass_never_grants_semantic_approval():
    result = audit(*sample())
    assert result['literal_pass']
    assert result['ready_for_content_review']
    assert not result['semantic_approval'] and not result['publication_allowed']
    assert result['remaining_review']


def test_background_cast_is_not_hidden_by_correct_dialogue():
    story, oracle, source = sample()
    story['scenes'][0]['cast_ids'].append('掌柜')
    result = audit(story, oracle, source)
    assert result['literal_pass']
    assert not result['source_boundary_checks']['only_evidenced_live_cast']
    assert not result['ready_for_content_review']


def test_missing_scene_is_not_accepted_as_empty_background_cast():
    story, oracle, source = sample()
    story['scenes'] = []
    assert not audit(story, oracle, source)['ready_for_content_review']


@pytest.mark.parametrize('change', ['speaker', 'quote', 'thought_spoken', 'invented_name'])
def test_regression_mutations_fail(change):
    story, oracle, source = sample()
    story = deepcopy(story)
    if change == 'speaker':
        story['dialogues'][0]['speaker_id'] = '我'
    elif change == 'quote':
        story['dialogues'][0]['text'] = '你读过书吗？'
    elif change == 'thought_spoken':
        story['dialogues'][-1]['speaker_type'] = 'CHARACTER'
    else:
        story['characters'][0]['canonical_name'] = '小明'
    assert not audit(story, oracle, source)['literal_pass']


def test_frozen_trial_change_blocks_before_any_provider(tmp_path):
    (tmp_path / 'plan.json').write_text('{}')
    with pytest.raises(ValueError, match='FROZEN_TRIAL_CHANGED'):
        validate(tmp_path, {'version': 'changed'})

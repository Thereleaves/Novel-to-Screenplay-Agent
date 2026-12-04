import json

import pytest

from scripts.replay_holdout_source_form import compare


def fixture(directory):
    request = {'stage': 'ATTRIBUTE_DIALOGUE', 'messages': [{}, {'content': json.dumps({
        'scene': {'scene_id': 'scene1'},
        'source_spans': [{'id': 's1', 'normalized_text': '自己想，不能放弃。'}]})}]}
    snapshot = {'status': 'WAITING_REVIEW', 'candidate': {'dialogue_results': [{
        'scene_id': 'scene1', 'dialogue_lines': [{'id': 'line1', 'text': '不能放弃。',
            'speaker_type': 'INNER_VOICE', 'evidence_level': 'E1', 'confidence': .95,
            'source_span_ids': ['s1']}],
        'review_payloads': [{'line_id': 'line1',
            'source_form_review_reasons': ['INNER_VOICE_SOURCE_CUE_UNVERIFIED']}]}]}}
    for name, value in [('input-001.json', request), ('snapshot.json', snapshot),
                        ('report.json', {}), ('STOP.json', {'reason': 'BLOCKED_REVIEW'})]:
        (directory / name).write_text(json.dumps(value), encoding='utf-8')


def test_replay_is_read_only_and_not_a_content_signoff(tmp_path):
    fixture(tmp_path)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    report = compare(tmp_path)
    assert report['checked_lines'] == 1
    assert report['changed'][0]['after'] == []
    assert report['original_run_status'] == 'WAITING_REVIEW'
    assert report['model_requests'] == report['review_actions'] == 0
    assert not report['full_text_generated']
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


def test_duplicate_scene_inputs_are_not_silently_selected(tmp_path):
    fixture(tmp_path)
    (tmp_path / 'input-002.json').write_bytes((tmp_path / 'input-001.json').read_bytes())
    with pytest.raises(ValueError, match='AMBIGUOUS_SCENE_REQUEST'):
        compare(tmp_path)

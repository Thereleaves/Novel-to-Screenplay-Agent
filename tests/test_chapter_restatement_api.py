"""HTTP single-scene restatement is explicit, source-bound and provider-free."""
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from apps.api.chapter_experiment import create_chapter_experiment_app
from tests.agent.test_chapter_analysis import ChapterProvider
from tests.test_chapter_experiment_api import TOKEN, URL, client, command, initialize


def prepared(tmp_path, *, low=False):
    provider = ChapterProvider(low=low)
    http, store = client(tmp_path, provider)
    source = initialize(http).json()['snapshot']['source_sha256']
    command(http, source, 1, 'enable', 'enable_source_checks')
    before = command(http, source, 2, 'analysis', 'analyze').json()['snapshot']
    boundary = before['candidate']['structure_review_snapshot']
    scene = boundary['raw']['scenes'][0]
    citation = {'span_id': scene['start_span_id'], 'quote': '苏晚说：“我记住了。”'}
    decision = {'revision_kind': 'RESTATE_SINGLE_SCENE', 'scene_index': 0,
        'reviewer': 'HUMAN', 'reason': '原文未明确地点与时间，恢复为未知。',
        'character_confirmations': [], 'parts': [{
            'start_span_id': scene['start_span_id'], 'end_span_id': scene['end_span_id'],
            'summary': '苏晚说自己记住了。', 'location': None,
            'citations': [citation], 'boundary_reason': '保留原文范围与出场人物。',
            'cast': [{'name': '苏晚', 'citations': [citation], 'reason': '原文明示苏晚说话。'}]}]}
    if low:
        decision['character_confirmations'] = [{
            'character_id': before['candidate']['pending_review_ids'][0],
            'citations': [citation], 'reason': '原文明示苏晚姓名，人工确认身份。'}]
    return http, store, provider, source, before, decision


@pytest.mark.parametrize('low', [False, True])
def test_restatement_persists_replays_and_rechecks_without_attribution(tmp_path, low):
    http, store, provider, source, before, decision = prepared(tmp_path, low=low)
    http = TestClient(create_chapter_experiment_app(enabled=True, store=store, access_token=TOKEN),
                      headers={'x-chapter-token': TOKEN})
    reply = command(http, source, 3, 'restate', 'review_scene_partition', {'decision': decision})
    assert reply.status_code == 200, reply.text
    result = reply.json()
    assert result['status'] == 'SUCCEEDED', result
    after = result['snapshot']
    boundary = after['candidate']['structure_review_snapshot']
    assert boundary['raw']['scenes'][0]['time_of_day'] == 'UNKNOWN'
    assert boundary['raw']['scenes'][0]['beats'] == []
    assert boundary['source_spans'] == before['candidate']['structure_review_snapshot']['source_spans']
    assert after['structure_source_checks']['current']['context_sha256'] != before['structure_source_checks']['current']['context_sha256']
    assert after['accepted_chapters'] == 0 and after['publication_allowed'] is False
    assert len(provider.calls) == 1
    assert command(http, source, 3, 'restate', 'review_scene_partition', {'decision': decision}).json() == result
    assert command(http, source, 3, 'stale', 'review_scene_partition', {'decision': decision}).status_code == 409
    restored, revision = store.load(project_id='book', run_id='run:book', expected_source_sha256=source)
    assert revision == 4 and restored.snapshot() == after


@pytest.mark.parametrize('change', ['quote', 'range', 'location', 'character', 'confirmed'])
def test_bad_restatement_cannot_change_candidate_or_infer(tmp_path, change):
    http, _, provider, source, before, decision = prepared(tmp_path)
    decision = deepcopy(decision)
    revision = 3
    if change == 'quote':
        decision['parts'][0]['citations'][0]['quote'] = '不是原文的引证'
    elif change == 'range':
        decision['parts'][0]['end_span_id'] = 'src:book:1:1'
    elif change == 'location':
        decision['parts'][0]['location'] = '不存在的书房'
    elif change == 'character':
        decision['parts'][0]['cast'][0]['name'] = '不存在的人物'
    else:
        # A completed source review seals this boundary; it cannot be silently reset.
        context = before['structure_source_checks']['current']
        review = {'context_sha256': context['context_sha256'], 'decisions': [
            {'risk_id': r['id'], 'action': 'KEEP_WITH_SOURCE', 'reviewer': 'HUMAN',
             'reason': '合成测试验证复核边界不可被隐式重置。', 'citations': r['citations']}
            for r in context['report']['risks']]}
        checked = command(http, source, 3, 'review', 'review_source_checks', {'review': review}).json()
        assert checked['status'] == 'SUCCEEDED'
        revision = 4
        before = checked['snapshot']
    reply = command(http, source, revision, 'bad', 'review_scene_partition', {'decision': decision}).json()
    assert reply['status'] == 'FAILED'
    assert reply['snapshot']['candidate'] == before['candidate']
    assert len(provider.calls) == 1
    assert http.get(URL, params={'source_sha256': source}).json()['snapshot']['publication_allowed'] is False

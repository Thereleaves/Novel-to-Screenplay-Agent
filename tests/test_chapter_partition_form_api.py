"""Paragraph splitting wire contract used by the browser, with synthetic sources."""
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from apps.api.chapter_experiment import create_chapter_experiment_app
from packages.domain import SourceSpan
from tests.agent.test_chapter_analysis import ChapterProvider
from tests.test_chapter_experiment_api import TOKEN, URL, client, command


def prepared(tmp_path, *, quotation=False):
    texts = ['苏晚说：“我记住了。”', '次日，苏晚说：“我记住了。”']
    if quotation:
        texts = ['苏晚说：“我记住了，', '苏晚继续说以后不会忘。”']
    spans = [SourceSpan(id=f'src:book:0:{i}', document_id='book', chapter_index=0,
        paragraph_index=i, original_text=t, normalized_text=t).model_dump(mode='json')
        for i, t in enumerate(texts)]
    provider = ChapterProvider(low=True)
    http, store = client(tmp_path, provider)
    initial = http.put(URL, json={'request_id': 'init', 'source_artifact_id': 'source:book:1', 'spans': spans}).json()
    source = initial['snapshot']['source_sha256']
    command(http, source, 1, 'enable', 'enable_source_checks')
    before = command(http, source, 2, 'analyze', 'analyze').json()['snapshot']
    parts = []
    for s in spans:
        citations = [{'span_id': s['id'], 'quote': s['normalized_text']}]
        parts.append({'start_span_id': s['id'], 'end_span_id': s['id'], 'summary': s['normalized_text'],
            'location': None, 'boundary_reason': '根据原文逐段时序，人工确认分场。', 'citations': citations,
            'cast': [{'name': '苏晚', 'citations': citations, 'reason': '原文写明该人物在场说话。'}]})
    decision = {'scene_index': 0, 'reviewer': 'HUMAN', 'reason': '不同时间段按原文段落进行拆分。', 'parts': parts,
        'character_confirmations': [{'character_id': before['candidate']['pending_review_ids'][0],
            'citations': parts[0]['citations'], 'reason': '原文明示苏晚姓名，人工确认身份。'}]}
    # There is deliberately no model provider in the editing application.
    offline = TestClient(create_chapter_experiment_app(enabled=True, store=store, access_token=TOKEN),
        headers={'x-chapter-token': TOKEN})
    return offline, store, provider, source, before, decision


def test_split_preserves_exact_source_coverage_rechecks_and_restores(tmp_path):
    http, store, provider, source, before, decision = prepared(tmp_path)
    reply = command(http, source, 3, 'split', 'review_scene_partition', {'decision': decision})
    assert reply.status_code == 200, reply.text
    result = reply.json()
    assert result['status'] == 'SUCCEEDED', result
    after = result['snapshot']
    boundary = after['candidate']['structure_review_snapshot']
    assert boundary['source_spans'] == before['candidate']['structure_review_snapshot']['source_spans']
    scenes = boundary['raw']['scenes']
    assert [(s['start_span_id'], s['end_span_id']) for s in scenes] == [
        ('src:book:0:0', 'src:book:0:0'), ('src:book:0:1', 'src:book:0:1')]
    assert all(s['time_of_day'] == 'UNKNOWN' and not s['beats'] for s in scenes)
    assert after['structure_source_checks']['current']['context_sha256'] != before['structure_source_checks']['current']['context_sha256']
    assert after['accepted_chapters'] == 0 and after['publication_allowed'] is False
    assert len(provider.calls) == 1
    assert command(http, source, 3, 'split', 'review_scene_partition', {'decision': decision}).json() == result
    restored, revision = store.load(project_id='book', run_id='run:book', expected_source_sha256=source)
    assert revision == 4 and restored.snapshot() == after
    assert command(http, source, 3, 'stale', 'review_scene_partition', {'decision': decision}).status_code == 409
    locked = command(http, source, 4, 'locked', 'review_scene_partition', {'decision': decision}).json()
    assert locked['status'] == 'FAILED'  # Never erase atomic character acknowledgement.
    assert locked['snapshot']['candidate'] == after['candidate']


@pytest.mark.parametrize('change', ['quotation', 'overlap', 'order', 'foreign', 'quote', 'identity'])
def test_invalid_partition_fails_atomically_without_inference(tmp_path, change):
    http, _, provider, source, before, decision = prepared(tmp_path, quotation=change == 'quotation')
    decision = deepcopy(decision)
    if change == 'overlap':
        decision['parts'][0]['end_span_id'] = 'src:book:0:1'
    elif change == 'order':
        decision['parts'].reverse()
    elif change == 'foreign':
        decision['parts'][1]['end_span_id'] = 'src:book:1:2'
    elif change == 'quote':
        decision['parts'][1]['citations'][0]['quote'] = '不是原文的引证'
    elif change == 'identity':
        decision['character_confirmations'] = []
    result = command(http, source, 3, 'bad-split', 'review_scene_partition', {'decision': decision}).json()
    assert result['status'] == 'FAILED'
    assert result['snapshot']['candidate'] == before['candidate']
    assert result['snapshot']['accepted_chapters'] == 0
    assert result['snapshot']['publication_allowed'] is False and len(provider.calls) == 1

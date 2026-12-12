"""HTTP wiring for existing source gates. Synthetic provider, no real inference."""
from copy import deepcopy

import pytest

from tests.agent.test_chapter_analysis import ChapterProvider
from tests.test_chapter_experiment_api import URL, client, command, initialize


def prepared(tmp_path):
    provider = ChapterProvider()
    http, store = client(tmp_path, provider)
    source = initialize(http).json()['snapshot']['source_sha256']
    enabled = command(http, source, 1, 'enable', 'enable_source_checks')
    assert enabled.json()['status'] == 'SUCCEEDED'
    assert not provider.calls
    assert command(http, source, 1, 'enable', 'enable_source_checks').json() == enabled.json()
    analyzed = command(http, source, 2, 'analysis', 'analyze').json()
    context = analyzed['snapshot']['structure_source_checks']['current']
    assert context['report']['risks'] and not context['reviewed']
    assert len(provider.calls) == 1  # Stops before attribution even at high confidence.
    packet = {'context_sha256': context['context_sha256'], 'decisions': [
        {'risk_id': r['id'], 'action': 'KEEP_WITH_SOURCE', 'reviewer': 'HUMAN',
         'reason': '合成测试只验证显式决定保存，不证明场景语义正确。', 'citations': r['citations']}
        for r in context['report']['risks']]}
    return http, store, provider, source, packet


def test_block_review_refresh_continue_and_replay(tmp_path):
    http, store, provider, source, packet = prepared(tmp_path)
    blocked = command(http, source, 3, 'blocked', 'continue').json()
    assert blocked['status'] == 'FAILED' and len(provider.calls) == 1
    assert command(http, source, 3, 'stale', 'review_source_checks', {'review': packet}).status_code == 409
    reply = command(http, source, 4, 'review', 'review_source_checks', {'review': packet}).json()
    assert reply['status'] == 'SUCCEEDED' and len(provider.calls) == 1
    assert reply['snapshot']['structure_source_checks']['current']['reviewed']
    assert command(http, source, 4, 'review', 'review_source_checks', {'review': packet}).json() == reply
    saved = http.get(URL, params={'source_sha256': source}).json()
    assert saved['snapshot']['structure_source_checks']['current']['remaining_risk_ids'] == []
    restored, revision = store.load(project_id='book', run_id='run:book', expected_source_sha256=source)
    assert revision == 5 and restored.snapshot() == saved['snapshot']
    result = command(http, source, 5, 'continue', 'continue').json()
    assert result['status'] == 'SUCCEEDED' and len(provider.calls) == 2
    assert result['snapshot']['publication_allowed'] is False


@pytest.mark.parametrize('mutation', ['stale_context', 'quote', 'missing', 'duplicate'])
def test_invalid_review_keeps_gate_without_inference(tmp_path, mutation):
    http, _, provider, source, packet = prepared(tmp_path)
    packet = deepcopy(packet)
    if mutation == 'stale_context':
        packet['context_sha256'] = 'a' * 64
    elif mutation == 'quote':
        packet['decisions'][0]['citations'][0]['quote'] = '不是本条原文引证'
    elif mutation == 'missing':
        packet['decisions'].pop()
    else:
        packet['decisions'].append(packet['decisions'][0])
    reply = command(http, source, 3, 'bad-review', 'review_source_checks', {'review': packet})
    assert reply.json()['status'] == 'FAILED'
    assert not reply.json()['snapshot']['structure_source_checks']['current']['reviewed']
    assert len(provider.calls) == 1


@pytest.mark.parametrize('action,arguments', [
    ('enable_source_checks', {'retry': True}),
    ('review_source_checks', {}),
    ('review_source_checks', {'review': {'context_sha256': 'a'*64, 'decisions': [], 'extra': True}}),
])
def test_source_commands_validate_before_claim(tmp_path, action, arguments):
    http, _ = client(tmp_path)
    source = initialize(http).json()['snapshot']['source_sha256']
    assert command(http, source, 1, 'bad', action, arguments).status_code == 422
    assert http.get(URL, params={'source_sha256': source}).json()['revision'] == 1


def test_source_commands_require_auth_and_allow_providerless_enable(tmp_path):
    http, _ = client(tmp_path)
    source = initialize(http).json()['snapshot']['source_sha256']
    assert command(http, source, 1, 'enable', 'enable_source_checks').json()['status'] == 'SUCCEEDED'
    http.headers.pop('x-chapter-token')
    assert command(http, source, 2, 'other', 'enable_source_checks').status_code == 401

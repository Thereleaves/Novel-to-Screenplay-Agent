"""Offline, real FastAPI and SQLite, with a deterministic model transport."""
import asyncio
import json
import time
from copy import deepcopy

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from apps.api.draft_quality import LABELS, RUBRIC, Rewrites, checked_edits
from apps.api.fulltext_draft import install_draft

PATH = '/api/projects/book/draft'
START = {'source_sha256': 'abc', 'revision': 1, 'consent': True}
ORIGINAL = '我现在想向你问的一个问题是，你听见了吗？'
SHORT = '我想问你，你听见了吗？'


class Provider:
    def __init__(self):
        self.calls = []
        self.mode = 'normal'
        self.closed = 0
        self.resume = asyncio.Event()
        self.resume.set()

    async def close(self):
        self.closed += 1

    async def generate_json(self, *, messages, response_model, stage, **kwargs):
        data = json.loads(messages[-1]['content'])
        self.calls.append((stage, data))
        await self.resume.wait()
        if stage == 'DRAFT_POLISH_ONCE':
            assert data['复核重点']['自然度']['score'] == 3
            assert data['允许修改'] == {'a': ORIGINAL}
            edit = {'line_id': 'a', 'before': ORIGINAL, 'after': SHORT, 'reason': '缩短铺垫，保留原意。'}
            if self.mode == 'rewrite_failure':
                raise RuntimeError('private-secret')
            if self.mode == 'mixed':
                return response_model(edits=[dict(edit, line_id='b', before='你听见了吗？'),
                                             dict(edit, after=''), edit])
            if self.mode == 'locked':
                edit.update(line_id='b', before='你听见了吗？')
            return response_model(edits=[] if self.mode == 'noedit' else [edit])
        assert stage == 'ASSESS_DIALOGUE_QUALITY'
        line = data['lines'][0]
        if self.mode == 'failure' or (self.mode == 'partial' and line['line_id'] == 'c'):
            raise RuntimeError('private-secret')
        revised = line['text'] == SHORT
        if revised and self.mode == 'rescore_failure':
            raise RuntimeError('private-secret')
        evidence = [{'line_id': b['line_id'], 'quote': b['text']} for b in data['lines']]
        if self.mode == 'badquote' and line['line_id'] == 'a':
            evidence[0]['quote'] = '模型编造的引文'
        base = {'evidence': evidence, 'reason': '结合上下句评估。'}
        low = not revised and self.mode != 'high'
        dims = {name: dict(**base, score=3 if name == 'naturalness' and low else 5,
                           suggestion='精简开头。') for name in LABELS}
        checks = {name: dict(**base, result='PASS') for name in RUBRIC['hard_constraints']}
        if revised and self.mode in ('FAIL', 'UNCERTAIN'):
            checks['关键对白不遗漏']['result'] = self.mode
        return response_model(dimensions=dims, constraints=checks)


def setup(directory, provider):
    spans = [{'id': 's1', 'paragraph_index': 0, 'original_text': '小林先向小周发问，雷声盖过了他的询问。'},
             {'id': 's2', 'paragraph_index': 1, 'original_text': '雷停了，小林又问：“你听见了吗？”'},
             {'id': 's3', 'paragraph_index': 2, 'original_text': '小周回答：“这回听见了。”'}]
    units = [{'source_span_ids': ['s1', 's2']}, {'source_span_ids': ['s3']}]

    def block(key, text, source, turn):
        return {'id': key, 'kind': 'dialogue', 'speaker': '小周' if key == 'c' else '小林',
                'text': text, 'source_ids': [source], 'stage_turn': turn, 'reviewed': False}

    def unit(title, blocks):
        return {'scenes': [{'title': title, 'blocks': blocks}], 'character_notes': []}

    app = FastAPI()
    store = install_draft(app, directory, lambda: provider, lambda project: ('abc', spans, units))
    draft = {'project': 'book', 'revision': 1, 'source_sha256': 'abc', 'source_spans': spans,
             'status': 'READY', 'edits': [], 'total': 2, 'started_at': time.time(),
             'casting': {'roles': ['小林', '小周']},
             'units': [unit('雷声', [block('a', ORIGINAL, 's1', 'part_1'),
                                   block('b', '你听见了吗？', 's2', 'quoted')]),
                       unit('回答', [block('c', '这回听见了。', 's3', 'quoted')])]}
    store.change('book', lambda _: draft)
    return app, store, draft


@pytest.fixture
async def fixture(tmp_path):
    provider = Provider()
    app, store, draft = setup(tmp_path, provider)
    async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as client:
        yield client, provider, store, draft


async def wait(client):
    async with asyncio.timeout(5):
        while True:
            draft = (await client.get(PATH)).json()['draft']
            if draft['polish']['status'] != 'RUNNING':
                return draft
            await asyncio.sleep(.01)


def decision(draft, choice='accept'):
    return {'source_sha256': 'abc', 'revision': draft['revision'], 'scene': 1,
            'result_id': draft['polish']['results']['1']['id'], 'choice': choice, 'checked': True}


@pytest.mark.parametrize('choice', ['accept', 'keep'])
async def test_optimize_compare_decide_without_overwriting_before_confirmation(fixture, choice):
    client, provider, store, original = fixture
    assert (await client.post(PATH + '/optimize', json=START)).status_code == 200
    d = await wait(client)
    assert d['units'] == original['units']
    assert [stage for stage, _ in provider.calls] == ['ASSESS_DIALOGUE_QUALITY', 'DRAFT_POLISH_ONCE',
                                                    'ASSESS_DIALOGUE_QUALITY', 'ASSESS_DIALOGUE_QUALITY']
    assert provider.calls[0][1]['source_context'] == provider.calls[2][1]['source_context']
    assert provider.calls[2][1]['lines'][0]['text'] == SHORT
    assert '复核重点' not in provider.calls[2][1]
    assert d['polish']['results']['2']['state'] == 'UNCHANGED'
    assert provider.closed == 1
    body = decision(d, choice)
    assert (await client.post(PATH + '/decision', json=dict(body, result_id='other'))).status_code == 409
    if choice == 'accept':
        assert (await client.post(PATH + '/decision', json=dict(body, checked=False))).status_code == 409
    resp = await client.post(PATH + '/decision', json=body)
    assert resp.status_code == 200
    final = store.read('book')
    blocks = final['units'][0]['scenes'][0]['blocks']
    assert blocks[1] == original['units'][0]['scenes'][0]['blocks'][1]
    assert blocks[0]['text'] == (SHORT if choice == 'accept' else ORIGINAL)
    if choice == 'accept':
        assert final['edits'][0]['before']['text'] == ORIGINAL
    assert (await client.post(PATH + '/decision', json=body)).status_code == 409
    assert (await client.post(PATH + '/optimize', json=dict(START, revision=final['revision']))).status_code == 409
    assert len(provider.calls) == 4


@pytest.mark.parametrize(('mode', 'state', 'count'), [
    ('high', 'UNCHANGED', 1), ('noedit', 'UNCHANGED', 2), ('badquote', 'FAILED', 1),
    ('failure', 'FAILED', 1), ('locked', 'UNCHANGED', 2), ('FAIL', 'BLOCKED', 3),
    ('UNCERTAIN', 'BLOCKED', 3),
])
async def test_cannot_accept_unsafe_or_incomplete_results(fixture, mode, state, count):
    client, provider, _, original = fixture
    provider.mode = mode
    await client.post(PATH + '/optimize', json=dict(START, scene=1))
    d = await wait(client)
    assert d['polish']['results']['1']['state'] == state
    assert 'private-secret' not in str(d)
    assert d['units'] == original['units']
    assert len(provider.calls) == count
    assert (await client.post(PATH + '/decision', json=decision(d))).status_code == 409


async def test_budget_consent_concurrency_and_manual_edit(fixture):
    client, provider, store, _ = fixture
    for changes in [{'source_sha256': 'other'}, {'revision': 2}, {'consent': False}, {'scene': 3}]:
        assert (await client.post(PATH + '/optimize', json={**START, **changes})).is_error
    assert not provider.calls
    provider.resume.clear()
    first, second = await asyncio.gather(*(client.post(PATH + '/optimize', json=START) for _ in range(2)))
    assert sorted([first.status_code, second.status_code]) == [200, 409]
    edit = {'revision': 2, 'block_id': 'a', 'text': '人工修改', 'speaker': '小林', 'kind': 'dialogue',
            'reviewer': 'HUMAN', 'note': '按原文修改'}
    assert (await client.patch(PATH, json=edit)).status_code == 409
    provider.resume.set()
    done = await wait(client)
    assert (await client.patch(PATH, json=edit)).status_code == 200
    assert '1' not in store.read('book')['polish']['results']
    assert (await client.post(PATH + '/decision', json=decision(done))).status_code == 409


async def test_partial_failure_only_retries_unfinished_scenes(fixture):
    client, provider, store, _ = fixture
    provider.mode = 'partial'
    await client.post(PATH + '/optimize', json=START)
    d = await wait(client)
    prior = deepcopy(d['polish']['results']['1'])
    assert d['polish']['status'] == 'FAILED'
    provider.mode = 'normal'
    await client.post(PATH + '/optimize', json=dict(START, revision=d['revision']))
    d = await wait(client)
    assert d['polish']['queue'] == [2]
    assert store.read('book')['polish']['results']['1'] == prior
    assert d['polish']['status'] == 'DONE'


@pytest.mark.parametrize(('mode', 'state', 'count'), [
    ('locked', 'UNCHANGED', 3), ('mixed', 'PROPOSED', 4), ('badquote', 'FAILED', 2),
])
async def test_invalid_suggestion_or_evidence_does_not_abort_later_scenes(fixture, mode, state, count):
    client, provider, _, original = fixture
    provider.mode = mode
    await client.post(PATH + '/optimize', json=START)
    d = await wait(client)
    job = d['polish']
    first = job['results']['1']
    assert len(provider.calls) == count
    assert d['units'] == original['units']
    assert job['results']['2']['state'] == 'UNCHANGED'
    assert first['state'] == state
    if mode == 'badquote':
        assert job['status'] == 'FAILED' and '评分依据' in first['reason']
        return
    assert job['status'] == 'DONE' and '台词受保护' in first['reason']
    assert first['before']['dimensions']['naturalness']['score'] == 3
    if mode == 'mixed':
        assert [e['line_id'] for e in first['edits']] == ['a']
        assert [b['text'] for b in provider.calls[2][1]['lines']] == [SHORT, '你听见了吗？']
    else:
        assert not first['edits'] and 'after' not in first


@pytest.mark.parametrize('change', [
    {'before': '不匹配'}, {'after': ORIGINAL}, {'after': '数字3'}, {'after': '……'},
    {'after': '两\n行'}, {'after': '长' * 80}, {'reason': ''}, {'line_id': 'x'}, {'after': None},
])
def test_rewrite_filter_keeps_existing_guards(change):
    edit = {'line_id': 'a', 'before': ORIGINAL, 'after': SHORT, 'reason': '简化'}
    reply = Rewrites.model_validate_json(json.dumps({'edits': [{**edit, **change}]}))
    edits, notice = checked_edits(reply.edits, {'a': ORIGINAL})
    assert not edits and notice
    assert not checked_edits([edit, edit], {'a': ORIGINAL})[0]


@pytest.mark.parametrize(('mode', 'changed', 'steps'), [
    ('rewrite_failure', False, ['DRAFT_POLISH_ONCE', 'ASSESS_DIALOGUE_QUALITY']),
    ('rescore_failure', False, ['ASSESS_DIALOGUE_QUALITY']),
    ('rewrite_failure', True, ['ASSESS_DIALOGUE_QUALITY', 'DRAFT_POLISH_ONCE', 'ASSESS_DIALOGUE_QUALITY']),
])
async def test_resume_validated_checkpoint_only_for_identical_input(fixture, mode, changed, steps):
    client, provider, store, _ = fixture
    provider.mode = mode
    await client.post(PATH + '/optimize', json=START)
    d = await wait(client)
    assert d['polish']['status'] == 'FAILED' and len(d['polish']['results']) == 1
    if mode == 'rewrite_failure':
        # The first deployment did not store prompt and rubric hashes.
        def legacy(draft):
            job = draft['polish']
            job['error'] = '改写不符合保护规则，已保留原稿。 已停止，不会自动重试。'
            before = job['results']['1']['before']
            before.pop('prompt_version')
            before.pop('rubric_sha256')
            if changed:
                draft['casting']['roles'].append('小王')
            return draft
        store.change('book', legacy)
        assert '初评已保留' in (await client.get(PATH)).json()['draft']['polish']['error']
    provider.mode = 'normal'
    provider.calls.clear()
    await client.post(PATH + '/optimize', json=dict(START, revision=d['revision'], scene=1))
    result = (await wait(client))['polish']['results']['1']
    assert [s for s, _ in provider.calls] == steps
    assert result['state'] == 'PROPOSED' and result['edits'][0]['after'] == SHORT


@pytest.mark.parametrize('mode', ['normal', 'FAIL', 'UNCERTAIN'])
async def test_accept_and_restore_preserves_both_versions_and_requires_fresh_consent(fixture, mode):
    client, provider, store, original = fixture
    provider.mode = mode
    await client.post(PATH + '/optimize', json=dict(START, scene=1))
    d = await wait(client)
    row = d['polish']['results']['1']
    body = decision(d)
    if mode != 'normal':
        assert row['review_allowed'] and '不能采用' not in row['reason']
        assert (await client.post(PATH + '/decision', json=body)).status_code == 409
        body['risk_acknowledged'] = True
        assert (await client.post(PATH + '/decision', json=dict(body, checked=False))).status_code == 409
    adopted = (await client.post(PATH + '/decision', json=body)).json()['draft']
    assert adopted['polish']['results']['1']['state'] == 'APPLIED'
    assert adopted['units'][0]['scenes'][0]['blocks'][0]['text'] == SHORT
    restore = decision(adopted, 'restore')
    assert (await client.post(PATH + '/decision', json=dict(restore, revision=d['revision']))).status_code == 409
    restored = (await client.post(PATH + '/decision', json=restore)).json()['draft']
    assert restored['units'] == original['units']
    assert restored['polish']['results']['1'] == row
    assert [e['decision']['choice'] for e in store.read('book')['edits']] == ['accept', 'restore']
    assert (await client.post(PATH + '/decision', json=decision(restored, 'restore'))).status_code == 409
    if mode != 'normal':
        assert (await client.post(PATH + '/decision', json=decision(restored))).status_code == 409
    assert len(provider.calls) == 3


@pytest.mark.parametrize('problem', ['tie', 'lower', 'unsupported', 'missing', 'tampered', 'protected'])
async def test_manual_review_cannot_bypass_ineligible_scores_or_changed_content(fixture, problem):
    client, provider, store, _ = fixture
    provider.mode = 'FAIL'
    await client.post(PATH + '/optimize', json=dict(START, scene=1))
    d = await wait(client)

    def change(draft):
        row = draft['polish']['results']['1']
        after = row['after']
        if problem in ('tie', 'lower', 'missing'):
            after['dimensions']['naturalness']['score'] = {'tie': 3, 'lower': 2, 'missing': None}[problem]
        elif problem == 'unsupported':
            after['risks'].append({'code': 'UNSUPPORTED_NUMERIC_SCORE', 'severity': 'REVIEW'})
        elif problem == 'tampered':
            row['edits'][0]['after'] = '未参与复评的台词'
        else:
            row['edits'][0].update(line_id='b', before='你听见了吗？')
        return draft

    store.change('book', change)
    result = await client.post(PATH + '/decision', json=dict(decision(d), risk_acknowledged=True))
    assert result.status_code == 409
    assert store.read('book')['units'] == d['units']


async def test_restore_cannot_overwrite_subsequent_manual_edit(fixture):
    client, _, store, _ = fixture
    await client.post(PATH + '/optimize', json=START)
    d = await wait(client)
    adopted = (await client.post(PATH + '/decision', json=decision(d))).json()['draft']
    edit = {'revision': adopted['revision'], 'block_id': 'a', 'text': '人工修改', 'speaker': '小林',
            'kind': 'dialogue', 'reviewer': 'HUMAN', 'note': '按原文修改'}
    edited = (await client.patch(PATH, json=edit)).json()['draft']
    restore = dict(decision(adopted, 'restore'), revision=edited['revision'])
    assert (await client.post(PATH + '/decision', json=restore)).status_code == 409
    assert store.read('book')['units'][0]['scenes'][0]['blocks'][0]['text'] == '人工修改'

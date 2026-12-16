"""Offline draft generation must retain the finished unit across an explicit retry."""
import asyncio
import json

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from apps.api.fulltext_draft import install_draft


async def test_resume_preserves_cast_quotes_and_source_order(tmp_path):
    spans = [
        {'id': 'a', 'original_text': '小林说：“我回来了。”'},
        {'id': 'b', 'original_text': '小林说：“明天出发。”'},
    ]
    units = [{'source_span_ids': [s['id']]} for s in spans]
    calls = []

    class Provider:
        async def generate_json(self, *, response_model, messages, **kwargs):
            if response_model.__name__ == 'Casting':
                calls.append('cast')
                return response_model(roles=['小林'], continuity=[])
            if response_model.__name__ == 'SourceVoices':
                return response_model(q1={'kind': 'speech', 'actor': '小林'})
            scene = json.loads(messages[-1]['content'])['场次']
            calls.append(scene)
            if scene == 2 and calls.count(2) == 1:
                raise RuntimeError('private provider error')
            return response_model(title=str(scene), part_1={'direction': None, 'lines': []})

        async def close(self):
            pass

    app = FastAPI()
    install_draft(app, tmp_path, Provider, lambda project: ('digest', spans, units))
    path = '/api/projects/book/draft'
    body = {'source_sha256': 'digest', 'consent': True}
    async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as client:
        async def start_and_wait(**options):
            response = await client.post(path + '/start', json={**body, **options})
            response.raise_for_status()
            async with asyncio.timeout(5):
                while True:
                    draft = (await client.get(path)).json()['draft']
                    if draft['status'] != 'RUNNING':
                        return draft
                    await asyncio.sleep(0.01)

        failed = await start_and_wait()
        assert failed['status'] == 'FAILED' and len(failed['units']) == 1
        assert 'private provider error' not in failed['error']
        assert (await client.post(path + '/start', json=body)).status_code == 409
        ready = await start_and_wait(retry=True)
        assert ready['status'] == 'READY'
        assert calls == ['cast', 1, 2, 2]
        assert ready['units'][0] == failed['units'][0]
        blocks = [unit['scenes'][0]['blocks'][0] for unit in ready['units']]
        assert [(b['source_ids'], b['speaker'], b['text']) for b in blocks] == [
            (['a'], '小林', '我回来了。'), (['b'], '小林', '明天出发。'),
        ]


async def test_cast_timeout_then_explicit_same_source_reuse(tmp_path, monkeypatch):
    """A failed cast can be skipped without copying another project's lines or scores."""
    from copy import deepcopy

    from apps.api import fulltext_draft

    spans = [{'id': 's', 'original_text': '小林说：“我回来了。”'}]
    units = [{'source_span_ids': ['s']}]
    calls = []
    started = asyncio.Event()

    class Provider:
        async def close(self):
            pass

        async def generate_json(self, *, response_model, **kwargs):
            calls.append(response_model.__name__)
            if response_model.__name__ == 'Casting':
                started.set()
                await asyncio.sleep(10)
            if response_model.__name__ == 'SourceVoices':
                return response_model(q1={'kind': 'speech', 'actor': '小林'})
            return response_model(title='回家', part_1={'direction': None, 'lines': []})

    def load(project):
        return ('other' if project == 'mismatch' else 'digest'), spans, units

    app = FastAPI()
    store = install_draft(app, tmp_path, Provider, load)
    donor = {'project': 'old', 'status': 'READY', 'source_sha256': 'digest',
             'source_spans': spans, 'casting': {'roles': ['小林'], 'continuity': []},
             'units': [{'scenes': [{'title': '旧剧本'}]}], 'polish': {'status': 'DONE'}}
    store.change('old', lambda _: deepcopy(donor))
    store.change('mismatch', lambda _: dict(donor, project='mismatch'))
    store.change('badspans', lambda _: dict(donor, project='badspans', source_spans=[]))
    monkeypatch.setattr(fulltext_draft, 'DRAFT_STEP_SECONDS', .3)
    path = '/api/projects/new/draft'
    body = {'source_sha256': 'digest', 'consent': True}

    async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as client:
        async def wait_for_draft():
            async with asyncio.timeout(4):
                while True:
                    d = (await client.get(path)).json()['draft']
                    if d['status'] != 'RUNNING':
                        return d
                    await asyncio.sleep(.02)

        assert (await client.post(path + '/start', json=body)).is_success
        await asyncio.wait_for(started.wait(), 2)
        running = (await client.get(path)).json()['draft']
        assert running['phase'] == '梳理全文人物和称谓'
        assert running['step_seconds'] >= 0
        failed = await wait_for_draft()
        assert failed['status'] == 'FAILED' and '超时' in failed['error']
        assert not failed['units'] and calls == ['Casting']
        for project in ('mismatch', 'badspans', 'new', 'missing'):
            req = dict(body, retry=True, cast_from_project=project)
            assert (await client.post(path + '/start', json=req)).status_code == 409
        req = dict(body, retry=True, cast_from_project='old')
        assert (await client.post(path + '/start', json=dict(req, consent=False))).is_error
        assert (await client.post(path + '/start', json=req)).is_success
        ready = await wait_for_draft()
        assert ready['status'] == 'READY' and ready['cast_from_project'] == 'old'
        assert ready['casting'] == donor['casting'] and ready['edits'] == [] and 'polish' not in ready
        assert ready['units'][0]['scenes'][0]['title'] == '回家'
        assert calls == ['Casting', 'RehearsalSequence', 'SourceVoices']
        assert store.read('old') == donor


def test_draft_cards_count_only_matching_lines_and_keep_old_reports_separate(tmp_path, monkeypatch):
    from apps.api import fulltext_bridge
    from apps.api.fulltext_draft import DraftStore

    monkeypatch.setattr(fulltext_bridge, 'binding', lambda *_: {'source': 'digest', 'run': 'r'})
    store = DraftStore(tmp_path / 'drafts.sqlite')
    draft = {'project': 'book', 'revision': 8, 'source_sha256': 'digest', 'status': 'READY',
             'units': [{'scenes': [
                 {'blocks': [{'id': 'one', 'kind': 'dialogue'}, {'id': 'two', 'kind': 'action'}]},
                 {'blocks': [{'id': 'three', 'kind': 'dialogue'}]}]}],
             'polish': {'status': 'DONE', 'results': {
                 '1': {'mode': 'lines', 'before': {'lines': {'one': {}, 'two': {}, 'unknown': {}}}},
                 '2': {'before': {'dimensions': {'naturalness': 4}}}}}}
    store.change('book', lambda _: draft)
    actual = fulltext_bridge.project_summary(tmp_path, 'book')
    assert actual['status'] == 'SCREENPLAY_READY'
    assert actual['draft_summary'] == {'source_sha256': 'digest', 'lines': 2, 'scored': 1,
                                       'legacy': True, 'scoring': False}
    store.change('book', lambda d: dict(d, status='FAILED'))
    assert fulltext_bridge.project_summary(tmp_path, 'book')['status'] == 'FAILED'

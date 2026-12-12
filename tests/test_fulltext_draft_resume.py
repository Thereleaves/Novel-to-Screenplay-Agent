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

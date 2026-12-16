"""Project-bound UI integration for the durable segmented chapter runtime.

Reuse the existing runtime, version checks, scene cache and shared provider.
No credential is exposed to the browser and no production publication is forged.
"""
from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from urllib.parse import quote

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from packages.storage.chapter_checkpoints import ChapterCheckpointStore


def binding(directory: Path, project_id: str):
    path = directory / 'chapters.sqlite'
    if not path.exists():
        return None
    run = f'run:fulltext:{project_id}:01'
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        row = db.execute('SELECT source FROM chapter_checkpoints WHERE project=? AND run=?',
                         (project_id, run)).fetchone()
    return {'project': project_id, 'run': run, 'source': row[0], 'token': '', 'native': True} if row else None


def project_summary(directory: Path, project_id: str):
    link = binding(directory, project_id)
    if not link:
        return None
    draft_path = directory / 'drafts.sqlite'
    if draft_path.exists():
        with closing(sqlite3.connect(draft_path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
            row = db.execute('SELECT payload FROM drafts WHERE project=?', (project_id,)).fetchone()
        if row:
            draft = json.loads(row[0])
            if draft['source_sha256'] == link['source'] and draft['project'] == project_id:
                from apps.api.draft_polish import active
                from apps.api.draft_quality import scenes

                # Project cards should not have to fetch every draft and source text.
                results = draft.get('polish', {}).get('results', {})
                total = scored = 0
                legacy = False
                for number, (_, scene) in enumerate(scenes(draft), 1):
                    keys = {b['id'] for b in scene['blocks'] if b['kind'] == 'dialogue'}
                    total += len(keys)
                    result = results.get(str(number), {})
                    if result.get('mode') == 'lines':
                        scored += len(keys.intersection(result['before']['lines']))
                    elif result.get('before'):
                        legacy = True
                status = draft['status']
                if status == 'RUNNING' and time.time() - draft['heartbeat'] > 180:
                    status = 'FAILED'
                return {'latest_run_id': link['run'],
                        'status': 'SCREENPLAY_READY' if status == 'READY' else status,
                        'current_version': draft['revision'],
                        'draft_summary': {'source_sha256': link['source'], 'lines': total,
                                          'scored': scored, 'legacy': legacy, 'scoring': active(draft)}}
    session, revision = ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True).load(
        project_id=project_id, run_id=link['run'], expected_source_sha256=link['source'])
    snapshot = session.snapshot()
    status = ('SCREENPLAY_READY' if snapshot.get('generation_outcome') == 'READY_CANDIDATE'
              else 'FAILED' if snapshot.get('error') else 'REVIEW_REQUIRED' if snapshot.get('candidate')
              else 'ANALYZED' if snapshot['accepted_chapters'] == snapshot['chapter_count'] else 'PENDING')
    return {'latest_run_id': link['run'], 'status': status, 'current_version': revision}


class FullTextImport(BaseModel):
    model_config = ConfigDict(extra='forbid')
    text: str = Field(min_length=1, max_length=200000)
    unit_limit: int = Field(default=2400, ge=2000, le=6000)


def install_fulltext(app, directory: Path, provider_factory):
    from apps.api.chapter_experiment import create_chapter_experiment_app
    from packages.storage.db import get_session
    from packages.storage.models import AgentRun, Project, SourceDocument

    class BoundProvider:
        def scene_resume_identity(self):
            return {'adapter': 'chapter-demo-v1', 'model': 'deepseek-flash',
                    'max_output_tokens': 8192, 'thinking': 'disabled', 'max_retries': 0}

        async def generate_json(self, **kwargs):
            provider = provider_factory()
            try:
                return await provider.generate_json(**kwargs)
            finally:
                await provider.close()

        async def generate_text(self, **kwargs):
            provider = provider_factory()
            try:
                return await provider.generate_text(**kwargs)
            finally:
                await provider.close()

    token = secrets.token_urlsafe(32)
    internal = create_chapter_experiment_app(enabled=True, access_token=token,
        store=ChapterCheckpointStore(directory / 'chapters.sqlite'), provider=BoundProvider())
    router = APIRouter()

    def require_project(project_id):
        with get_session() as db:
            if db.get(Project, project_id) is None:
                raise HTTPException(404, '项目不存在')

    async def forward(method, project, run, suffix='', *, params=None, body=None):
        path = f'/experimental/chapters/{quote(project, safe="")}/{quote(run, safe="")}{suffix}'
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=internal),
                                    base_url='http://internal', timeout=None) as client:
            result = await client.request(method, path, params=params, json=body,
                                           headers={'X-Chapter-Token': token})
        return JSONResponse(status_code=result.status_code, content=result.json())

    @router.get('/api/projects/{project_id}/fulltext')
    def get_binding(project_id: str):
        require_project(project_id)
        return {'connection': binding(directory, project_id)}

    @router.put('/api/projects/{project_id}/fulltext')
    async def import_fulltext(project_id: str, body: FullTextImport):
        require_project(project_id)
        if body.unit_limit not in (2000, 2400, 3000, 6000):
            raise HTTPException(422, '不支持的分段上限')
        with get_session() as db:
            if (db.scalar(select(SourceDocument.id).where(SourceDocument.project_id == project_id))
                    or db.scalar(select(AgentRun.id).where(AgentRun.project_id == project_id))):
                raise HTTPException(409, '该项目已有单章运行，请从项目首页新建全文项目')
        if binding(directory, project_id):
            raise HTTPException(409, '全文原文已经保存，请读取已有运行，不能覆盖')
        request_id = hashlib.sha256((str(body.unit_limit) + '\n' + body.text).encode()).hexdigest()
        return await forward('PUT', project_id, f'run:fulltext:{project_id}:01', '/source-text', body={
            'request_id': request_id, 'text': body.text, 'max_chapter_chars': body.unit_limit,
            'split_long_chapters': True})

    @router.api_route('/api/fulltext/{project_id}/{run_id}', methods=['GET'])
    @router.api_route('/api/fulltext/{project_id}/{run_id}/{suffix:path}', methods=['GET', 'POST'])
    async def fulltext_transport(project_id: str, run_id: str, request: Request, suffix: str = ''):
        require_project(project_id)
        link = binding(directory, project_id)
        if not link or link['run'] != run_id:
            raise HTTPException(404, '项目没有对应的全文运行')
        if (request.method, suffix) not in {('GET', ''), ('GET', 'diagnostic'), ('GET', 'quality'),
                ('GET', 'proposal'), ('POST', 'commands')}:
            raise HTTPException(404, '未开放的全文操作')
        body = await request.json() if request.method == 'POST' else None
        supplied_source = body.get('source_sha256') if body else request.query_params.get('source_sha256')
        if supplied_source != link['source']:
            raise HTTPException(409, '原文摘要不匹配，禁止跨运行操作')
        return await forward(request.method, project_id, run_id, '/' + suffix if suffix else '',
                             params=dict(request.query_params), body=body)

    app.include_router(router)

    from apps.api.fulltext_draft import install_draft

    def draft_source(project_id):
        require_project(project_id)
        link = binding(directory, project_id)
        if not link:
            raise HTTPException(404, '请先保存全文')
        session, _ = ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True).load(
            project_id=project_id, run_id=link['run'], expected_source_sha256=link['source'])
        snapshot = session.snapshot()
        spans = session.checkpoint()['payload']['spans']
        from packages.agent.chapter_units import plan_chapter_units
        from packages.domain import SourceSpan
        units = plan_chapter_units([SourceSpan.model_validate(s) for s in spans],
            max_chars=snapshot.get('analysis_units', {}).get('max_unit_chars', 2400), split_long_chapters=True)
        return link['source'], spans, [u.metadata(project_id) for u in units]

    install_draft(app, directory, provider_factory, draft_source)

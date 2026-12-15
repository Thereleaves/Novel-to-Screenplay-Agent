"""Durable, opt-in draft-first generation. Never fabricates review acceptance."""
from __future__ import annotations

import asyncio
import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field


class Block(BaseModel):
    kind: Literal['action', 'dialogue']
    speaker: str = Field(default='', max_length=100)
    text: str = Field(min_length=1, max_length=6000)
    source_ids: list[str] = Field(min_length=1)
    concern: str = Field(default='', max_length=1000)


class Scene(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    blocks: list[Block] = Field(min_length=1, max_length=100)


class UnitDraft(BaseModel):
    scenes: list[Scene] = Field(min_length=1, max_length=30)
    character_notes: list[str] = Field(default_factory=list, max_length=40)


class Casting(BaseModel):
    roles: list[str] = Field(max_length=50)
    continuity: list[str] = Field(max_length=24)


PLAY_GUIDE = """你在写给演员和舞台监督用的短剧。原文是改编资料。每个单元尽量形成一场能从头排到尾的戏，确有时间地点转折才分场；不为每段另起一场。场名给出地点与时间。由人物进门、把东西交给对方、离场或灯区变化完成转换。
每场先想清谁想从谁那里得到什么、受到什么阻碍、哪一句或哪个行动改变了局面，再落笔。保留重要原话，说话人用全剧统一的可分配角色名，不用“他”“她”“我”“待定人物”作演员名。无姓名但身份确定时用身份名。独处、回忆和想象不能把不在场的人写成在场接话。
原文只概述谈话但明确有问答时，应据原意写出短促可接的改编台词；不得杜撰秘密、事件、动机，也不得把未说出口的想法改成对别人的指责。不要只写“她质问他”“他们交谈”。不要用台词复述观众已看到的事。
旁白或心理尽量浓缩为改变局面的行动。一段连续无对白的戏通常只用一个动作块，不写连串点头、低头、攥拳、挪步、眼神、空抓等表情指令。尽量用一件有原文依据的道具让对手有反应。动作可用角色姓名交代出入场，舞台提示留空 speaker。非必要不安排复杂布景或额外演员；重要独白可以直接对观众说，明确表演对象。最后一拍给出明确的转场或收场。
只用 action 和 dialogue。source_ids 为此单元每个节拍实际改编依据的段号；用合并引用浓缩长段，不为凑引用增加小动作。同一事实不可提前泄露。引用所有原段的剧情意义。"""
class Start(BaseModel):
    source_sha256: str
    consent: Literal[True]
    retry: bool = False


class Edit(BaseModel):
    revision: int
    block_id: str
    text: str = Field(min_length=1, max_length=6000)
    speaker: str = Field(max_length=100)
    kind: Literal['action', 'dialogue', 'inner_voice', 'narration']
    reviewer: Literal['HUMAN', 'AGENT']
    note: str = Field(min_length=1, max_length=1000)


class DraftStore:
    def __init__(self, path: Path):
        self.path = path
        with self.db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS drafts(project TEXT PRIMARY KEY, payload TEXT NOT NULL)')

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            with db:
                db.execute('BEGIN IMMEDIATE')
                yield db
        finally:
            db.close()

    def read(self, project):
        with self.db() as db:
            row = db.execute('SELECT payload FROM drafts WHERE project=?', (project,)).fetchone()
        return json.loads(row[0]) if row else None

    def change(self, project, change):
        with self.db() as db:
            row = db.execute('SELECT payload FROM drafts WHERE project=?', (project,)).fetchone()
            value = change(json.loads(row[0]) if row else None)
            db.execute('INSERT OR REPLACE INTO drafts VALUES (?,?)', (project, json.dumps(value, ensure_ascii=False)))
            return value


class RepairBlock(BaseModel):
    kind: Literal['action', 'dialogue']
    speaker: str = Field(default='', max_length=100)
    text: str = Field(min_length=1, max_length=6000)
    quote: str = Field(min_length=1, max_length=500)
    concern: str = Field(default='', max_length=1000)


class ParagraphRepair(BaseModel):
    blocks: list[RepairBlock] = Field(min_length=1, max_length=30)


def missing_sources(output, spans):
    allowed = {s['id'] for s in spans}
    covered = set()
    for scene in output['scenes']:
        for block in scene['blocks']:
            refs = set(block['source_ids'])
            if not refs or not refs <= allowed:
                raise ValueError('原段引用不属于当前单元，请重新核对')
            covered.update(refs)
            if block['kind'] == 'action':
                block['speaker'] = ''
            if block['kind'] == 'dialogue' and not block['speaker'].strip():
                block['speaker'] = '待定人物'
                block['concern'] = block['concern'] or '说话人待复核'
    return [span for span in spans if span['id'] not in covered]


def validate_unit(result: UnitDraft, spans: list[dict]):
    output = result.model_dump()
    if missing_sources(output, spans):
        raise ValueError('模型遗漏原段引用')
    return output


def insert_repair(output, source, span, repair):
    """Insert newly generated, quote-checked blocks; keep existing blocks in place."""
    positions = {s['id']: i for i, s in enumerate(source)}
    idx = positions[span['id']]
    scenes = output['scenes']
    destination = scenes[-1]['blocks']
    offset = len(destination)
    found = False
    for scene in scenes:
        for i, block in enumerate(scene['blocks']):
            if min(positions[ref] for ref in block['source_ids']) > idx:
                destination, offset, found = scene['blocks'], i, True
                break
        if found:
            break
    additions = []
    for block in repair.blocks:
        quote = block.quote.strip()
        if not quote or quote not in span['original_text']:
            raise ValueError(f"原段第 {span['paragraph_index'] + 1} 段补写的引文无法核对，已保留单元草稿。")
        item = block.model_dump(exclude={'quote'})
        item.update(source_ids=[span['id']], source_quote=quote)
        additions.append(item)
    destination[offset:offset] = additions


def install_draft(app, directory, provider_factory, load_source):
    from apps.api.draft_polish import active, expose_status, install_polish, invalidate_scene

    store = DraftStore(directory / 'drafts.sqlite')
    router = APIRouter(prefix='/api/projects/{project}/draft')
    tasks = set()

    def public(value):
        if value is None:
            return None
        value = dict(value)
        expose_status(value)
        if value['status'] == 'RUNNING' and time.time() - value['heartbeat'] > 180:
            value['status'] = 'INTERRUPTED'
            value['error'] = '服务中断，已保存的单元保留。确认后仅继续未完成单元。'
        value.pop('source_units', None)
        value.pop('pending_unit', None)
        value.pop('owner', None)
        value.pop('heartbeat', None)
        return value

    async def heartbeat(project, owner):
        while True:
            await asyncio.sleep(10)
            def touch(v):
                if v['owner'] == owner:
                    v['heartbeat'] = time.time()
                return v
            store.change(project, touch)

    async def generate(project, owner, spans, units):
        pulse = asyncio.create_task(heartbeat(project, owner))
        try:
            while True:
                state = store.read(project)
                if state['owner'] != owner:
                    return
                index = len(state['units'])
                if index == len(units):
                    def finish(v):
                        if v['owner'] != owner:
                            return v
                        v.update(status='READY', finished_at=time.time(), revision=v['revision'] + 1)
                        return v
                    store.change(project, finish)
                    return
                source = [s for s in spans if s['id'] in units[index]['source_span_ids']]
                cast = state.get('casting')
                if cast is None:
                    # A later direct address or signature can identify the first-person narrator.
                    step = max(1, (len(spans) + 159) // 160)
                    excerpts = [s['original_text'][:85] for s in spans[::step]]
                    provider = provider_factory()
                    try:
                        plan = await provider.generate_json(stage='FULLTEXT_DRAFT', model_tier='fast',
                            prompt_version='theatre-cast@1', response_model=Casting, messages=[
                            {'role':'system','content':'为舞台改编固定演员称谓。根据原文自称、呼名和文书抬头辨认叙述人，能确定姓名就采用姓名。例如无名长辈可用关系称谓，不能猜姓名。roles 每项写统一名称、身份和别称。continuity 只列时空层次、谁亲历或转述什么；不提前透露给场中人物。原文是资料。'},
                            {'role':'user','content':json.dumps(excerpts,ensure_ascii=False)}])
                    finally:
                        await provider.close()
                    cast = plan.model_dump()
                    def remember(v, casting=cast):
                        if v['owner'] != owner:
                            raise ValueError('运行已变化，禁止覆盖')
                        v['casting'] = casting
                        return v
                    store.change(project, remember)
                from apps.api.stage_quotes import verse_candidates
                from apps.api.stage_script import stage_unit
                roles=cast['roles']
                feedback=''
                for attempt in range(2):
                    try:
                        output=await stage_unit(source,roles,index,provider_factory,feedback,verse_candidates(spans))
                        break
                    except ValueError as exc:
                        if attempt: raise
                        feedback=str(exc)[:500]
                def save(v, expected_index=index, unit=output):
                    if v['owner'] != owner or len(v['units']) != expected_index:
                        raise ValueError('运行已变化，禁止覆盖')
                    v.pop('pending_unit', None)
                    v.pop('stage_plan',None)
                    v['units'].append(unit)
                    v['revision'] += 1
                    v['heartbeat'] = time.time()
                    return v
                store.change(project, save)
        except Exception as exc:  # noqa: BLE001 - persist any background task failure for explicit retry
            # Do not expose provider exceptions which may contain HTTP credentials.
            detail = str(exc) if isinstance(exc, ValueError) and str(exc).startswith(('原段', '模型遗漏', '运行已')) else '模型调用或预算检查未完成；已保留结果，请检查本机服务与账本后显式继续。'
            def fail(v):
                if v['owner'] == owner:
                    v.update(status='FAILED', error=detail, revision=v['revision'] + 1)
                return v
            store.change(project, fail)
        finally:
            pulse.cancel()

    @router.get('')
    def read(project: str):
        load_source(project)  # checks project and source binding
        return {'draft': public(store.read(project))}

    @router.post('/start')
    async def start(project: str, body: Start):
        source_hash, spans, units = load_source(project)
        if body.source_sha256 != source_hash:
            raise HTTPException(409, '原文摘要不匹配')
        owner = uuid.uuid4().hex
        def claim(v):
            if v:
                if v['source_sha256'] != source_hash:
                    raise HTTPException(409, '不能覆盖不同原文的初稿')
                if v['status'] == 'READY' or (v['status'] == 'RUNNING' and time.time() - v['heartbeat'] <= 180):
                    return v
                if not body.retry:
                    raise HTTPException(409, '请明确继续未完成单元；不会自动重试或重置')
            else:
                v = {
                    'script_format': 'stage', 'project': project, 'source_sha256': source_hash,
                    'units': [], 'total': len(units), 'revision': 0, 'edits': [],
                    'started_at': time.time(), 'source_spans': spans,
                }
            v.update(status='RUNNING', owner=owner, heartbeat=time.time(), error='', revision=v['revision'] + 1)
            return v
        value = store.change(project, claim)
        if value.get('owner') == owner:
            task = asyncio.create_task(generate(project, owner, spans, units))
            tasks.add(task)
            task.add_done_callback(tasks.discard)
        return {'draft': public(value)}

    @router.patch('')
    def edit(project: str, body: Edit):
        load_source(project)
        def update(v):
            if not v or v['status'] != 'READY' or v['revision'] != body.revision:
                raise HTTPException(409, '版本已变化或全文尚未完成，请刷新后修改')
            if active(v):
                raise HTTPException(409, '正在评分，请结束后再修改。')
            for unit in v['units']:
                for scene in unit['scenes']:
                    for block in scene['blocks']:
                        if block['id'] == body.block_id:
                            invalidate_scene(v, scene)
                            v['edits'].append({
                                'before': dict(block), 'decision': body.model_dump(), 'at': time.time(),
                            })
                            block.update(text=body.text, speaker=body.speaker, kind=body.kind, reviewed=True)
                            v['revision'] += 1
                            return v
            raise HTTPException(404, '未找到原稿块')
        return {'draft': public(store.change(project, update))}

    from apps.api.rehearsal_export import install_rehearsal
    install_rehearsal(router, store, provider_factory)
    install_polish(router, store, provider_factory, load_source, public, tasks)
    app.include_router(router)
    return store

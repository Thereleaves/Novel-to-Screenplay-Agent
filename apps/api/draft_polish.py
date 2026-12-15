"""One opt-in scoring / rewrite / rescore pass per saved scene, with explicit review."""
import asyncio
import time
import uuid
from copy import deepcopy
from typing import Literal

from fastapi import HTTPException
from pydantic import Field

from apps.api.draft_quality import (
    blocked,
    checked_edits,
    digest,
    issues,
    matches_score,
    rewrite,
    scene_input,
    scenes,
    score,
    updated_scene,
)
from packages.agent.dialogue_quality import AssessmentValidationError, StrictModel
from packages.infra.llm import LLMStructuredOutputError

# A model step may include a single JSON repair. The lease outlives the step.
STEP_SECONDS = 270


class StartPolish(StrictModel):
    revision: int
    source_sha256: str
    scene: int | None = Field(default=None, ge=1)
    consent: bool


class Decide(StrictModel):
    revision: int
    source_sha256: str
    scene: int = Field(ge=1)
    result_id: str
    choice: Literal['accept', 'keep']
    checked: bool = False


def active(draft):
    job = draft.get('polish', {})
    return job.get('status') == 'RUNNING' and time.time() - job['updated'] <= STEP_SECONDS + 30


def expose_status(draft):
    job = draft.get('polish')
    if job and job['status'] == 'RUNNING' and not active(draft):
        draft['polish'] = {**job, 'status': 'FAILED', 'error': '评分中断。已保存的结果保留，请确认后继续。'}
    elif job and job['status'] == 'FAILED' and job.get('error', '').startswith('改写不符合保护规则'):
        number = str(job['current'])
        row = job['results'].get(number, {})
        if row.get('before'):
            message = (f'第 {number} 场上次改写未通过检查，原稿和初评已保留。'
                       '确认后可继续，评分输入未变时将从改写接着处理。')
            draft['polish'] = {**job, 'error': message, 'results': {
                **job['results'], number: {**row, 'reason': message}}}


def invalidate_scene(draft, scene):
    for number, (_, current) in enumerate(scenes(draft), 1):
        if current is scene:
            draft.get('polish', {}).get('results', {}).pop(str(number), None)
            break


def check_current(draft, body, source_hash):
    if not draft or draft['status'] != 'READY' or draft['revision'] != body.revision:
        raise HTTPException(409, '初稿未完成或版本已变化，请刷新。')
    if source_hash != body.source_sha256 or draft['source_sha256'] != source_hash:
        raise HTTPException(409, '原文已变化，请刷新。')
    if active(draft):
        raise HTTPException(409, '正在评分，请读取进度，无需重复提交。')


async def process_scene(draft, number, spans, units, provider, save):
    index, scene = scenes(draft)[number - 1]
    result = {'id': uuid.uuid4().hex, 'base': digest(scene), 'state': 'SCORING', 'edits': []}
    request, editable = scene_input(draft, spans, units[index], number, scene)
    previous = draft['polish']['results'].get(str(number), {})
    resume = previous.get('base') == result['base'] and matches_score(previous.get('before', {}), request)
    if resume:
        result['before'] = previous['before']
    else:
        save(result)
        async with asyncio.timeout(STEP_SECONDS):
            result['before'] = await score(provider, request)
    focus = issues(result['before'])
    if not focus or not editable:
        result.update(state='UNCHANGED', reason='未发现 3 分及以下的项目或明确违规。' if not focus
                      else '本场仅有原文直引或已复核的台词，保留原文，请人工核对。')
        save(result)
        return
    if resume and previous.get('edits'):
        # A failed rescore already has a candidate. Recheck it against the current locks.
        allowed = {line.line_id: line.text for line in request.lines if line.line_id in editable}
        edits, notice = checked_edits([{k: v for k, v in e.items() if k != 'speaker'}
                                       for e in previous['edits']], allowed)
        notice = previous.get('skipped', '') + notice
    else:
        result['state'] = 'REWRITING'
        save(result)
        async with asyncio.timeout(STEP_SECONDS):
            edits, notice = await rewrite(provider, request, editable, focus)
    if notice:
        result.update(skipped=notice, reason=notice)
    if not edits:
        result.update(state='UNCHANGED', reason=notice + '没有可安全采用的改写，保留原稿，请对照评分人工核对。')
        save(result)
        return
    candidate = updated_scene(scene, edits)
    revised, _ = scene_input(draft, spans, units[index], number, candidate)
    speakers = {line.line_id: line.speaker_id for line in request.lines}
    result.update(state='RESCORING', edits=[{**e, 'speaker': speakers[e['line_id']]} for e in edits])
    save(result)
    async with asyncio.timeout(STEP_SECONDS):
        result['after'] = await score(provider, revised)
    if blocked(result['after']):
        result.update(state='BLOCKED', reason=notice + '复评未通过全部内容检查或评分依据不足，不能采用。')
    else:
        result['state'] = 'PROPOSED'
    save(result)


def install_polish(router, store, provider_factory, load_source, public, tasks):
    async def run(project, job_id, spans, units):
        def persist(change):
            def mutate(draft):
                job = draft['polish']
                if job['id'] != job_id or job['status'] != 'RUNNING':
                    raise asyncio.CancelledError
                change(job)
                job['updated'] = time.time()
                return draft
            store.change(project, mutate)

        draft = store.read(project)
        job = draft['polish']
        if job['id'] != job_id:
            return
        current = None

        def save(result):
            def update(state):
                state['current'] = current
                state['results'][str(current)] = result
            persist(update)

        def fail(message):
            def update(state):
                state.update(status='FAILED', error=message)
                row = state['results'].get(str(current))
                if row and row['state'] in ('SCORING', 'REWRITING', 'RESCORING'):
                    row.update(state='FAILED', reason=message)
            persist(update)

        try:
            provider = provider_factory()
            incomplete = []
            try:
                for number in job['queue']:
                    current = number
                    try:
                        await process_scene(draft, number, spans, units, provider, save)
                    except (AssessmentValidationError, LLMStructuredOutputError) as exc:
                        # Invalid content is local to this scene. Service and budget errors still stop the job.
                        reason = ('评分依据不完整或与台词不符。' if isinstance(exc, AssessmentValidationError)
                                  else '模型返回格式不符合要求。')
                        row = store.read(project)['polish']['results'][str(number)]
                        save({**row, 'state': 'FAILED', 'reason': reason + '已保留原稿，可单独重试。'})
                        incomplete.append(str(number))
            finally:
                await provider.close()
            if incomplete:
                message = f'第 {"、".join(incomplete)} 场未通过校验，已保留原稿。可展开查看原因，已完成的场次无需重评。'
                persist(lambda state: state.update(status='FAILED', error=message, current=None))
            else:
                persist(lambda state: state.update(status='DONE', current=None))
        except asyncio.CancelledError:
            if store.read(project)['polish']['id'] == job_id:
                fail('评分中断。已保留原稿和已完成的场次。')
            raise
        except Exception as exc:  # noqa: BLE001 - never expose provider credentials
            message = {
                'CURRENCY_BUDGET_EXHAUSTED': '剩余额度不足，未继续调用模型。',
                'INPUT_ENVELOPE_EXCEEDED': '本场超过模型输入上限。',
            }.get(str(exc), '模型调用或评分校验未完成，请检查服务与额度。')
            fail(message + ' 已停止，不会自动重试。')

    @router.post('/optimize')
    async def optimize(project: str, body: StartPolish):
        if not body.consent:
            raise HTTPException(400, '请先确认本次评分优化使用模型额度。')
        source_hash, spans, units = load_source(project)
        job_id = uuid.uuid4().hex

        def claim(draft):
            check_current(draft, body, source_hash)
            results = draft.get('polish', {}).get('results', {})
            queue = []
            for i, (_, scene) in enumerate(scenes(draft), 1):
                if body.scene is not None and i != body.scene:
                    continue
                if not any(b['kind'] == 'dialogue' for b in scene['blocks']):
                    continue
                row = results.get(str(i))
                if row and row['state'] in ('PROPOSED', 'UNCHANGED', 'BLOCKED', 'APPLIED', 'KEPT'):
                    continue
                queue.append(i)
            if not queue:
                raise HTTPException(409, '没有待评分的对白。已完成的场次不会重复计费。')
            draft['revision'] += 1
            draft['polish'] = {'id': job_id, 'status': 'RUNNING', 'updated': time.time(),
                               'queue': queue, 'current': queue[0], 'results': results}
            return draft

        draft = store.change(project, claim)
        task = asyncio.create_task(run(project, job_id, spans, units))
        tasks.add(task)
        task.add_done_callback(tasks.discard)
        return {'draft': public(draft)}

    @router.post('/decision')
    def decide(project: str, body: Decide):
        source_hash, _, _ = load_source(project)

        def apply(draft):
            check_current(draft, body, source_hash)
            row = draft.get('polish', {}).get('results', {}).get(str(body.scene))
            if not row or row['id'] != body.result_id or row['state'] not in ('PROPOSED', 'BLOCKED'):
                raise HTTPException(409, '此提案已处理或已失效。')
            _, scene = scenes(draft)[body.scene - 1]
            if row['base'] != digest(scene):
                raise HTTPException(409, '场景内容已变，请重新评分。')
            if body.choice == 'accept':
                if not body.checked or row['state'] != 'PROPOSED' or blocked(row['after']):
                    raise HTTPException(409, '请先核对原文、人物归属及全部修改。')
                candidate = updated_scene(scene, row['edits'])
                changed = {e['line_id'] for e in row['edits']}
                for old, new in zip(scene['blocks'], candidate['blocks'], strict=True):
                    if new['id'] in changed:
                        draft['edits'].append({'before': deepcopy(old), 'decision': body.model_dump(),
                                               'at': time.time()})
                        new['reviewed'] = True
                scene['blocks'] = candidate['blocks']
                row['state'] = 'APPLIED'
            else:
                row['state'] = 'KEPT'
            draft['revision'] += 1
            return draft
        return {'draft': public(store.change(project, apply))}

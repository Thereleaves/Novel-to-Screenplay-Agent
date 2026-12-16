"""Batched dialogue scoring, targeted rewriting and explicit per-line decisions."""
import asyncio
import time
import uuid
from copy import deepcopy
from typing import Literal

from fastapi import HTTPException
from pydantic import Field

from apps.api.draft_quality import (
    EDIT_BATCH,
    LABELS,
    RUBRIC,
    SCORE_BATCH,
    blocked,
    digest,
    line_report,
    low_scores,
    matches_lines,
    matches_score,
    rewrite,
    scene_input,
    scenes,
    score_lines,
    updated_scene,
)
from packages.agent.dialogue_quality import StrictModel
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
    line_id: str | None = None
    choice: Literal['accept', 'keep', 'restore']
    checked: bool = False
    risk_acknowledged: bool = False


def review_allowed(row):
    """Only an improved, fully scored proposal with model fidelity warnings is overridable."""
    if row['state'] != 'BLOCKED' or not row.get('edits'):
        return False
    totals = []
    for key in ('before', 'after'):
        report = row.get(key) or {}
        dimensions = report.get('dimensions', {})
        constraints = report.get('constraints', {})
        if set(dimensions) != set(LABELS) or set(constraints) != set(RUBRIC['hard_constraints']):
            return False
        scores = [item.get('score') for item in dimensions.values()]
        if any(type(value) is not int or not 1 <= value <= 5 for value in scores):
            return False
        if any(r['code'] == 'UNSUPPORTED_NUMERIC_SCORE' or
               (r['severity'] == 'BLOCK' and r['code'] != 'MODEL_CONSTRAINT_FAIL') for r in report['risks']):
            return False
        totals.append(sum(scores))
    return totals[1] > totals[0] and any(
        item['result'] in ('FAIL', 'UNCERTAIN') for item in row['after']['constraints'].values())


def public_result(row):
    # Compute on read so pre-existing results work without mutating the recorded assessment.
    if row.get('mode') == 'lines' or row['state'] != 'BLOCKED':
        return row
    allowed = review_allowed(row)
    reason = ('五项总分提高，但保真检查未全部通过。请对照原文，确认能接受下列风险后再采用。'
              if allowed else '复评未通过，且五项总分未提高或评分依据不足，不能采用。')
    return {**row, 'review_allowed': allowed, 'reason': row.get('skipped', '') + reason}


def active(draft):
    job = draft.get('polish', {})
    return job.get('status') == 'RUNNING' and time.time() - job['updated'] <= STEP_SECONDS + 30


def expose_status(draft):
    job = draft.get('polish')
    if job:
        job = draft['polish'] = {**job, 'results': {k: public_result(v) for k, v in job['results'].items()}}
    if job and job['status'] == 'RUNNING' and not active(draft):
        draft['polish'] = {**job, 'status': 'FAILED', 'error': '评分中断。已保存的结果保留，请确认后继续。'}
    elif job and job['status'] == 'FAILED' and job.get('error', '').startswith('改写不符合保护规则'):
        number = str(job['current'])
        row = job['results'].get(number, {})
        if row.get('before'):
            message = (f'第 {number} 场上次改写未通过检查，原稿和初评已保留。'
                       '确认后将按逐句评分重新评估。')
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


def restore_scene(draft, scene, row, body):
    # The existing decision log holds the exact pre-acceptance blocks, including review flags.
    originals = {entry['before']['id']: entry['before'] for entry in draft['edits']
                 if entry['decision'].get('result_id') == row['id'] and entry['decision'].get('choice') == 'accept'}
    original = {**scene, 'blocks': [originals.get(b['id'], b) for b in scene['blocks']]}
    if digest(original) != row['base']:
        raise HTTPException(409, '找不到匹配的原稿，未覆盖当前内容。')
    expected = updated_scene(original, row['edits'])
    for block in expected['blocks']:
        if block['id'] in originals:
            block['reviewed'] = True
    if expected != scene:
        raise HTTPException(409, '采用后场景已修改，未覆盖当前内容。')
    for block in scene['blocks']:
        if block['id'] in originals:
            draft['edits'].append({'before': block, 'decision': body.model_dump(), 'at': time.time()})
    scene['blocks'] = deepcopy(original['blocks'])
    row['state'] = 'BLOCKED' if blocked(row['after']) else 'PROPOSED'


def batches(keys, size):
    for offset in range(0, len(keys), size):
        yield keys[offset:offset + size]


def proposal_status(before, after):
    """Compare the same dimensions. Missing evidence must never earn points."""
    scores = before['scores']
    revised = after['scores']
    for rating in (before, after):
        if (set(rating['scores']) != set(LABELS)
                or set(rating['checks']) != set(RUBRIC['hard_constraints'])
                or any(v not in ('PASS', 'FAIL', 'UNCERTAIN') for v in rating['checks'].values())
                or any(v is not None and (type(v) is not int or not 1 <= v <= 5)
                       for v in rating['scores'].values())):
            return 'BLOCKED', False
    keys = [k for k, v in scores.items() if v is not None]
    if (not low_scores(before) or any(revised[k] is None for k in keys)
            or sum(revised[k] - scores[k] for k in keys) <= 0):
        return 'BLOCKED', False
    if any(v != 'PASS' for v in after['checks'].values()):
        return 'BLOCKED', len(keys) == len(LABELS)
    return 'PROPOSED', False


def summary(edits):
    states = {e['state'] for e in edits}
    return next((s for s in ('PROPOSED', 'BLOCKED', 'APPLIED', 'KEPT') if s in states), 'UNCHANGED')


async def fill_scores(provider, request, targets, report, save):
    pending = [key for key in targets if key not in report['lines']]
    for batch in batches(pending, SCORE_BATCH):
        try:
            async with asyncio.timeout(STEP_SECONDS):
                ratings = await score_lines(provider, request, batch)
        except LLMStructuredOutputError:
            # Later batches still have independent IDs and can be saved.
            ratings = {}
        report['lines'].update(ratings)
        save()
    return len(set(targets) - report['lines'].keys())


async def process_scene(draft, number, spans, units, provider, save):
    index, scene = scenes(draft)[number - 1]
    request, editable = scene_input(draft, spans, units[index], number, scene)
    speakers = {line.line_id: line.speaker_id for line in request.lines}
    previous = draft['polish']['results'].get(str(number), {})
    if previous.get('mode') == 'lines' and matches_lines(previous['before'], request):
        result = deepcopy(previous)
        result.pop('reason', None)
    else:
        result = {'id': uuid.uuid4().hex, 'base': digest(scene), 'mode': 'lines',
                  'before': line_report(request), 'edits': [], 'attempted': [],
                  'protected': [key for key in speakers if key not in editable]}
        # Preserve the restore operation for an adopted historical scene.
        legacy = previous.get('legacy') if previous.get('mode') == 'lines' else previous
        if legacy and legacy['state'] == 'APPLIED':
            result['legacy'] = legacy

    def checkpoint():
        save(result)

    result['state'] = 'SCORING'
    checkpoint()
    missing = await fill_scores(provider, request, speakers, result['before'], checkpoint)
    if missing:
        result.update(state='FAILED', reason=f'{missing} 句缺少有效评分。已保存其余分数，重试时只补评缺失的台词。')
        checkpoint()
        return False

    ratings = result['before']['lines']
    eligible = [k for k in speakers if k in editable and low_scores(ratings[k])]
    pending = [k for k in eligible if k not in result['attempted']]
    for batch in batches(pending, EDIT_BATCH):
        result['state'] = 'REWRITING'
        checkpoint()
        async with asyncio.timeout(STEP_SECONDS):
            edits, notice = await rewrite(provider, request, batch, ratings)
        if notice:
            result['skipped'] = result.get('skipped', '') + notice
        result['attempted'].extend(batch)
        result['edits'].extend({**e, 'speaker': speakers[e['line_id']]} for e in edits)
        checkpoint()

    if result.get('skipped'):
        result['reason'] = result['skipped']
    if result['edits']:
        candidate = updated_scene(scene, result['edits'])
        revised, _ = scene_input(draft, spans, units[index], number, candidate)
        if not matches_lines(result.get('after', {}), revised):
            result['after'] = line_report(revised)
        result['state'] = 'RESCORING'
        checkpoint()
        changed = [e['line_id'] for e in result['edits']]
        missing = await fill_scores(provider, revised, changed, result['after'], checkpoint)
        if missing:
            result.update(state='FAILED', reason=f'{missing} 句待补充复评。已保留原稿、初评分数和修改建议。')
            checkpoint()
            return False
        for edit in result['edits']:
            key = edit['line_id']
            edit['state'], edit['review_allowed'] = proposal_status(ratings[key], result['after']['lines'][key])
    result['state'] = summary(result['edits'])
    checkpoint()
    return True


def decide_line(draft, scene, row, body, spans, unit):
    edit = next((e for e in row['edits'] if e['line_id'] == body.line_id), None)
    allowed = ('APPLIED',) if body.choice == 'restore' else ('PROPOSED', 'BLOCKED')
    if not edit or edit.get('state') not in allowed:
        raise HTTPException(409, '该句提案已处理或已失效。')

    # Recover the exact scored snapshot even when siblings have been adopted independently.
    applied = {e['line_id'] for e in row['edits'] if e['state'] == 'APPLIED'}
    originals = {log['before']['id']: log['before'] for log in draft['edits']
                 if log['decision'].get('result_id') == row['id']
                 and log['decision']['choice'] == 'accept' and log['before']['id'] in applied}
    original = {**scene, 'blocks': [originals.get(b['id'], b) for b in scene['blocks']]}
    if applied != originals.keys() or digest(original) != row['base']:
        raise HTTPException(409, '场景内容已变，请重新评分。')
    changelog = {e['line_id']: e for e in row['edits']}
    for b in scene['blocks']:
        key = b['id']
        if key in applied and b != {**originals[key], 'text': changelog[key]['after'], 'reviewed': True}:
            raise HTTPException(409, '采用后台词已修改，未覆盖当前内容。')

    key = edit['line_id']
    block = next(b for b in scene['blocks'] if b['id'] == key)
    if body.choice == 'keep':
        edit['state'] = 'KEPT'
    else:
        before = row['before']['lines'][key]
        after = row['after']['lines'][key]
        status, overridable = proposal_status(before, after)
        if body.choice == 'accept':
            if not body.checked or (status != 'PROPOSED' and not (overridable and body.risk_acknowledged)):
                raise HTTPException(409, '请核对修改和保真风险，复评未改善的台词不能采用。')
            request, editable = scene_input(draft, spans, unit, body.scene, original)
            if key not in editable or not low_scores(before):
                raise HTTPException(409, '只能修改低分且未受保护的台词。')
            try:
                candidate = updated_scene(original, row['edits'])
            except (ValueError, KeyError):
                raise HTTPException(409, '提案与原句不一致，请重新评分。') from None
            revised, _ = scene_input(draft, spans, unit, body.scene, candidate)
            if not matches_lines(row['before'], request) or not matches_lines(row['after'], revised):
                raise HTTPException(409, '当前内容与评分版本不一致，请重新评分。')
        draft['edits'].append({'before': deepcopy(block), 'decision': body.model_dump(), 'at': time.time()})
        if body.choice == 'restore':
            block.update(originals[key])
            edit['state'] = status
        else:
            block.update(text=edit['after'], reviewed=True)
            edit['state'] = 'APPLIED'
    row['state'] = summary(row['edits'])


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
                        if not await process_scene(draft, number, spans, units, provider, save):
                            incomplete.append(str(number))
                    except LLMStructuredOutputError:
                        row = store.read(project)['polish']['results'][str(number)]
                        save({**row, 'state': 'FAILED', 'reason': '改写格式不符合要求，已保留原稿和评分。'})
                        incomplete.append(str(number))
            finally:
                await provider.close()
            if incomplete:
                message = f'第 {"、".join(incomplete)} 场尚未完成。已保存有效评分，可继续处理缺失的部分。'
                persist(lambda state: state.update(status='FAILED', error=message, current=None))
            else:
                persist(lambda state: state.update(status='DONE', current=None))
        except asyncio.CancelledError:
            if store.read(project)['polish']['id'] == job_id:
                fail('评分中断。已保留原稿和已完成的场次。')
            raise
        except Exception as exc:  # noqa: BLE001 - never expose provider credentials
            from apps.api.fulltext_draft import model_problem

            message = model_problem(exc) or '模型调用或评分校验未完成，请检查服务与额度。'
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
                if (row and row.get('mode') == 'lines'
                        and row['state'] in ('PROPOSED', 'UNCHANGED', 'BLOCKED', 'APPLIED', 'KEPT')):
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
        source_hash, spans, units = load_source(project)

        def apply(draft):
            check_current(draft, body, source_hash)
            row = draft.get('polish', {}).get('results', {}).get(str(body.scene))
            if row and row.get('mode') == 'lines':
                index, scene = scenes(draft)[body.scene - 1]
                legacy = row.get('legacy')
                if legacy and body.choice == 'restore' and body.result_id == legacy['id']:
                    restore_scene(draft, scene, legacy, body)
                    draft['polish']['results'][str(body.scene)] = legacy
                elif body.result_id == row['id']:
                    decide_line(draft, scene, row, body, spans, units[index])
                else:
                    raise HTTPException(409, '此提案已处理或已失效。')
                draft['revision'] += 1
                return draft
            states = ('APPLIED',) if body.choice == 'restore' else ('PROPOSED', 'BLOCKED')
            if not row or row['id'] != body.result_id or row['state'] not in states:
                raise HTTPException(409, '此提案已处理或已失效。')
            index, scene = scenes(draft)[body.scene - 1]
            if body.choice == 'restore':
                restore_scene(draft, scene, row, body)
            elif row['base'] != digest(scene):
                raise HTTPException(409, '场景内容已变，请重新评分。')
            elif body.choice == 'accept':
                if not body.checked:
                    raise HTTPException(409, '请先核对原文、人物归属及全部修改。')
                if ((row['state'] == 'BLOCKED' or blocked(row['after']))
                        and not (body.risk_acknowledged and review_allowed(row))):
                    raise HTTPException(409, '当前提案不可采用或尚未确认保真风险。')
                request, editable = scene_input(draft, spans, units[index], body.scene, scene)
                if not row['edits'] or any(e['line_id'] not in editable for e in row['edits']):
                    raise HTTPException(409, '受保护的台词不能修改。')
                candidate = updated_scene(scene, row['edits'])
                revised, _ = scene_input(draft, spans, units[index], body.scene, candidate)
                if not matches_score(row['before'], request) or not matches_score(row['after'], revised):
                    raise HTTPException(409, '当前内容与评分版本不一致，请重新评分。')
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
            if row.get('skipped'):
                row['reason'] = row['skipped']
            else:
                row.pop('reason', None)
            draft['revision'] += 1
            return draft
        return {'draft': public(store.change(project, apply))}

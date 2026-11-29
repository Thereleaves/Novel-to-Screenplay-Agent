"""Authorized seven-request successor with explicit per-scene content review.

Defaults to zero-call preflight. Each scene uses ADAPT -> DERIVE -> VERIFY once;
the next scene requires a source/result-bound AGENT receipt. Assembly revalidates
all seven candidates via the normal multi-scene path with a no-call provider.
Never retries, edits old STOPs, publishes partial output or overwrites evidence.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os

from packages.agent.chapter_analysis import fingerprint
from packages.agent.multi_scene_execution import execute_multi_scene
from packages.agent.narrative_layer_review import PROMPT_VERSION
from packages.agent.screenplay_normalization import RawScreenplayScene
from packages.agent.single_scene_execution import SingleSceneExecutionResult, execute_single_scene
from packages.agent.state import RunLifecycleStatus
from packages.domain import Phase, StoryStructure
from packages.infra.llm import DeepSeekProvider
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import prepare_kong_yiji_generation as preparation
from scripts.run_capacity_200k import PRICING, RecordedProvider, SettledBudget, implementation
from scripts.run_kong_yiji_attribution_probe import OUTPUT as LEDGER_PARENT
from scripts.run_kong_yiji_successor import PROJECT, ROOT, RUN, TrialProvider, sha
from scripts.run_last_ferry import write
from scripts.serve_fresh_workflow import ledger_rows

OUTPUT = ROOT / 'data/real_acceptance/kong-yiji-seven-scene-generation-20261129'
CARRY = 5556864
SAMPLE_PRIOR = 121388
SAMPLE_CAP = 500000
ROUND_CEILING = 7348624
TOTAL_CEILING = 10000000
MAX_CALLS = 7
PREPARED_HASHES = {
    'chapters.sqlite': 'f1143523798842a875621fd67bf4cb0a3fec28da328b77959114b79e7b9bfc32',
    'preparation.json': '2a8734b007d493c384d165502bccdbacd541d236274cb5eb090856126fea0ca3',
}
LEDGER_HASH = '47a24b4b55cbcaadc89edf17f3d4b9f9fa1a08e29b1f0887cf3e2658e73cadfa'
PROFILE = {'adapter': 'source-reviewed-single-scene-v1', 'model': 'deepseek-flash',
           'max_output_tokens': 8192, 'thinking': 'disabled', 'sdk_retries': 0,
           'automatic_json_repair': False, 'automatic_quote_repair': False}


def envelope(messages, response_format):
    payload = json.dumps({'messages': messages, 'response_format': response_format}, ensure_ascii=False)
    if len(payload) > 40000:
        raise ValueError('INPUT_ENVELOPE_EXCEEDED')
    bound = 2 * len(payload.encode()) + 4096
    return bound, bound * 2 + 8192 * 8


class GenerationBudget(SettledBudget):
    def reserve(self, *, model, messages, response_format):
        if model != 'deepseek-flash':
            raise ValueError('UNPRICED_MODEL')
        bound, amount = envelope(messages, response_format)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            carry, config = db.execute('SELECT carry,config FROM budget WHERE id=1').fetchone()
            if carry != CARRY or config != json.dumps(PRICING, sort_keys=True):
                raise ValueError('LEDGER_CHANGED')
            used, count, pending = db.execute(
                'SELECT coalesce(sum(charged),0),count(*),sum(CASE WHEN settled=0 THEN 1 ELSE 0 END) FROM calls').fetchone()
            if pending:
                raise ValueError('UNSETTLED_REQUEST_STOP')
            if count >= MAX_CALLS or 10 + count >= 17:
                raise ValueError('REQUEST_LIMIT_REACHED')
            if (SAMPLE_PRIOR + used + amount > SAMPLE_CAP
                    or carry + used + amount > min(ROUND_CEILING, TOTAL_CEILING)):
                raise ValueError('CURRENCY_BUDGET_EXHAUSTED')
            return db.execute('INSERT INTO calls(reserved,charged,input_bound) VALUES(?,?,?)',
                              (amount, amount, bound)).lastrowid


class OneSceneProvider(TrialProvider):
    def __init__(self, budget, key, messages):
        super().__init__(budget, key)
        self.expected_messages = json.loads(json.dumps(messages))
        self.used = False

    async def generate_json(self, **kwargs):
        # This also rejects VS1B quote repair, which is separate from SDK/JSON repair.
        if (self.used or kwargs.get('stage') != 'ADAPT_SCENE'
                or kwargs.get('prompt_version') != PROMPT_VERSION
                or kwargs.get('model_tier') != 'quality'
                or kwargs.get('response_model') is not RawScreenplayScene
                or kwargs.get('messages') != self.expected_messages):
            raise ValueError('ONLY_ONE_FROZEN_SCENE_REQUEST_AUTHORIZED')
        self.used = True
        return await super().generate_json(**kwargs)


class NoCallsProvider:
    async def generate_json(self, **kwargs):
        raise AssertionError('OFFLINE_ASSEMBLY_MUST_NOT_CALL_PROVIDER')


def inputs():
    for name, digest in PREPARED_HASHES.items():
        if sha(preparation.OUTPUT / name) != digest:
            raise ValueError('PREPARATION_CHANGED')
    if sha(LEDGER_PARENT / 'budget.sqlite') != LEDGER_HASH:
        raise ValueError('LATEST_LEDGER_CHANGED')
    config, rows = ledger_rows(LEDGER_PARENT / 'budget.sqlite')
    if (config[0] + sum(row[2] for row in rows) != CARRY or len(rows) != 2
            or any(row[4] != 1 for row in rows)):
        raise ValueError('LATEST_BALANCE_CHANGED')
    run, current = preparation.prepare()  # Rechecks parent/source; zero calls and writes.
    saved = json.loads((preparation.OUTPUT / 'preparation.json').read_text())
    if current != saved:
        raise ValueError('PREPARED_REQUESTS_CHANGED')
    restored, revision = ChapterCheckpointStore(preparation.OUTPUT / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=preparation.RUNTIME_SOURCE_HASH)
    if revision != 1 or restored.snapshot() != run.snapshot():
        raise ValueError('PREPARED_CHECKPOINT_CHANGED')
    return restored, saved


def plan(run, packet):
    hashes = implementation()
    for name in ('run_kong_yiji_generation.py', 'prepare_kong_yiji_generation.py',
                 'run_kong_yiji_successor.py', 'run_last_ferry.py', 'serve_fresh_workflow.py'):
        path = ROOT / 'scripts' / name
        hashes[path.relative_to(ROOT).as_posix()] = sha(path)
    schema = json.dumps(RawScreenplayScene.model_json_schema(), ensure_ascii=False)
    requests = []
    for request in packet['requests']:
        wire = DeepSeekProvider._with_schema(request['messages'], schema)
        _, amount = envelope(wire, {'type': 'json_object'})
        if amount > SAMPLE_CAP - SAMPLE_PRIOR:
            raise ValueError('SINGLE_REQUEST_RESERVATION_EXCEEDS_REMAINING_BUDGET')
        requests.append({'scene_id': request['scene_id'], 'input_binding': request['binding'],
                         'wire_messages_sha256': fingerprint(wire), 'reserve_micro_cny': amount})
    key = run.generation_key(preparation.TARGET_FORMAT, PROFILE, packet['narrative_reviews'])
    return {'version': 1, 'implementation': hashes, 'prepared_hashes': PREPARED_HASHES,
        'source_sha256': preparation.RUNTIME_SOURCE_HASH, 'parent_ledger_sha256': LEDGER_HASH,
        'profile': PROFILE, 'generation_key': key,
        'structure_artifact_id': f'experimental-structure:{PROJECT}:{key}', 'requests': requests,
        'schema_sha256': fingerprint(RawScreenplayScene.model_json_schema()),
        'carry_micro_cny': CARRY, 'sample_prior_calls': 10, 'sample_prior_micro_cny': SAMPLE_PRIOR,
        'max_new_requests': 7, 'sample_max_calls': 17, 'sample_max_micro_cny': SAMPLE_CAP,
        'original_round_ceiling_micro_cny': ROUND_CEILING, 'cumulative_micro_cny_limit': TOTAL_CEILING,
        'pricing_checked': '2026-11-29', 'pricing_source': PRICING['source'],
        'pricing': PRICING, 'accounting': 'Peak 2/8 CNY per million; conservative usage settlement, not invoice',
        'authorization': 'User replied continue to explicit seven-request successor proposal; sample cap raised 15 to 17, sample money 0.5 CNY and prior round 2 CNY / total 10 CNY unchanged.',
        'publication_allowed': False, 'old_stop_preserved': True,
        'stop': 'First transport/schema/normalization/verification/content failure or uncertain usage; no retries'}


def stop(reason, **details):
    if not (OUTPUT / 'STOP.json').exists():
        write(OUTPUT / 'STOP.json', {'reason': reason, 'publication_allowed': False, **details})


def ensure_open(directory):
    if (directory / 'STOP.json').exists():
        raise ValueError('TRIAL_STOPPED')
    if (directory / 'COMPLETE.json').exists():
        raise ValueError('TRIAL_ALREADY_COMPLETE')


def reviewed_prefix(directory, count, frozen):
    candidates = []
    for index in range(1, count + 1):
        result_path = directory / f'result-scene-{index}.json'
        review_path = directory / f'review-scene-{index}.json'
        if not result_path.is_file() or not review_path.is_file():
            raise ValueError('PREVIOUS_CONTENT_REVIEW_REQUIRED')
        result = json.loads(result_path.read_text())
        review = json.loads(review_path.read_text())
        if (result['status'] != 'VERIFIED_REQUIRES_CONTENT_REVIEW'
                or result['plan_sha256'] != fingerprint(frozen)
                or review.get('status') != 'PASS' or review.get('reviewer') != 'AGENT'
                or review.get('result_sha256') != sha(result_path)
                or review.get('source_sha256') != frozen['source_sha256']
                or review.get('scene_id') != frozen['requests'][index - 1]['scene_id']
                or not review.get('reason') or not review.get('checks')
                or review.get('publication_allowed') is not False):
            raise ValueError('PREVIOUS_CONTENT_REVIEW_INVALID')
        execution = SingleSceneExecutionResult.model_validate(result['execution'])
        if (execution.outcome != 'READY_TO_PUBLISH' or execution.logical_calls != 1
                or execution.candidate.scene_id != frozen['requests'][index - 1]['scene_id']):
            raise ValueError('PREVIOUS_SCENE_INVALID')
        candidates.append(execution.candidate)
    return tuple(candidates)


class _EndOfSavedPrefix(Exception):
    pass


async def validate_prefix(run, packet, frozen, candidates):
    """Use normal resume validation before spending on the next scene."""
    ids = {c.scene_id for c in candidates}

    async def fence(scene_id):
        if scene_id not in ids:
            raise _EndOfSavedPrefix

    try:
        state = run._state.model_copy(deep=True, update={'phase': Phase.ADAPT,
            'lifecycle_status': RunLifecycleStatus.PENDING, 'task': None,
            'structure_artifact_id': frozen['structure_artifact_id']})
        result = await execute_multi_scene(NoCallsProvider(), run._accepted, run._spans,
            state=state, structure_artifact_id=frozen['structure_artifact_id'],
            target_format=preparation.TARGET_FORMAT, narrative_reviews=packet['narrative_reviews'],
            resume_candidates=candidates, before_scene=fence)
    except _EndOfSavedPrefix:
        return
    if len(candidates) != 7 or result.outcome != 'READY_CANDIDATE' or result.logical_calls != 0:
        raise ValueError('SAVED_PREFIX_VALIDATION_FAILED')


def record_review(index, *, accepted, reason, checks):
    """Called only after explicit source/output inspection, not on a validation pass."""
    if type(accepted) is not bool or not reason.strip() or not checks:
        raise ValueError('EXPLICIT_CONTENT_JUDGMENT_REQUIRED')
    run, packet = inputs()
    frozen = plan(run, packet)
    if json.loads((OUTPUT / 'plan.json').read_text()) != frozen:
        raise ValueError('FROZEN_TRIAL_CHANGED')
    if type(index) is not int or index not in range(1, 8):
        raise ValueError('INVALID_SCENE_INDEX')
    ensure_open(OUTPUT)
    result_path = OUTPUT / f'result-scene-{index}.json'
    result = json.loads(result_path.read_text())
    if (result['status'] != 'VERIFIED_REQUIRES_CONTENT_REVIEW'
            or result['plan_sha256'] != fingerprint(frozen)):
        raise ValueError('CANNOT_APPROVE_FAILED_SCENE')
    receipt = {'scene_id': frozen['requests'][index - 1]['scene_id'], 'reviewer': 'AGENT',
        'status': 'PASS' if accepted else 'REJECT', 'reason': reason, 'checks': checks,
        'source_sha256': frozen['source_sha256'], 'result_sha256': sha(result_path),
        'publication_allowed': False, 'human_signoff': False}
    write(OUTPUT / f'review-scene-{index}.json', receipt)
    if not accepted:
        stop('CONTENT_REVIEW_FAILED', scene_index=index)
    return receipt


async def run_scene(index, run, packet, frozen, budget, provider_factory=None):
    if type(index) is not int or index not in range(1, 8):
        raise ValueError('INVALID_SCENE_INDEX')
    ensure_open(OUTPUT)
    if (OUTPUT / f'started-scene-{index}.json').exists():
        raise ValueError('NO_REPEAT_OR_RETRY')
    previous = reviewed_prefix(OUTPUT, index - 1, frozen)
    await validate_prefix(run, packet, frozen, previous)
    status = budget.status()
    if status['new_attempts'] != index - 1 or status['settled_attempts'] != status['new_attempts']:
        raise ValueError('BUDGET_SEQUENCE_OR_USAGE_CHANGED')
    write(OUTPUT / f'started-scene-{index}.json', {'scene_index': index, 'plan_sha256': fingerprint(frozen)})
    provider = None
    try:
        if provider_factory is None:
            from dotenv import load_dotenv
            load_dotenv(ROOT / '.env')
            key = os.environ.get('DEEPSEEK_API_KEY')
            if not key:
                raise ValueError('API_KEY_MISSING')
            base = OneSceneProvider(budget, key, packet['requests'][index - 1]['messages'])
        else:
            base = provider_factory(budget, packet['requests'][index - 1]['messages'])
        provider = RecordedProvider(base, OUTPUT, f'scene-{index}')
        scene = run._accepted.scenes[index - 1]
        story = StoryStructure(characters=run._accepted.characters, scenes=[scene],
            dialogues=[d for d in run._accepted.dialogues if d.scene_id == scene.id])
        state = run._state.model_copy(deep=True, update={'phase': Phase.ADAPT,
            'lifecycle_status': RunLifecycleStatus.RUNNING, 'task': None,
            'structure_artifact_id': frozen['structure_artifact_id']})
        execution = await execute_single_scene(provider, story,
            [s for s in run._spans if s.id in scene.source_span_ids], state=state,
            structure_artifact_id=frozen['structure_artifact_id'], scene_id=scene.id,
            target_format=preparation.TARGET_FORMAT, narrative_review=packet['narrative_reviews'][scene.id])
        status = budget.status()
        passed = (execution.outcome == 'READY_TO_PUBLISH' and execution.logical_calls == 1
                  and status['new_attempts'] == index and status['settled_attempts'] == index)
        result = {'status': 'VERIFIED_REQUIRES_CONTENT_REVIEW' if passed else 'FAILED',
            'execution': execution.model_dump(mode='json'), 'budget': status,
            'plan_sha256': fingerprint(frozen), 'publication_allowed': False}
        write(OUTPUT / f'result-scene-{index}.json', result)
        if not passed:
            stop('SCENE_EXECUTION_OR_USAGE_FAILED', scene_index=index, budget=status)
        return {'status': result['status'], 'scene_index': index, 'budget': status}
    except BaseException as exc:
        stop('GENERATION_FAILED', error_type=type(exc).__name__, scene_index=index, budget=budget.status())
        raise
    finally:
        if provider is not None:
            await provider.close()


async def assemble(run, packet, frozen):
    ensure_open(OUTPUT)
    status = GenerationBudget(OUTPUT / 'budget.sqlite').status()
    if status['new_attempts'] != 7 or status['settled_attempts'] != 7:
        raise ValueError('SEVEN_SETTLED_REQUESTS_REQUIRED')
    current, revision = ChapterCheckpointStore(OUTPUT / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=preparation.RUNTIME_SOURCE_HASH)
    if revision != 1 or current.snapshot() != run.snapshot():
        raise ValueError('GENERATION_BOUNDARY_CHANGED')
    candidates = reviewed_prefix(OUTPUT, 7, frozen)
    await validate_prefix(run, packet, frozen, candidates)
    write(OUTPUT / 'started-assembly.json', {'paid_calls_allowed': False})
    result = await run.generate_candidate(NoCallsProvider(), expected_fingerprint=run.snapshot()['fingerprint'],
        target_format=preparation.TARGET_FORMAT, narrative_reviews=packet['narrative_reviews'],
        generation_key=frozen['generation_key'], resume_candidates=candidates)
    if result.outcome != 'READY_CANDIDATE' or result.logical_calls != 0:
        stop('OFFLINE_AGGREGATION_FAILED')
        raise ValueError('OFFLINE_AGGREGATION_FAILED')
    store = ChapterCheckpointStore(OUTPUT / 'chapters.sqlite')
    revision = store.save(run, expected_revision=1, request_id='offline-seven-scene-assembly')
    restored, current = ChapterCheckpointStore(store.path, read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=preparation.RUNTIME_SOURCE_HASH)
    if current != revision or restored.snapshot() != run.snapshot():
        stop('ASSEMBLED_CHECKPOINT_CHANGED')
        raise ValueError('ASSEMBLED_CHECKPOINT_CHANGED')
    write(OUTPUT / 'assembled-result.json', {'generation': restored.generation_result(),
        'snapshot': restored.snapshot(), 'narrative_output_review': restored.narrative_output_review(),
        'publication_allowed': False, 'assembly_model_calls': 0})
    write(OUTPUT / 'COMPLETE.json', {'status': 'SEVEN_SCENE_READING_CANDIDATE_REQUIRES_FINAL_REVIEW',
        'revision': revision, 'paid_generation_requests': 7, 'assembly_model_calls': 0,
        'publication_allowed': False, 'performance_export_ready': False})
    return {'status': 'ASSEMBLED_UNPUBLISHED_CANDIDATE', 'revision': revision, 'new_model_calls': 0}


async def execute(action):
    run, packet = inputs()
    frozen = plan(run, packet)
    if action == 'preflight':
        return {'status': 'PREFLIGHT_NO_CALLS', 'requests': frozen['requests'], 'carry_micro_cny': CARRY,
                'max_new_calls': 7, 'sample_remaining_micro_cny': SAMPLE_CAP - SAMPLE_PRIOR}
    if action == 'init':
        OUTPUT.mkdir(mode=0o700, exist_ok=False)
        write(OUTPUT / 'plan.json', frozen)
        GenerationBudget(OUTPUT / 'budget.sqlite').create(CARRY)
        ChapterCheckpointStore(OUTPUT / 'chapters.sqlite').save(run, expected_revision=0, request_id='prepared-import')
        return {'status': 'INITIALIZED_NO_CALLS'}
    if json.loads((OUTPUT / 'plan.json').read_text()) != frozen:
        raise ValueError('FROZEN_TRIAL_CHANGED')
    budget = GenerationBudget(OUTPUT / 'budget.sqlite')
    if action == 'assemble':
        return await assemble(run, packet, frozen)
    return await run_scene(int(action[-1]), run, packet, frozen, budget)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', default='preflight',
                        choices=['preflight', 'init', 'assemble', *[f'scene-{i}' for i in range(1, 8)]])
    try:
        print(json.dumps(asyncio.run(execute(parser.parse_args().action)), ensure_ascii=False))
    except Exception as error:  # noqa: BLE001 -- Never print provider messages or credentials.
        print(json.dumps({'status': 'GENERATION_STOPPED', 'error_type': type(error).__name__}))
        raise SystemExit(2) from None

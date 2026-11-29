"""Three authorized tail scenes; keep four reviewed historical scene origins.

Default is a zero-call preflight. Old STOPs, inputs and candidates are immutable.
Mixed-version assembly is an explicitly sourced, unpublished offline composite,
NOT a resumed current-prompt cache or a published ChapterAnalysisSession result.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os

from packages.agent.chapter_analysis import fingerprint
from packages.agent.multi_scene_plan import build_multi_scene_plan
from packages.agent.narrative_layer_review import request_fingerprint, validate_narrative_review
from packages.agent.narrative_output_review import build_output_review
from packages.agent.narrative_presentation import validate_presentation
from packages.agent.screenplay_normalization import (
    RawScreenplayScene,
    normalize_duplicate_evidence,
    normalize_screenplay_scene,
)
from packages.agent.single_scene_execution import (
    SingleSceneExecutionResult,
    _validate,
    execute_single_scene,
)
from packages.agent.state import RunLifecycleStatus
from packages.agent.validation import derive_rolebook
from packages.domain import CanonicalScreenplay, Phase, ScreenplayBlockType, StoryStructure
from packages.infra.llm import DeepSeekProvider
from packages.prompts.screenplay_generate_v0_1 import PROMPT_VERSION
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import prepare_kong_yiji_generation as preparation
from scripts import run_kong_yiji_generation as prior
from scripts.run_capacity_200k import PRICING, RecordedProvider, SettledBudget, implementation
from scripts.run_kong_yiji_successor import PROJECT, ROOT, RUN, sha
from scripts.run_last_ferry import write
from scripts.serve_fresh_workflow import ledger_rows

OUTPUT = ROOT / 'data/real_acceptance/kong-yiji-generation-tail-20261129'
PARENT = prior.OUTPUT
REPORT = ROOT / 'notes/reviews/A_KONG_YIJI_GENERATION_TRIAL_2026-11-29.json'
REPORT_HASH = 'f1ff97d55e4b360b08fbcf50f646eaaaf401016789279dd340bb0f3146b5151f'
CARRY = 5675598
SAMPLE_PRIOR = 240122
SAMPLE_CAP = 500000
ROUND_CEILING = 7348624
TOTAL_CEILING = 10000000
MAX_CALLS = 3


def read(path):
    return json.loads(path.read_text('utf-8'))


class TailBudget(SettledBudget):
    def reserve(self, *, model, messages, response_format):
        if model != 'deepseek-flash':
            raise ValueError('UNPRICED_MODEL')
        bound, amount = prior.envelope(messages, response_format)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            carry, config = db.execute('SELECT carry,config FROM budget WHERE id=1').fetchone()
            if carry != CARRY or config != json.dumps(PRICING, sort_keys=True):
                raise ValueError('LEDGER_CHANGED')
            used, count, pending = db.execute(
                'SELECT coalesce(sum(charged),0),count(*),sum(CASE WHEN settled=0 THEN 1 ELSE 0 END) FROM calls').fetchone()
            if pending:
                raise ValueError('UNSETTLED_REQUEST_STOP')
            if count >= MAX_CALLS or 15 + count >= 18:
                raise ValueError('REQUEST_LIMIT_REACHED')
            if (SAMPLE_PRIOR + used + amount > SAMPLE_CAP
                    or carry + used + amount > min(ROUND_CEILING, TOTAL_CEILING)):
                raise ValueError('CURRENCY_BUDGET_EXHAUSTED')
            return db.execute('INSERT INTO calls(reserved,charged,input_bound) VALUES(?,?,?)',
                              (amount, amount, bound)).lastrowid


def scoped(run, index):
    scene = run._accepted.scenes[index - 1]
    return (StoryStructure(characters=run._accepted.characters, scenes=[scene],
        dialogues=[d for d in run._accepted.dialogues if d.scene_id == scene.id]),
        [s for s in run._spans if s.id in scene.source_span_ids])


def validate_record(directory, index, frozen, run, packet, *, prompt_version, require_review=True):
    """Validate unchanged output against ITS original binding, not a new label.

    Callers pin parent files or the new frozen plan before using this function.
    It shares strict normalization, presentation, evidence and derivation checks
    with the runtime; no input mutation, output repair or model invocation.
    """
    result_path = directory / f'result-scene-{index}.json'
    record = read(result_path)
    if (record['status'] != 'VERIFIED_REQUIRES_CONTENT_REVIEW'
            or record['plan_sha256'] != fingerprint(frozen) or record['publication_allowed'] is not False):
        raise ValueError('SCENE_RESULT_NOT_REUSABLE')
    execution = SingleSceneExecutionResult.model_validate(record['execution'])
    story, spans = scoped(run, index)
    scene = story.scenes[0]
    request = packet['requests'][index - 1]
    binding = request_fingerprint(request['messages'])
    candidate = execution.candidate
    if (execution.outcome != 'READY_TO_PUBLISH' or execution.logical_calls != 1
            or candidate is None or candidate.scene_id != scene.id
            or candidate.run_id != RUN or candidate.source_artifact_id != run._state.source_artifact_id
            or candidate.structure_artifact_id != frozen['structure_artifact_id']
            or candidate.screenplay.id != f'screenplay:{PROJECT}:{RUN}'
            or candidate.screenplay.project_id != PROJECT
            or candidate.target_format != preparation.TARGET_FORMAT
            or binding != request['binding'] or binding != frozen['requests'][index - 1]['input_binding']
            or candidate.narrative_request_binding != binding
            or execution.state.prompt_versions.get('screenplay_generate') != prompt_version):
        raise ValueError('SCENE_ORIGIN_BINDING_MISMATCH')
    raw_path = directory / f'structured-scene-{index}-001.json'
    capture = read(raw_path)
    if (capture['status'] != 'UNNORMALIZED_MODEL_OUTPUT' or capture['stage'] != 'ADAPT_SCENE'
            or capture['prompt_version'] != prior.PROMPT_VERSION or capture['published'] is not False):
        raise ValueError('RAW_CAPTURE_BINDING_MISMATCH')
    raw, _ = normalize_duplicate_evidence(RawScreenplayScene.model_validate(capture['response']))
    normalized = normalize_screenplay_scene(raw, scene=scene, structure=story, source_spans=spans,
        project_id=PROJECT, target_format=preparation.TARGET_FORMAT)
    if normalized != candidate.screenplay.scenes[0]:
        raise ValueError('RAW_CANONICAL_MISMATCH')
    annotation = validate_narrative_review(scene, spans, packet['narrative_reviews'][scene.id])
    if annotation['review'].get('presentation'):
        validate_presentation(normalized, annotation)
    books = [derive_rolebook(candidate.screenplay, b.character_id) for b in candidate.rolebooks]
    report = _validate(story, spans, candidate.screenplay, books)
    if books != candidate.rolebooks or not report.passed or report != candidate.validation:
        raise ValueError('SAVED_SCENE_VALIDATION_CHANGED')
    origin = {'scene_id': scene.id, 'directory': directory.relative_to(ROOT).as_posix()
        if directory.is_relative_to(ROOT) else 'temporary-test-fixture',
        'result_sha256': sha(result_path), 'raw_sha256': sha(raw_path),
        'request_binding': binding, 'screenplay_prompt_version': prompt_version}
    if require_review:
        review_path = directory / f'review-scene-{index}.json'
        review = read(review_path)
        if (review.get('status') != 'PASS' or review.get('reviewer') != 'AGENT'
                or review.get('scene_id') != scene.id or review.get('result_sha256') != sha(result_path)
                or review.get('source_sha256') != preparation.RUNTIME_SOURCE_HASH
                or review.get('publication_allowed') is not False or review.get('human_signoff') is not False
                or not review.get('reason') or not review.get('checks')):
            raise ValueError('SOURCE_BOUND_CONTENT_REVIEW_REQUIRED')
        origin['review_sha256'] = sha(review_path)
    return candidate, origin


def inputs():
    if sha(REPORT) != REPORT_HASH:
        raise ValueError('PARENT_REPORT_CHANGED')
    report = read(REPORT)
    for name, digest in report['frozen_sha256'].items():
        if sha(PARENT / name) != digest:
            raise ValueError('PARENT_EVIDENCE_CHANGED')
    for name, digest in prior.PREPARED_HASHES.items():
        if sha(preparation.OUTPUT / name) != digest:
            raise ValueError('PARENT_PREPARATION_CHANGED')
    config, rows = ledger_rows(PARENT / 'budget.sqlite')
    if (config[0] != 5556864 or config[0] + sum(r[2] for r in rows) != CARRY
            or len(rows) != 5 or any(r[4] != 1 for r in rows)
            or read(PARENT / 'STOP.json')['scene_index'] != 5):
        raise ValueError('LATEST_SETTLED_PARENT_REQUIRED')
    run, packet = preparation.prepare()
    restored, revision = ChapterCheckpointStore(PARENT / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=preparation.RUNTIME_SOURCE_HASH)
    if revision != 1 or restored.snapshot() != run.snapshot() or restored.generation_result() is not None:
        raise ValueError('ANALYSIS_INPUT_CHANGED')
    parent_packet, parent_plan = read(preparation.OUTPUT / 'preparation.json'), read(PARENT / 'plan.json')
    # All actual input facts/annotations must match; only versioned system policy differs.
    if (parent_packet['narrative_reviews'] != packet['narrative_reviews']
            or parent_packet['performance_plan'] != packet['performance_plan']
            or any(json.loads(old['messages'][1]['content']) != json.loads(new['messages'][1]['content'])
                for old, new in zip(parent_packet['requests'], packet['requests'], strict=True))):
        raise ValueError('CROSS_VERSION_SOURCE_CONTEXT_CHANGED')
    prefix = [validate_record(PARENT, i, parent_plan, run, parent_packet, prompt_version='v0.1.15')
              for i in range(1, 5)]
    return run, packet, parent_plan, prefix


def plan(run, packet, parent_plan, prefix):
    if PROMPT_VERSION != 'v0.1.16':
        raise ValueError('V016_REQUIRED')
    hashes = implementation()
    for name in ('run_kong_yiji_generation_tail.py', 'run_kong_yiji_generation.py',
                 'prepare_kong_yiji_generation.py', 'run_kong_yiji_successor.py',
                 'run_last_ferry.py', 'serve_fresh_workflow.py'):
        hashes[f'scripts/{name}'] = sha(ROOT / 'scripts' / name)
    schema = json.dumps(RawScreenplayScene.model_json_schema(), ensure_ascii=False)
    requests = []
    for i, request in enumerate(packet['requests'], 1):
        wire = DeepSeekProvider._with_schema(request['messages'], schema)
        _, amount = prior.envelope(wire, {'type': 'json_object'})
        if i >= 5 and amount > SAMPLE_CAP - SAMPLE_PRIOR:
            raise ValueError('REQUEST_RESERVATION_EXCEEDS_REMAINING_SAMPLE_BUDGET')
        requests.append({'scene_id': request['scene_id'], 'input_binding': request['binding'],
            'wire_messages_sha256': fingerprint(wire), 'reserve_micro_cny': amount, 'live_allowed': i >= 5})
    return {'version': 1, 'implementation': hashes, 'parent_report_sha256': REPORT_HASH,
        'parent_plan_sha256': sha(PARENT / 'plan.json'), 'parent_ledger_sha256': sha(PARENT / 'budget.sqlite'),
        'structure_artifact_id': parent_plan['structure_artifact_id'],
        'source_sha256': preparation.RUNTIME_SOURCE_HASH, 'input_snapshot': run.snapshot()['fingerprint'],
        'packet_sha256': fingerprint(packet), 'requests': requests, 'reused_origins': [p[1] for p in prefix],
        'profile': {**prior.PROFILE, 'screenplay_prompt_version': PROMPT_VERSION, 'allow_quote_repair': False},
        'schema_sha256': fingerprint(RawScreenplayScene.model_json_schema()), 'pricing': PRICING,
        'pricing_checked': '2026-11-29', 'carry_micro_cny': CARRY,
        'sample_prior_calls': 15, 'sample_prior_micro_cny': SAMPLE_PRIOR,
        'max_new_requests': MAX_CALLS, 'sample_max_calls': 18, 'sample_max_micro_cny': SAMPLE_CAP,
        'original_round_ceiling_micro_cny': ROUND_CEILING, 'cumulative_micro_cny_limit': TOTAL_CEILING,
        'authorization': 'User replied continue to explicit independent scenes 5-7 proposal: at most 3 additional requests, sample count cap 17 -> 18; sample 0.5 CNY / round 2 CNY / cumulative 10 CNY unchanged; first failure stops.',
        'assembly': 'Zero-call source-reviewed mixed-version composite; not current-prompt cache reuse or ChapterSession publication',
        'publication_allowed': False, 'stop': 'First failure or uncertain usage; no retry; preserve old STOP'}


def stop(reason, **details):
    if not (OUTPUT / 'STOP.json').exists():
        write(OUTPUT / 'STOP.json', {'reason': reason, 'publication_allowed': False, **details})


def ready():
    run, packet, parent_plan, prefix = inputs()
    frozen = plan(run, packet, parent_plan, prefix)
    prior.ensure_open(OUTPUT)
    if read(OUTPUT / 'plan.json') != frozen or read(OUTPUT / 'preparation.json') != packet:
        raise ValueError('FROZEN_TAIL_CHANGED')
    return run, packet, frozen, prefix


async def run_scene(index, *, provider_factory=None):
    if type(index) is not int or index not in (5, 6, 7):
        raise ValueError('ONLY_SCENES_5_TO_7_AUTHORIZED')
    run, packet, frozen, _ = ready()
    if (OUTPUT / f'started-scene-{index}.json').exists():
        raise ValueError('NO_REPEAT_OR_RETRY')
    for i in range(5, index):
        validate_record(OUTPUT, i, frozen, run, packet, prompt_version=PROMPT_VERSION)
    budget = TailBudget(OUTPUT / 'budget.sqlite')
    status = budget.status()
    if status['new_attempts'] != index - 5 or status['settled_attempts'] != index - 5:
        raise ValueError('BUDGET_SEQUENCE_OR_USAGE_CHANGED')
    write(OUTPUT / f'started-scene-{index}.json', {'scene_index': index, 'plan_sha256': fingerprint(frozen)})
    provider = None
    try:
        messages = packet['requests'][index - 1]['messages']
        if provider_factory is None:
            from dotenv import load_dotenv
            load_dotenv(ROOT / '.env')
            key = os.environ.get('DEEPSEEK_API_KEY')
            if not key:
                raise ValueError('API_KEY_MISSING')
            base = prior.OneSceneProvider(budget, key, messages)
        else:
            base = provider_factory(budget, messages)
        provider = RecordedProvider(base, OUTPUT, f'scene-{index}')
        story, spans = scoped(run, index)
        state = run._state.model_copy(deep=True, update={'phase': Phase.ADAPT,
            'lifecycle_status': RunLifecycleStatus.RUNNING, 'task': None,
            'structure_artifact_id': frozen['structure_artifact_id']})
        execution = await execute_single_scene(provider, story, spans, state=state,
            structure_artifact_id=frozen['structure_artifact_id'], scene_id=story.scenes[0].id,
            target_format=preparation.TARGET_FORMAT, allow_quote_repair=False,
            narrative_review=packet['narrative_reviews'][story.scenes[0].id])
        status = budget.status()
        passed = (execution.outcome == 'READY_TO_PUBLISH' and execution.logical_calls == 1
                  and status['new_attempts'] == index - 4 and status['settled_attempts'] == index - 4)
        record = {'status': 'VERIFIED_REQUIRES_CONTENT_REVIEW' if passed else 'FAILED',
            'execution': execution.model_dump(mode='json'), 'budget': status,
            'plan_sha256': fingerprint(frozen), 'publication_allowed': False}
        write(OUTPUT / f'result-scene-{index}.json', record)
        if not passed:
            stop('SCENE_EXECUTION_OR_USAGE_FAILED', scene_index=index, budget=status)
        return {'status': record['status'], 'scene_index': index, 'budget': status}
    except BaseException as exc:
        stop('GENERATION_FAILED', scene_index=index, error_type=type(exc).__name__, budget=budget.status())
        raise
    finally:
        if provider is not None:
            try:
                await provider.close()
            except BaseException as exc:
                stop('PROVIDER_CLOSE_FAILED', scene_index=index, error_type=type(exc).__name__)
                raise


def record_review(index, *, accepted, reason, checks):
    if (type(index) is not int or index not in (5, 6, 7) or type(accepted) is not bool
            or not isinstance(reason, str) or not reason.strip() or not checks):
        raise ValueError('EXPLICIT_CONTENT_REVIEW_REQUIRED')
    run, packet, frozen, _ = ready()
    candidate, origin = validate_record(OUTPUT, index, frozen, run, packet,
                                        prompt_version=PROMPT_VERSION, require_review=False)
    receipt = {'scene_id': candidate.scene_id, 'reviewer': 'AGENT',
        'status': 'PASS' if accepted else 'REJECT', 'reason': reason, 'checks': checks,
        'source_sha256': preparation.RUNTIME_SOURCE_HASH, 'result_sha256': origin['result_sha256'],
        'publication_allowed': False, 'human_signoff': False}
    write(OUTPUT / f'review-scene-{index}.json', receipt)
    if not accepted:
        stop('CONTENT_REVIEW_FAILED', scene_index=index)
    return receipt


def assemble():
    run, packet, frozen, prefix = ready()
    status = TailBudget(OUTPUT / 'budget.sqlite').status()
    if status['new_attempts'] != 3 or status['settled_attempts'] != 3:
        raise ValueError('THREE_SETTLED_TAIL_REQUESTS_REQUIRED')
    records = [*prefix, *[validate_record(OUTPUT, i, frozen, run, packet, prompt_version=PROMPT_VERSION)
                         for i in range(5, 8)]]
    state = run._state.model_copy(deep=True, update={'phase': Phase.ADAPT,
        'lifecycle_status': RunLifecycleStatus.PENDING, 'task': None,
        'structure_artifact_id': frozen['structure_artifact_id']})
    scene_plan = build_multi_scene_plan(run._accepted, run._spans,
        state=state, structure_artifact_id=frozen['structure_artifact_id'])
    if scene_plan.status != 'READY' or [c.scene_id for c, _ in records] != [s.scene_id for s in scene_plan.scenes]:
        raise ValueError('WHOLE_SCENE_SCOPE_CHANGED')
    write(OUTPUT / 'started-assembly.json', {'new_model_calls': 0, 'plan_sha256': fingerprint(frozen)})
    try:
        screenplay = CanonicalScreenplay(id=f'screenplay:{PROJECT}:{RUN}', project_id=PROJECT,
            scenes=[c.screenplay.scenes[0] for c, _ in records])
        speakers = list(dict.fromkeys(b.speaker_id for s in screenplay.scenes for b in s.blocks
                                     if b.block_type is ScreenplayBlockType.DIALOGUE))
        books = [derive_rolebook(screenplay, s) for s in speakers]
        validation = _validate(run._accepted, run._spans, screenplay, books)
        if not validation.passed:
            raise ValueError('AGGREGATE_VERIFY_FAILED')
        output_reviews = [build_output_review(s, [p for p in run._spans if p.id in s.source_span_ids],
            packet['narrative_reviews'][s.id], out)
            for s, out in zip(run._accepted.scenes, screenplay.scenes, strict=True)]
        result = {'status': 'SOURCE_REVIEWED_MIXED_PROMPT_READING_COMPOSITE',
            'screenplay': screenplay.model_dump(mode='json'),
            'rolebooks': [b.model_dump(mode='json') for b in books], 'validation': validation.model_dump(mode='json'),
            'origins': [o for _, o in records], 'output_review_packets': output_reviews,
            'analysis': run._accepted.model_dump(mode='json'), 'source_sha256': preparation.RUNTIME_SOURCE_HASH,
            'plan_sha256': fingerprint(frozen), 'assembly_model_calls': 0, 'publication_allowed': False,
            'human_signoff': False, 'performance_export_ready': False,
            'not_a_current_prompt_cache_or_published_session': True}
        write(OUTPUT / 'assembled-result.json', result)
        if read(OUTPUT / 'assembled-result.json') != result:
            raise ValueError('ASSEMBLY_READBACK_CHANGED')
        write(OUTPUT / 'COMPLETE.json', {'status': result['status'], 'assembly_model_calls': 0,
            'assembled_result_sha256': sha(OUTPUT / 'assembled-result.json'), 'new_paid_requests': 3,
            'publication_allowed': False, 'performance_export_ready': False, 'budget': status})
        return {'status': result['status'], 'scenes': 7, 'rolebooks': len(books), 'budget': status}
    except BaseException as exc:
        stop('OFFLINE_ASSEMBLY_FAILED', error_type=type(exc).__name__)
        raise


async def execute(action):
    if action in ('preflight', 'init'):
        run, packet, parent_plan, prefix = inputs()
        frozen = plan(run, packet, parent_plan, prefix)
        if action == 'preflight':
            return {'status': 'PREFLIGHT_NO_CALLS', 'reused_reviewed_scenes': 4,
                'new_requests': frozen['requests'][4:], 'carry_micro_cny': CARRY,
                'sample_remaining_micro_cny': SAMPLE_CAP - SAMPLE_PRIOR}
        OUTPUT.mkdir(mode=0o700, exist_ok=False)
        write(OUTPUT / 'plan.json', frozen)
        write(OUTPUT / 'preparation.json', packet)
        TailBudget(OUTPUT / 'budget.sqlite').create(CARRY)
        return {'status': 'INITIALIZED_NO_CALLS'}
    if action == 'assemble':
        return assemble()
    if action not in ('scene-5', 'scene-6', 'scene-7'):
        raise ValueError('INVALID_ACTION')
    return await run_scene(int(action[-1]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', default='preflight',
                        choices=['preflight', 'init', 'scene-5', 'scene-6', 'scene-7', 'assemble'])
    try:
        print(json.dumps(asyncio.run(execute(parser.parse_args().action)), ensure_ascii=False))
    except Exception as error:  # noqa: BLE001 -- Redact provider messages and source-bearing errors.
        print(json.dumps({'status': 'TAIL_STOPPED', 'error_type': type(error).__name__}))
        raise SystemExit(2) from None

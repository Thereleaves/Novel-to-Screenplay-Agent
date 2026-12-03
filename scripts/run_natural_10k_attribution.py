"""Seven bounded attribution requests; one explicit scene and review at a time.

Default preflight is free. Old STOPs and prepared checkpoints are read-only.
No retry, acceptance, generation, publication or unattended next-scene loop.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from packages.agent.chapter_analysis import fingerprint
from packages.agent.dialogue_normalization import RawDialogueSet, normalize_dialogue_set
from packages.domain import SourceSpan, StoryStructure
from packages.infra.llm import DeepSeekProvider
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import prepare_natural_10k_attribution as prep
from scripts.run_capacity_200k import PRICING, SettledBudget, implementation
from scripts.run_last_ferry import write
from scripts.run_natural_10k_successor import provider_for, stop
from scripts.serve_fresh_workflow import ledger_rows

ROOT = prep.ROOT
REPORT = ROOT / 'notes/reviews/A_NATURAL_10K_ATTRIBUTION_PREPARATION_2026-11-29.json'
OUTPUT = ROOT / 'data/real_acceptance/natural-10k-attribution-live-20261129'
SOURCE_HASH = '74e77b212ff7f53dae6689b60584d28712d08296a607ee83e19dcae2fbd86800'
SNAPSHOT = '57c8e3254e7bef86efece856ef39a5b6226b50a0df7a6faac8ba2ceb49185e07'
LEDGER_HASH = '50ae43eb573dc699fa4aa0f65428f759fa1f33a74f7b1571074134b7d666e9d3'
CARRY, LIMIT, ROUND_CEILING, TOTAL_CEILING = 5790336, 200000, 7348624, 10000000
MAX_REQUESTS, MAX_OUTPUT = 7, 4096
sha, read, check_guards = prep.parent.sha, prep.parent.read, prep.parent.check_guards


def validate_authority(value):
    fixed = {'version': 1, 'scope': 'NATURAL_10K_ATTRIBUTION_20261129', 'granted': True,
        'source_file_sha256': SOURCE_HASH, 'prepared_snapshot_fingerprint': SNAPSHOT,
        'parent_ledger_sha256': LEDGER_HASH, 'carry_micro_cny': CARRY,
        'max_new_requests': MAX_REQUESTS, 'additional_micro_cny_limit': LIMIT,
        'original_round_ceiling_micro_cny': ROUND_CEILING, 'cumulative_ceiling_micro_cny': TOTAL_CEILING,
        'stage': 'ATTRIBUTE_DIALOGUE', 'unit_index': 0, 'first_failure_stop': True}
    if (not isinstance(value, dict) or set(value) != set(fixed) | {'approval_text', 'pricing_checked'}
            or any(type(value[k]) is not type(v) or value[k] != v for k, v in fixed.items())
            or any(not isinstance(value[k], str) or not value[k].strip()
                   for k in ('approval_text', 'pricing_checked'))):
        raise ValueError('SEVEN_ATTRIBUTION_REQUEST_AUTHORIZATION_REQUIRED')


def packet_for(run, guarded):
    after = prep.validate_boundary(run)
    requests = prep.verify_attribution_projection(after)['requests']
    if len(requests) != MAX_REQUESTS:
        raise ValueError('ONLY_SEVEN_PREPARED_SCENES_ALLOWED')
    hashes = implementation()
    for name in ('run_natural_10k_attribution.py', 'prepare_natural_10k_attribution.py',
        'prepare_natural_10k_content_review.py', 'review_natural_10k_partition.py',
        'prepare_natural_10k_successor.py', 'run_natural_10k_successor.py',
        'run_natural_10k_structure_probe.py', 'run_last_ferry.py', 'serve_fresh_workflow.py'):
        hashes[f'scripts/{name}'] = sha(ROOT / 'scripts' / name)
    return {'source_file_sha256': SOURCE_HASH, 'source_sha256': run.snapshot()['source_sha256'],
        'snapshot_fingerprint': run.snapshot()['fingerprint'], 'checkpoint_fingerprint': fingerprint(run.checkpoint()),
        'project_id': run.snapshot()['project_id'], 'run_id': run.snapshot()['run_id'],
        'story': after.normalized().structure.model_dump(mode='json'),
        'source_spans': [s.model_dump(mode='json') for s in after.source_spans],
        'requests': requests, 'guarded_sha256': guarded, 'implementation': hashes}


def prepare():
    report = read(REPORT)
    directory = ROOT / report['real_evidence']['prepared_directory']
    prep.verify_saved(directory)
    _, run, previous = prep.prepare()
    guarded = dict(previous['summary']['protected_sha256'])
    guarded[REPORT.relative_to(ROOT).as_posix()] = sha(REPORT)
    guarded.update({(directory / name).relative_to(ROOT).as_posix(): digest
                    for name, digest in report['real_evidence']['files_sha256'].items()})
    for name, digest in report['implementation_sha256'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('PREPARED_IMPLEMENTATION_CHANGED')
    ledger = ROOT / report['accounting']['latest_ledger']
    config, rows = ledger_rows(ledger)
    if (sha(ledger) != LEDGER_HASH or config != (5768870, json.dumps(PRICING, sort_keys=True))
            or len(rows) != 1 or rows[0][4] != 1 or rows[0][2] != 21466
            or config[0] + sum(r[2] for r in rows) != CARRY):
        raise ValueError('LATEST_SETTLED_PARENT_LEDGER_REQUIRED')
    check_guards(guarded)
    return run, packet_for(run, guarded)


def http_messages(request):
    return DeepSeekProvider._with_schema(request['messages'], json.dumps(RawDialogueSet.model_json_schema(), ensure_ascii=False))


def envelope(messages, response_format):
    payload = json.dumps({'messages': messages, 'response_format': response_format}, ensure_ascii=False)
    if len(payload) > 40000:
        raise ValueError('INPUT_ENVELOPE_EXCEEDED')
    bound = 2 * len(payload.encode()) + 4096
    return bound, bound * PRICING['input_cny_per_million'] + MAX_OUTPUT * PRICING['output_cny_per_million']


def plan(packet, authority):
    validate_authority(authority)
    if packet['source_file_sha256'] != SOURCE_HASH or packet['snapshot_fingerprint'] != SNAPSHOT:
        raise ValueError('PREPARED_CANDIDATE_REQUIRED')
    amounts = [envelope(http_messages(r), {'type': 'json_object'})[1] for r in packet['requests']]
    if len(amounts) != MAX_REQUESTS or max(amounts) > LIMIT:
        raise ValueError('REQUEST_RESERVATION_EXCEEDS_LIMIT')
    return {'kind': 'NATURAL_10K_ATTRIBUTION_TRIAL', 'version': 1, 'preparation': packet,
        'authority': authority, 'pricing': PRICING, 'max_output_tokens': MAX_OUTPUT,
        'request_reservations_micro_cny': amounts, 'sdk_retries': 0, 'automatic_json_repair': False,
        'automatic_quote_repair': False, 'thinking': 'disabled', 'acceptance_allowed': False,
        'generation_allowed': False, 'publication_allowed': False,
        'next_scene_requires': 'All prior normalized results with bound AGENT PASS reviews'}


class AttributionBudget(SettledBudget):
    def __init__(self, path, frozen, index=None):
        validate_authority(frozen['authority'])
        self.frozen, self.index = frozen, index
        super().__init__(path, max_attempts=MAX_REQUESTS)

    def create(self, carry_micro_cny):
        if carry_micro_cny != CARRY:
            raise ValueError('WRONG_CARRY')
        super().create(carry_micro_cny)
        with self.connect() as db:
            db.execute('CREATE TABLE attribution_plan (id INTEGER PRIMARY KEY CHECK(id=1), digest TEXT NOT NULL)')
            db.execute('INSERT INTO attribution_plan VALUES(1,?)', (fingerprint(self.frozen),))

    def check_binding(self, db):
        if (db.execute('SELECT carry,config FROM budget WHERE id=1').fetchone()
                != (CARRY, json.dumps(PRICING, sort_keys=True))
                or db.execute('SELECT digest FROM attribution_plan WHERE id=1').fetchone()
                != (fingerprint(self.frozen),)):
            raise ValueError('ATTRIBUTION_BUDGET_BINDING_CHANGED')

    def require_calls(self, count):
        with self.connect() as db:
            self.check_binding(db)
            rows = db.execute('SELECT settled FROM calls ORDER BY id').fetchall()
            if len(rows) != count or any(r[0] != 1 for r in rows):
                raise ValueError('REQUEST_COUNT_OR_SETTLEMENT_MISMATCH')

    def reserve(self, *, model, messages, response_format):
        index = self.index
        if type(index) is not int or not 1 <= index <= MAX_REQUESTS:
            raise ValueError('EXPLICIT_SCENE_INDEX_REQUIRED')
        if (model != PRICING['model'] or response_format != {'type': 'json_object'}
                or messages != http_messages(self.frozen['preparation']['requests'][index - 1])):
            raise ValueError('ONLY_FROZEN_HTTP_REQUEST_ALLOWED')
        bound, amount = envelope(messages, response_format)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            self.check_binding(db)
            used, count, pending = db.execute(
                'SELECT coalesce(sum(charged),0),count(*),coalesce(sum(CASE WHEN settled=0 THEN 1 ELSE 0 END),0) FROM calls').fetchone()
            if pending:
                raise ValueError('UNSETTLED_REQUEST_STOP')
            if count != index - 1 or count >= MAX_REQUESTS:
                raise ValueError('REQUEST_SEQUENCE_OR_LIMIT_CHANGED')
            if used + amount > LIMIT or CARRY + used + amount > min(ROUND_CEILING, TOTAL_CEILING):
                raise ValueError('ATTRIBUTION_CURRENCY_BUDGET_EXHAUSTED')
            return db.execute('INSERT INTO calls(reserved,charged,input_bound) VALUES(?,?,?)',
                              (amount, amount, bound)).lastrowid

    def settle(self, reservation, prompt_tokens, completion_tokens):
        if type(completion_tokens) is int and completion_tokens > MAX_OUTPUT:
            raise ValueError('USAGE_EXCEEDS_PROFILE')
        super().settle(reservation, prompt_tokens, completion_tokens)


def initialize(directory, run, packet, authority):
    frozen = plan(packet, authority)
    if packet != packet_for(run, packet['guarded_sha256']):
        raise ValueError('PREPARED_CANDIDATE_BINDING_CHANGED')
    check_guards(packet['guarded_sha256'])
    directory.mkdir(mode=0o700, exist_ok=False)
    write(directory / 'plan.json', frozen)
    AttributionBudget(directory / 'budget.sqlite', frozen).create(CARRY)
    store = ChapterCheckpointStore(directory / 'chapters.sqlite')
    store.path.chmod(0o600)
    revision = store.save(run, expected_revision=0, request_id='offline-confirmed-candidate-copy')
    write(directory / 'import.json', {'revision': revision, 'checkpoint_fingerprint': fingerprint(run.checkpoint()),
        'database_sha256': sha(store.path), 'new_model_calls': 0})
    verify_base(directory, packet)
    return {'status': 'INITIALIZED_NO_CALLS', 'revision': revision, 'max_requests': MAX_REQUESTS}


def verify_base(directory, packet):
    frozen = read(directory / 'plan.json')
    if frozen != plan(packet, frozen.get('authority')):
        raise ValueError('FROZEN_ATTRIBUTION_TRIAL_CHANGED')
    check_guards(packet['guarded_sha256'])
    database = directory / 'chapters.sqlite'
    digest = sha(database)
    run, revision = ChapterCheckpointStore(database, read_only=True).load(project_id=packet['project_id'],
        run_id=packet['run_id'], expected_source_sha256=packet['source_sha256'])
    prep.validate_boundary(run)
    if (revision != 1 or packet != packet_for(run, packet['guarded_sha256']) or sha(database) != digest
            or read(directory / 'import.json') != {'revision': 1, 'checkpoint_fingerprint': fingerprint(run.checkpoint()),
                                                   'database_sha256': digest, 'new_model_calls': 0}):
        raise ValueError('IMPORTED_CANDIDATE_CHANGED')
    budget = AttributionBudget(directory / 'budget.sqlite', frozen)
    with budget.connect() as db:
        budget.check_binding(db)
    return frozen


def normalized_for(packet, index, raw):
    story = StoryStructure.model_validate(packet['story'])
    spans = [SourceSpan.model_validate(s) for s in packet['source_spans']]
    return normalize_dialogue_set(raw, story.scenes[index - 1], story.characters, spans).model_dump(mode='json')


def verify_result(directory, packet, index):
    result = read(directory / f'result-scene-{index}.json')
    raw = read(directory / f'structured-scene-{index}-001.json')
    request = packet['requests'][index - 1]
    if (raw.get('status') != 'UNNORMALIZED_MODEL_OUTPUT' or raw.get('stage') != 'ATTRIBUTE_DIALOGUE'
            or raw.get('prompt_version') != request['prompt_version']
            or result.get('request_fingerprint') != request['fingerprint']
            or result.get('normalized') != normalized_for(packet, index, RawDialogueSet.model_validate(raw['response']))
            or result.get('raw_sha256') != sha(directory / f'structured-scene-{index}-001.json')):
        raise ValueError('SAVED_ATTRIBUTION_RESULT_CHANGED')
    expected = 'PENDING_REVIEW_STOP' if result['normalized']['pending_review_ids'] else 'NORMALIZED_REQUIRES_CONTENT_REVIEW'
    if result.get('status') != expected or result.get('applied_to_session') is not False or result.get('published') is not False:
        raise ValueError('SAVED_ATTRIBUTION_STATUS_CHANGED')
    return result


def require_index(index):
    if type(index) is not int or not 1 <= index <= MAX_REQUESTS:
        raise ValueError('ONLY_FIRST_UNIT_SEVEN_SCENES_ALLOWED')


def ensure_next(directory, packet, index):
    require_index(index)
    if (directory / 'STOP.json').exists():
        raise ValueError('TRIAL_STOPPED')
    if any((directory / f'{prefix}-scene-{index}.json').exists() for prefix in ('started', 'result', 'review')):
        raise ValueError('NO_REPEAT_OR_RETRY')
    for previous in range(1, index):
        if not (directory / f'review-scene-{previous}.json').is_file():
            raise ValueError('PREVIOUS_CONTENT_REVIEW_REQUIRED')
        result = verify_result(directory, packet, previous)
        review = read(directory / f'review-scene-{previous}.json')
        if (result['status'] != 'NORMALIZED_REQUIRES_CONTENT_REVIEW'
                or review.get('status') != 'PASS' or review.get('reviewer') != 'AGENT'
                or review.get('result_sha256') != sha(directory / f'result-scene-{previous}.json')
                or review.get('request_fingerprint') != packet['requests'][previous - 1]['fingerprint']
                or not isinstance(review.get('reason'), str) or not review['reason'].strip()):
            raise ValueError('PREVIOUS_CONTENT_REVIEW_INVALID')


def review_scene(directory, packet, index, verdict, reason):
    require_index(index)
    verify_base(directory, packet)
    if verdict not in ('PASS', 'FAIL') or not isinstance(reason, str) or not reason.strip():
        raise ValueError('EXPLICIT_CONTENT_REVIEW_REQUIRED')
    result = verify_result(directory, packet, index)
    if verdict == 'PASS' and ((directory / 'STOP.json').exists() or result['status'] != 'NORMALIZED_REQUIRES_CONTENT_REVIEW'):
        raise ValueError('CANNOT_APPROVE_STOPPED_RESULT')
    write(directory / f'review-scene-{index}.json', {'status': verdict, 'reviewer': 'AGENT', 'reason': reason,
        'result_sha256': sha(directory / f'result-scene-{index}.json'),
        'request_fingerprint': packet['requests'][index - 1]['fingerprint'], 'human_signoff': False})
    if verdict == 'FAIL':
        stop(directory, 'CONTENT_REVIEW_FAILED', f'scene-{index}')
    return {'status': verdict, 'scene': index, 'new_model_calls': 0}


def real_factory(budget, directory, request):
    provider = provider_for(budget, directory, request)
    provider.provider.max_output_tokens = MAX_OUTPUT
    return provider


def call_traces(provider):
    # Record actual telemetry even if normalization fails; never persist error bodies.
    return [{key: getattr(record, key) for key in ('stage', 'model', 'model_tier', 'prompt_version',
        'prompt_tokens', 'completion_tokens', 'total_tokens', 'latency_ms', 'ok', 'repaired', 'request_id', 'finish_reason')}
        for record in getattr(getattr(provider, 'logger', None), 'records', [])]


async def run_scene(directory, packet, index, *, factory=real_factory):
    frozen = verify_base(directory, packet)
    ensure_next(directory, packet, index)
    budget = AttributionBudget(directory / 'budget.sqlite', frozen, index)
    budget.require_calls(index - 1)
    request = packet['requests'][index - 1]
    write(directory / f'started-scene-{index}.json', {'scene_id': request['scene_id'],
        'request_fingerprint': request['fingerprint'], 'plan_sha256': sha(directory / 'plan.json')})
    provider = None
    try:
        provider = factory(budget, directory, f'scene-{index}')
        raw = await provider.generate_json(stage='ATTRIBUTE_DIALOGUE', messages=request['messages'],
            response_model=RawDialogueSet, model_tier='fast', prompt_version=request['prompt_version'])
        normalized = normalized_for(packet, index, raw)
        budget.require_calls(index)
        result = {'status': 'PENDING_REVIEW_STOP' if normalized['pending_review_ids'] else 'NORMALIZED_REQUIRES_CONTENT_REVIEW',
            'request_fingerprint': request['fingerprint'], 'normalized': normalized, 'traces': call_traces(provider),
            'raw_sha256': sha(directory / f'structured-scene-{index}-001.json'), 'budget': budget.status(),
            'applied_to_session': False, 'published': False}
        write(directory / f'result-scene-{index}.json', result)
        verify_result(directory, packet, index)
        verify_base(directory, packet)
        if normalized['pending_review_ids']:
            stop(directory, 'PENDING_REVIEW', f'scene-{index}')
        return {'status': result['status'], 'scene': index, 'lines': len(normalized['dialogue_lines']), 'budget': budget.status()}
    except BaseException as exc:
        stop(directory, type(exc).__name__, f'scene-{index}')
        if not (directory / f'result-scene-{index}.json').exists():
            write(directory / f'result-scene-{index}.json', {'status': 'FAILED_STOPPED',
                'error_type': type(exc).__name__, 'request_fingerprint': request['fingerprint'],
                'budget': budget.status(), 'traces': call_traces(provider), 'applied_to_session': False, 'published': False})
        raise
    finally:
        if provider:
            try:
                await provider.close()
            except BaseException:
                stop(directory, 'PROVIDER_CLOSE_FAILED', f'scene-{index}')
                raise


def verify_saved(directory, packet):
    frozen = verify_base(directory, packet)
    before = {p.name: sha(p) for p in directory.iterdir() if p.is_file()}
    if directory.stat().st_mode & 0o777 != 0o700 or any(p.stat().st_mode & 0o777 != 0o600 for p in directory.iterdir()):
        raise ValueError('PRIVATE_PERMISSIONS_REQUIRED')
    results, started = [], []
    for index in range(1, MAX_REQUESTS + 1):
        request = packet['requests'][index - 1]
        marker = directory / f'started-scene-{index}.json'
        if marker.exists():
            if read(marker) != {'scene_id': request['scene_id'], 'request_fingerprint': request['fingerprint'],
                                'plan_sha256': sha(directory / 'plan.json')}:
                raise ValueError('SAVED_START_MARKER_CHANGED')
            started.append(index)
        path = directory / f'result-scene-{index}.json'
        if not path.exists():
            continue
        if not marker.exists():
            raise ValueError('SAVED_START_MARKER_REQUIRED')
        result = read(path)
        if result['status'] != 'FAILED_STOPPED':
            verify_result(directory, packet, index)
        elif not (directory / 'STOP.json').exists():
            raise ValueError('FAILED_RESULT_REQUIRES_STOP')
        review_path = directory / f'review-scene-{index}.json'
        review = read(review_path) if review_path.exists() else None
        if review and (review.get('result_sha256') != sha(path)
                or review.get('request_fingerprint') != request['fingerprint']
                or review.get('reviewer') != 'AGENT' or review.get('human_signoff') is not False
                or review.get('status') not in ('PASS', 'FAIL')
                or not isinstance(review.get('reason'), str) or not review['reason'].strip()
                or (review['status'] == 'PASS' and result['status'] != 'NORMALIZED_REQUIRES_CONTENT_REVIEW')
                or (review['status'] == 'FAIL' and not (directory / 'STOP.json').exists())):
            raise ValueError('SAVED_CONTENT_REVIEW_CHANGED')
        results.append({'scene': index, 'status': result['status'], 'review': review['status'] if review else None})
    budget = AttributionBudget(directory / 'budget.sqlite', frozen).status()
    if (started != list(range(1, len(started) + 1)) or budget['new_attempts'] > len(started)
            or budget['new_attempts'] < len(started) - 1
            or budget['new_attempts'] > MAX_REQUESTS or budget['accounted_cny'] > (CARRY + LIMIT) / 1000000
            or {p.name: sha(p) for p in directory.iterdir() if p.is_file()} != before):
        raise ValueError('SAVED_BUDGET_OR_FILES_CHANGED')
    incomplete = len(started) != len(results)
    return {'status': 'INCOMPLETE_LOCKED_NO_CALLS' if incomplete else 'READBACK_VERIFIED_NO_CALLS',
        'stopped': (directory / 'STOP.json').exists(),
        'scenes': results, 'budget': budget, 'accepted_units': 0, 'generated': False, 'published': False}


async def execute(args):
    run, packet = prepare()
    if args.action == 'preflight':
        return {'status': 'PREFLIGHT_NO_CALLS', 'requests': len(packet['requests']), 'carry_micro_cny': CARRY,
            'reservations_micro_cny': [envelope(http_messages(r), {'type': 'json_object'})[1] for r in packet['requests']]}
    if args.action == 'init':
        if args.authorization is None:
            raise ValueError('EXPLICIT_AUTHORIZATION_REQUIRED')
        return initialize(OUTPUT, run, packet, read(args.authorization))
    if args.authorization is not None:
        raise ValueError('CANNOT_REPLACE_FROZEN_AUTHORITY')
    if args.action == 'verify':
        return verify_saved(OUTPUT, packet)
    if args.action == 'review':
        return review_scene(OUTPUT, packet, args.scene, args.verdict, args.reason)
    return await run_scene(OUTPUT, packet, args.scene)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', default='preflight', choices=['preflight', 'init', 'scene', 'review', 'verify'])
    parser.add_argument('--authorization', type=Path)
    parser.add_argument('--scene', type=int)
    parser.add_argument('--verdict', choices=['PASS', 'FAIL'])
    parser.add_argument('--reason')
    try:
        result = asyncio.run(execute(parser.parse_args(argv)))
    except Exception as exc:  # noqa: BLE001 -- CLI must not expose provider error bodies or credentials.
        print(json.dumps({'status': 'ATTRIBUTION_BLOCKED', 'error_type': type(exc).__name__}))
        raise SystemExit(2) from None
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()

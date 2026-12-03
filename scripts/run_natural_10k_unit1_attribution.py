"""Independent second-unit attribution: one request/review at a time, no import.

Default preflight is free. A new immutable plan binds source-reviewed evidence,
actual context-injected messages, authorization, code and cumulative accounting.
No acceptance, generation, publication, retries or automatic content approval.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.dialogue_normalization import RawDialogueSet
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import apply_structure_source_plan as source_plan
from scripts import run_natural_10k_attribution as prior
from scripts.run_capacity_200k import PRICING, SettledBudget, implementation
from scripts.run_last_ferry import write
from scripts.run_natural_10k_successor import stop
from scripts.serve_fresh_workflow import ledger_rows

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'data/real_acceptance/natural-10k-unit1-attribution-live-20261130'
REPORT = ROOT / 'notes/reviews/A_NATURAL_10K_SECOND_UNIT_SOURCE_REVIEW_2026-11-30.json'
CHECKPOINT = '068f14eee0416d5449605cd4c08e27d6af216c08a957806702d8e21d70d16ad1'
LEDGER_HASH = '3c67c31bc1b72862b74c0c04fc172c595c88ff6d4ef68eeef143b785e7d8beb0'
CARRY, LIMIT, ROUND_CEILING, TOTAL_CEILING = 5861092, 300000, 7348624, 10000000
MAX_REQUESTS, MAX_OUTPUT = 5, 4096
sha, read = source_plan.sha, source_plan.read


def check_guards(guards):
    if any(sha(ROOT / path) != digest for path, digest in guards.items()):
        raise ValueError('FROZEN_EVIDENCE_OR_IMPLEMENTATION_CHANGED')


def code_hashes():
    names = ('run_natural_10k_unit1_attribution.py', 'apply_structure_source_plan.py',
             'run_natural_10k_attribution.py', 'run_natural_10k_successor.py',
             'run_last_ferry.py', 'serve_fresh_workflow.py')
    return {**implementation(), **{f'scripts/{n}': sha(ROOT / 'scripts' / n) for n in names}}


async def project(run, guards):
    """Capture actual runtime messages on a disposable clone, not raw builder guesses."""
    before = run.checkpoint()
    state = run.snapshot()
    current = state['structure_source_checks']['current']
    candidate = state['candidate']
    if (state['error'] or current is None or not current['reviewed'] or current['remaining_risk_ids']
            or candidate is None or candidate['dialogue_results'] or candidate['pending_review_ids']
            or run.generation_result() is not None):
        raise ValueError('SOURCE_REVIEWED_PRE_ATTRIBUTION_BOUNDARY_REQUIRED')
    requests = []

    class Capture:
        async def generate_json(self, **kwargs):
            if kwargs['stage'] != 'ATTRIBUTE_DIALOGUE' or kwargs['response_model'] is not RawDialogueSet:
                raise ValueError('ONLY_ATTRIBUTION_PROJECTION_ALLOWED')
            payload = json.loads(kwargs['messages'][1]['content'])
            if any(set(c) != {'character_id', 'canonical_name', 'aliases'} for c in payload['cast']):
                raise ValueError('UNREVIEWED_PROFILE_IN_REQUEST')
            item = {'scene_id': payload['scene']['scene_id'], 'messages': kwargs['messages'],
                    'prompt_version': kwargs['prompt_version']}
            requests.append({**item, 'fingerprint': fingerprint(item)})
            return RawDialogueSet(lines=[])

    clone = ChapterAnalysisSession.from_checkpoint(before)
    await clone.continue_current(Capture(), expected_fingerprint=clone.snapshot()['fingerprint'])
    spans = run._current_source()[0]
    projected = [s['id'] for r in requests for s in json.loads(r['messages'][1]['content'])['source_spans']]
    if (len(requests) != MAX_REQUESTS or projected != [s.id for s in spans]
            or run.checkpoint() != before or clone.snapshot()['error']):
        raise ValueError('ATTRIBUTION_PROJECTION_CHANGED')
    return {'checkpoint_sha256': fingerprint(before), 'source_sha256': state['source_sha256'],
        'project_id': state['project_id'], 'run_id': state['run_id'], 'accepted_units': len(state['receipts']),
        'story': candidate['structure_core']['structure'],
        'source_spans': [s.model_dump(mode='json') for s in spans],
        'requests': requests, 'guarded_sha256': guards, 'implementation': code_hashes()}


async def prepare():
    report = read(REPORT)
    evidence = report['saved_evidence']
    directory = ROOT / evidence['directory']
    plan = read(directory / 'plan.json')
    source_plan.verify_saved(ROOT / evidence['parent'], plan, directory)
    live = ROOT / 'data/real_acceptance/natural-10k-unit1-structure-live-20261130'
    guards = dict(read(live / 'plan.json')['preparation']['guarded_sha256'])
    guards.update({p.relative_to(ROOT).as_posix(): sha(p) for p in live.iterdir() if p.is_file()})
    parent = (ROOT / evidence['parent']).parent
    guards.update({p.relative_to(ROOT).as_posix(): sha(p) for p in parent.iterdir() if p.is_file()})
    guards.update({(directory / n).relative_to(ROOT).as_posix(): d for n, d in evidence['files_sha256'].items()})
    guards[REPORT.relative_to(ROOT).as_posix()] = sha(REPORT)
    ledger = live / 'budget.sqlite'
    config, rows = ledger_rows(ledger)
    if (sha(ledger) != LEDGER_HASH or config != (5829156, json.dumps(PRICING, sort_keys=True))
            or len(rows) != 1 or rows[0][4] != 1 or rows[0][2] != 31936
            or config[0] + sum(r[2] for r in rows) != CARRY):
        raise ValueError('LATEST_SETTLED_PARENT_LEDGER_REQUIRED')
    identity = plan['identity']
    run, revision = ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True).load(
        project_id=identity['project_id'], run_id=identity['run_id'], expected_source_sha256=identity['source_sha256'])
    if revision != 3 or fingerprint(run.checkpoint()) != CHECKPOINT or len(run.snapshot()['receipts']) != 1:
        raise ValueError('EXACT_SECOND_UNIT_BOUNDARY_REQUIRED')
    packet = await project(run, guards)
    expected = report['next_attribution_projection']
    if ([fingerprint({'messages': r['messages']}) for r in packet['requests']]
            != expected['request_messages_sha256']):
        raise ValueError('REVIEWED_REQUEST_PROJECTION_CHANGED')
    check_guards(guards)
    return run, packet


def validate_authority(value):
    fixed = {'version': 1, 'scope': 'NATURAL_10K_UNIT1_ATTRIBUTION_20261130', 'granted': True,
        'prepared_checkpoint_sha256': CHECKPOINT, 'parent_ledger_sha256': LEDGER_HASH,
        'carry_micro_cny': CARRY, 'max_new_requests': MAX_REQUESTS, 'additional_micro_cny_limit': LIMIT,
        'original_round_ceiling_micro_cny': ROUND_CEILING, 'cumulative_ceiling_micro_cny': TOTAL_CEILING,
        'stage': 'ATTRIBUTE_DIALOGUE', 'unit_index': 1, 'first_failure_stop': True,
        'acceptance_allowed': False, 'generation_allowed': False, 'publication_allowed': False}
    if (not isinstance(value, dict) or set(value) != set(fixed) | {'approval_text', 'pricing_checked'}
            or any(type(value[k]) is not type(v) or value[k] != v for k, v in fixed.items())
            or any(not isinstance(value[k], str) or not value[k].strip()
                   for k in ('approval_text', 'pricing_checked'))):
        raise ValueError('FIVE_REQUEST_AUTHORIZATION_REQUIRED')


def plan(packet, authority):
    validate_authority(authority)
    if packet['checkpoint_sha256'] != CHECKPOINT or len(packet['requests']) != MAX_REQUESTS:
        raise ValueError('PREPARED_BOUNDARY_CHANGED')
    amounts = [prior.envelope(prior.http_messages(r), {'type': 'json_object'})[1] for r in packet['requests']]
    if max(amounts) > LIMIT:
        raise ValueError('SINGLE_RESERVATION_EXCEEDS_LIMIT')
    return {'kind': 'NATURAL_10K_UNIT1_ATTRIBUTION', 'version': 1, 'preparation': packet,
        'authority': authority, 'pricing': PRICING, 'max_output_tokens': MAX_OUTPUT,
        'reservations_micro_cny': amounts, 'sdk_retries': 0, 'automatic_json_repair': False,
        'automatic_quote_repair': False, 'thinking': 'disabled', 'applied_to_session': False}


class Budget(SettledBudget):
    def __init__(self, path, frozen, index=None):
        validate_authority(frozen['authority'])
        self.frozen, self.index = frozen, index
        super().__init__(path, max_attempts=MAX_REQUESTS)

    def create(self, carry):
        if carry != CARRY:
            raise ValueError('WRONG_CARRY')
        super().create(carry)
        with self.connect() as db:
            db.execute('CREATE TABLE trial_plan (id INTEGER PRIMARY KEY CHECK(id=1), digest TEXT NOT NULL)')
            db.execute('INSERT INTO trial_plan VALUES(1,?)', (fingerprint(self.frozen),))

    def check(self, db):
        if (db.execute('SELECT carry,config FROM budget WHERE id=1').fetchone()
                != (CARRY, json.dumps(PRICING, sort_keys=True))
                or db.execute('SELECT digest FROM trial_plan WHERE id=1').fetchone() != (fingerprint(self.frozen),)):
            raise ValueError('BUDGET_BINDING_CHANGED')

    def require_calls(self, count):
        with self.connect() as db:
            self.check(db)
            rows = db.execute('SELECT settled FROM calls ORDER BY id').fetchall()
        if len(rows) != count or any(r[0] != 1 for r in rows):
            raise ValueError('REQUEST_COUNT_OR_SETTLEMENT_MISMATCH')

    def reserve(self, *, model, messages, response_format):
        require_index(self.index)
        if (model != PRICING['model'] or response_format != {'type': 'json_object'}
                or messages != prior.http_messages(self.frozen['preparation']['requests'][self.index - 1])):
            raise ValueError('ONLY_FROZEN_HTTP_REQUEST_ALLOWED')
        bound, amount = prior.envelope(messages, response_format)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            self.check(db)
            used, count, pending = db.execute('SELECT coalesce(sum(charged),0),count(*),'
                'coalesce(sum(CASE WHEN settled=0 THEN 1 ELSE 0 END),0) FROM calls').fetchone()
            if pending:
                raise ValueError('UNSETTLED_REQUEST_STOP')
            if count != self.index - 1 or count >= MAX_REQUESTS:
                raise ValueError('REQUEST_SEQUENCE_OR_LIMIT_CHANGED')
            if used + amount > LIMIT or CARRY + used + amount > min(ROUND_CEILING, TOTAL_CEILING):
                raise ValueError('CURRENCY_BUDGET_EXHAUSTED')
            return db.execute('INSERT INTO calls(reserved,charged,input_bound) VALUES(?,?,?)',
                              (amount, amount, bound)).lastrowid

    def settle(self, reservation, prompt_tokens, completion_tokens):
        if type(completion_tokens) is int and completion_tokens > MAX_OUTPUT:
            raise ValueError('USAGE_EXCEEDS_PROFILE')
        super().settle(reservation, prompt_tokens, completion_tokens)


def require_index(index):
    if type(index) is not int or not 1 <= index <= MAX_REQUESTS:
        raise ValueError('EXPLICIT_SOURCE_RANGE_1_TO_5_REQUIRED')


def verify_base(directory, packet):
    frozen = read(directory / 'plan.json')
    if frozen != plan(packet, frozen.get('authority')) or code_hashes() != packet['implementation']:
        raise ValueError('FROZEN_PLAN_OR_IMPLEMENTATION_CHANGED')
    check_guards(packet['guarded_sha256'])
    with Budget(directory / 'budget.sqlite', frozen).connect() as db:
        Budget(directory / 'budget.sqlite', frozen).check(db)
    return frozen


async def initialize(directory, run, packet, authority):
    frozen = plan(packet, authority)
    if packet != await project(run, packet['guarded_sha256']):
        raise ValueError('PREPARED_REQUEST_BINDING_CHANGED')
    check_guards(packet['guarded_sha256'])
    directory.mkdir(mode=0o700, exist_ok=False)
    write(directory / 'plan.json', frozen)
    Budget(directory / 'budget.sqlite', frozen).create(CARRY)
    verify_base(directory, packet)
    return {'status': 'INITIALIZED_NO_CALLS', 'max_requests': MAX_REQUESTS}


def verify_review(directory, packet, index):
    result = prior.verify_result(directory, packet, index)
    review = read(directory / f'review-scene-{index}.json')
    if (set(review) != {'status', 'reviewer', 'reason', 'result_sha256', 'request_fingerprint', 'human_signoff'}
            or review['status'] not in ('PASS', 'FAIL') or review['reviewer'] != 'AGENT'
            or review['human_signoff'] is not False or not isinstance(review['reason'], str)
            or len(review['reason'].strip()) < 16
            or review['result_sha256'] != sha(directory / f'result-scene-{index}.json')
            or review['request_fingerprint'] != packet['requests'][index - 1]['fingerprint']
            or (review['status'] == 'PASS' and result['normalized']['pending_review_ids'])
            or (review['status'] == 'FAIL' and not (directory / 'STOP.json').exists())):
        raise ValueError('CONTENT_REVIEW_BINDING_CHANGED')
    return review


def ensure_next(directory, packet, index):
    require_index(index)
    if (directory / 'STOP.json').exists():
        raise ValueError('TRIAL_STOPPED')
    if any((directory / f'{prefix}-scene-{index}.json').exists() for prefix in ('started', 'result', 'review')):
        raise ValueError('NO_REPEAT_OR_RETRY')
    for previous in range(1, index):
        if not (directory / f'review-scene-{previous}.json').is_file():
            raise ValueError('PREVIOUS_CONTENT_REVIEW_REQUIRED')
        if verify_review(directory, packet, previous)['status'] != 'PASS':
            raise ValueError('PREVIOUS_CONTENT_REVIEW_FAILED')


def review_scene(directory, packet, index, verdict, reason):
    require_index(index)
    verify_base(directory, packet)
    result = prior.verify_result(directory, packet, index)
    if verdict not in ('PASS', 'FAIL') or not isinstance(reason, str) or len(reason.strip()) < 16:
        raise ValueError('EXPLICIT_SOURCE_CONTENT_REVIEW_REQUIRED')
    if verdict == 'PASS' and ((directory / 'STOP.json').exists() or result['normalized']['pending_review_ids']):
        raise ValueError('CANNOT_APPROVE_STOPPED_RESULT')
    write(directory / f'review-scene-{index}.json', {'status': verdict, 'reviewer': 'AGENT', 'reason': reason,
        'result_sha256': sha(directory / f'result-scene-{index}.json'),
        'request_fingerprint': packet['requests'][index - 1]['fingerprint'], 'human_signoff': False})
    if verdict == 'FAIL':
        stop(directory, 'CONTENT_REVIEW_FAILED', f'scene-{index}')
    return {'status': verdict, 'source_range': index, 'new_model_calls': 0}


async def run_scene(directory, packet, index, *, factory=prior.real_factory):
    frozen = verify_base(directory, packet)
    ensure_next(directory, packet, index)
    budget = Budget(directory / 'budget.sqlite', frozen, index)
    budget.require_calls(index - 1)
    request = packet['requests'][index - 1]
    write(directory / f'started-scene-{index}.json', {'scene_id': request['scene_id'],
        'request_fingerprint': request['fingerprint'], 'plan_sha256': sha(directory / 'plan.json')})
    provider = None
    try:
        provider = factory(budget, directory, f'scene-{index}')
        raw = await provider.generate_json(stage='ATTRIBUTE_DIALOGUE', messages=request['messages'],
            response_model=RawDialogueSet, model_tier='fast', prompt_version=request['prompt_version'])
        normalized = prior.normalized_for(packet, index, raw)
        budget.require_calls(index)
        result = {'status': 'PENDING_REVIEW_STOP' if normalized['pending_review_ids'] else 'NORMALIZED_REQUIRES_CONTENT_REVIEW',
            'request_fingerprint': request['fingerprint'], 'normalized': normalized, 'traces': prior.call_traces(provider),
            'raw_sha256': sha(directory / f'structured-scene-{index}-001.json'), 'budget': budget.status(),
            'applied_to_session': False, 'published': False}
        write(directory / f'result-scene-{index}.json', result)
        prior.verify_result(directory, packet, index)
        verify_base(directory, packet)
        if normalized['pending_review_ids']:
            stop(directory, 'PENDING_REVIEW', f'scene-{index}')
        return {'status': result['status'], 'source_range': index,
                'lines': len(normalized['dialogue_lines']), 'budget': budget.status()}
    except BaseException as exc:
        stop(directory, type(exc).__name__, f'scene-{index}')
        if not (directory / f'result-scene-{index}.json').exists():
            write(directory / f'result-scene-{index}.json', {'status': 'FAILED_STOPPED',
                'error_type': type(exc).__name__, 'request_fingerprint': request['fingerprint'],
                'budget': budget.status(), 'traces': prior.call_traces(provider), 'applied_to_session': False, 'published': False})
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
    before = {p.name: sha(p) for p in directory.iterdir()}
    if directory.stat().st_mode & 0o777 != 0o700 or any(p.stat().st_mode & 0o777 != 0o600 for p in directory.iterdir()):
        raise ValueError('PRIVATE_PERMISSIONS_REQUIRED')
    budget = Budget(directory / 'budget.sqlite', frozen)
    with budget.connect() as db:
        rows = db.execute('SELECT reserved,charged,input_bound,settled FROM calls ORDER BY id').fetchall()
    results, started = [], []
    for index, request in enumerate(packet['requests'], start=1):
        marker, result_path = directory / f'started-scene-{index}.json', directory / f'result-scene-{index}.json'
        if not marker.exists():
            if result_path.exists() or (directory / f'review-scene-{index}.json').exists():
                raise ValueError('START_MARKER_REQUIRED')
            continue
        if read(marker) != {'scene_id': request['scene_id'], 'request_fingerprint': request['fingerprint'],
                            'plan_sha256': sha(directory / 'plan.json')}:
            raise ValueError('START_MARKER_CHANGED')
        started.append(index)
        for previous in range(1, index):
            if verify_review(directory, packet, previous)['status'] != 'PASS':
                raise ValueError('PREVIOUS_CONTENT_REVIEW_REQUIRED')
        if index <= len(rows):
            reserved, charged, bound, settled = rows[index - 1]
            expected_bound, expected_amount = prior.envelope(prior.http_messages(request), {'type': 'json_object'})
            if (bound != expected_bound or reserved != expected_amount or type(charged) is not int
                    or not 0 < charged <= reserved or settled not in (0, 1) or (not settled and charged != reserved)):
                raise ValueError('LEDGER_RESERVATION_CHANGED')
        if not result_path.exists():
            continue
        result = read(result_path)
        if result.get('status') == 'FAILED_STOPPED':
            if not (directory / 'STOP.json').exists() or result.get('applied_to_session') is not False or result.get('published') is not False:
                raise ValueError('FAILED_RESULT_REQUIRES_STOP')
        else:
            prior.verify_result(directory, packet, index)
            if result['normalized']['pending_review_ids'] and not (directory / 'STOP.json').exists():
                raise ValueError('PENDING_RESULT_REQUIRES_STOP')
            traces = result['traces']
            if index > len(rows) or rows[index - 1][3] != 1 or len(traces) != 1:
                raise ValueError('SETTLED_SINGLE_REQUEST_REQUIRED')
            trace = traces[0]
            if (trace['stage'] != 'ATTRIBUTE_DIALOGUE' or trace['prompt_version'] != request['prompt_version']
                    or not trace['ok'] or trace['repaired'] or trace['completion_tokens'] > MAX_OUTPUT
                    or trace['prompt_tokens'] * 2 + trace['completion_tokens'] * 8 != rows[index - 1][1]):
                raise ValueError('USAGE_TRACE_OR_SETTLEMENT_CHANGED')
        review = verify_review(directory, packet, index) if (directory / f'review-scene-{index}.json').exists() else None
        results.append({'source_range': index, 'status': result['status'], 'review': review['status'] if review else None})
    if (started != list(range(1, len(started) + 1)) or not len(started) - 1 <= len(rows) <= len(started)
            or len(rows) > MAX_REQUESTS or sum(r[1] for r in rows) > LIMIT
            or CARRY + sum(r[1] for r in rows) > min(ROUND_CEILING, TOTAL_CEILING)
            or {p.name: sha(p) for p in directory.iterdir()} != before):
        raise ValueError('SAVED_SEQUENCE_BUDGET_OR_FILES_CHANGED')
    return {'status': 'READBACK_VERIFIED_NO_CALLS', 'stopped': (directory / 'STOP.json').exists(),
        'source_ranges': results, 'budget': budget.status(), 'accepted_units': packet['accepted_units'],
        'applied_to_session': False, 'generated': False, 'published': False}


async def execute(args):
    run, packet = await prepare()
    if args.action == 'preflight':
        return {'status': 'PREFLIGHT_NO_CALLS', 'requests': len(packet['requests']), 'carry_micro_cny': CARRY,
            'reservations_micro_cny': [prior.envelope(prior.http_messages(r), {'type': 'json_object'})[1] for r in packet['requests']]}
    if args.action == 'init':
        if args.authorization is None:
            raise ValueError('EXPLICIT_AUTHORIZATION_REQUIRED')
        return await initialize(OUTPUT, run, packet, read(args.authorization))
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
    except Exception as exc:  # noqa: BLE001 -- Never expose provider bodies or credentials.
        print(json.dumps({'status': 'UNIT1_ATTRIBUTION_BLOCKED', 'error_type': type(exc).__name__}))
        raise SystemExit(2) from None
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()

"""One authorized structure request for unit one, from the accepted unit-zero parent."""
from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import asdict
from pathlib import Path

from packages.agent.chapter_analysis import fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.infra.llm import LLMCallRecord
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import prepare_natural_10k_second_unit as prep
from scripts.run_capacity_200k import PRICING, SettledBudget
from scripts.run_last_ferry import write
from scripts.run_natural_10k_structure_probe import StructureOnly
from scripts.run_natural_10k_successor import provider_for, stop

ROOT, sha, read, check_guards = prep.ROOT, prep.sha, prep.read, prep.check_guards
REPORT = 'notes/reviews/A_NATURAL_10K_SECOND_UNIT_PREPARATION_2026-11-30.json'
REPORT_SHA = '0f36fe56fd43657735e12e5cb38a2f8b06deabd5491a5f8cc2d44741ed9a856b'
CONTRACT = 'notes/contracts/natural_10k_second_unit_trial_v0.1.md'
OUTPUT = ROOT / 'data/real_acceptance/natural-10k-unit1-structure-live-20261130'
CARRY, LIMIT, ROUND_CEILING, TOTAL_CEILING = 5829156, 200000, 7348624, 10000000


def validate_authority(value, packet):
    summary = packet['summary']
    fixed = {'version': 1, 'scope': 'NATURAL_10K_UNIT1_STRUCTURE_20261130', 'granted': True,
        'parent_checkpoint_sha256': summary['parent_checkpoint_sha256'],
        'request_sha256': summary['request_sha256'],
        'parent_ledger_sha256': '17f0ab4f47e340eb9cb5ab5a2cee6572aea910010a82f6a1f795d26631390682',
        'carry_micro_cny': CARRY, 'max_new_requests': 1, 'additional_micro_cny_limit': LIMIT,
        'original_round_ceiling_micro_cny': ROUND_CEILING, 'cumulative_ceiling_micro_cny': TOTAL_CEILING,
        'stage': 'EXTRACT_STRUCTURE', 'unit_index': 1, 'first_failure_stop': True}
    if (not isinstance(value, dict) or set(value) != set(fixed) | {'approval_text', 'pricing_checked'}
            or any(type(value[k]) is not type(v) or value[k] != v for k, v in fixed.items())
            or any(not isinstance(value[k], str) or not value[k].strip()
                   for k in ('approval_text', 'pricing_checked'))):
        raise ValueError('SECOND_UNIT_ONE_CALL_AUTHORIZATION_REQUIRED')


def prepare():
    check_guards({REPORT: REPORT_SHA})
    report = read(ROOT / REPORT)
    prep.verify_saved(prep.OUTPUT)
    packet = read(prep.OUTPUT / 'preparation.json')
    evidence = report['real_evidence']
    packet['guarded_sha256'].update({REPORT: REPORT_SHA, **{
        f'{evidence["directory"]}/{name}': digest for name, digest in evidence['files_sha256'].items()}})
    run, _, _ = prep.load_parent()
    packet['identity'] = {key: run.snapshot()[key] for key in ('project_id', 'run_id', 'source_sha256')}
    packet['accepted_structure_sha256'] = fingerprint(run.snapshot()['accepted_structure'])
    check_guards(packet['guarded_sha256'])
    check_guards(packet['implementation_sha256'])
    return run, packet


def reservation(transport):
    payload = json.dumps(transport, ensure_ascii=False)
    if len(payload) > 40000:
        raise ValueError('SECOND_UNIT_INPUT_ENVELOPE_EXCEEDED')
    bound = 2 * len(payload.encode('utf-8')) + 4096
    amount = bound * 2 + 8192 * 8
    if amount > LIMIT or CARRY + amount > min(ROUND_CEILING, TOTAL_CEILING):
        raise ValueError('SECOND_UNIT_CURRENCY_BUDGET_EXHAUSTED')
    return bound, amount


class UnitBudget(SettledBudget):
    def __init__(self, path, authority, packet):
        validate_authority(authority, packet)
        super().__init__(path, max_attempts=1)
        self.binding = fingerprint({'authority': authority,
                                    'transport': packet['summary']['transport_preview_sha256']})
        self.transport_sha256 = packet['summary']['transport_preview_sha256']

    def create(self, carry_micro_cny):
        if carry_micro_cny != CARRY:
            raise ValueError('SECOND_UNIT_WRONG_CARRY')
        super().create(carry_micro_cny)
        with self.connect() as db:
            db.execute('CREATE TABLE unit_binding (id INTEGER PRIMARY KEY CHECK(id=1), digest TEXT NOT NULL)')
            db.execute('INSERT INTO unit_binding VALUES(1,?)', (self.binding,))

    def check_binding(self, db):
        if (db.execute('SELECT carry,config FROM budget WHERE id=1').fetchone()
                != (CARRY, json.dumps(PRICING, sort_keys=True))
                or db.execute('SELECT digest FROM unit_binding WHERE id=1').fetchone() != (self.binding,)):
            raise ValueError('SECOND_UNIT_BUDGET_BINDING_CHANGED')

    def reserve(self, *, model, messages, response_format):
        transport = {'messages': messages, 'response_format': response_format}
        if model != 'deepseek-flash' or fingerprint(transport) != self.transport_sha256:
            raise ValueError('ONLY_FROZEN_SECOND_UNIT_TRANSPORT_ALLOWED')
        bound, amount = reservation(transport)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            self.check_binding(db)
            if db.execute('SELECT count(*) FROM calls').fetchone()[0]:
                raise ValueError('SECOND_UNIT_REQUEST_ALREADY_RESERVED')
            return db.execute('INSERT INTO calls(reserved,charged,input_bound) VALUES(?,?,?)',
                              (amount, amount, bound)).lastrowid

    def require_calls(self, count):
        with self.connect() as db:
            self.check_binding(db)
            rows = db.execute('SELECT settled FROM calls').fetchall()
            if len(rows) != count or any(row[0] != 1 for row in rows):
                raise ValueError('SECOND_UNIT_CALL_COUNT_OR_SETTLEMENT_MISMATCH')


class TracedStructureOnly(StructureOnly):
    async def generate_json(self, **kwargs):
        records = getattr(self.logger, 'records', [])
        cursor = len(records)
        response = await super().generate_json(**kwargs)
        trace = kwargs.get('trace')
        if isinstance(trace, list):
            trace.extend(record for record in records[cursor:]
                         if isinstance(record, LLMCallRecord) and record not in trace)
        return response


def plan(packet, authority):
    validate_authority(authority, packet)
    if (fingerprint(packet['request']) != packet['summary']['request_sha256']
            or fingerprint(packet['transport_preview']) != packet['summary']['transport_preview_sha256']):
        raise ValueError('SECOND_UNIT_REQUEST_DIGEST_CHANGED')
    return {'kind': 'SECOND_UNIT_ONE_STRUCTURE_TRIAL', 'version': 1, 'preparation': packet,
        'authority': authority, 'pricing': PRICING, 'sdk_retries': 0, 'automatic_json_repair': False,
        'automatic_quote_repair': False, 'publication_allowed': False,
        'runner_sha256': sha(Path(__file__)), 'contract_sha256': sha(ROOT / CONTRACT)}


def initialize(directory, run, packet, authority):
    frozen = plan(packet, authority)
    prep.require_ready(run)
    if (fingerprint(run.checkpoint()) != packet['summary']['parent_checkpoint_sha256']
            or any(run.snapshot()[key] != value for key, value in packet['identity'].items())):
        raise ValueError('SECOND_UNIT_IMPORT_CHANGED')
    check_guards(packet['guarded_sha256'])
    check_guards(packet['implementation_sha256'])
    _, reserve = reservation(packet['transport_preview'])
    directory.mkdir(mode=0o700, exist_ok=False)
    write(directory / 'plan.json', frozen)
    UnitBudget(directory / 'budget.sqlite', authority, packet).create(CARRY)
    store = ChapterCheckpointStore(directory / 'chapters.sqlite')
    store.save(run, expected_revision=0, request_id='import-accepted-unit-zero')
    store.path.chmod(0o600)
    restored, revision = load_store(store, packet)
    if revision != 1 or restored.checkpoint() != run.checkpoint():
        raise ValueError('SECOND_UNIT_IMPORT_READBACK_CHANGED')
    write(directory / 'import.json', {'revision': 1, 'snapshot': run.snapshot(), 'model_calls': 0})
    return {'status': 'INITIALIZED_NO_CALLS', 'revision': 1, 'reservation_micro_cny': reserve}


def load_store(store, packet):
    identity = packet['identity']
    return store.load(project_id=identity['project_id'], run_id=identity['run_id'],
                      expected_source_sha256=identity['source_sha256'])


async def analyze(directory, packet, *, factory=provider_for):
    frozen = read(directory / 'plan.json')
    if frozen != plan(packet, frozen.get('authority')):
        raise ValueError('SECOND_UNIT_FROZEN_PLAN_CHANGED')
    if any((directory / name).exists() for name in ('STOP.json', 'started.json', 'FINISHED.json')):
        raise ValueError('SECOND_UNIT_SINGLE_USE')
    check_guards(packet['guarded_sha256'])
    check_guards(packet['implementation_sha256'])
    budget = UnitBudget(directory / 'budget.sqlite', frozen['authority'], packet)
    budget.require_calls(0)
    store = ChapterCheckpointStore(directory / 'chapters.sqlite')
    run, revision = load_store(store, packet)
    if revision != 1 or fingerprint(run.checkpoint()) != packet['summary']['parent_checkpoint_sha256']:
        raise ValueError('SECOND_UNIT_IMPORT_CHANGED')
    before = run.snapshot()['accepted_structure']
    request = {key: value for key, value in packet['request'].items() if key != 'response_schema'}
    write(directory / 'started.json', {'action': 'analyze', 'revision': 1, 'only_unit_index': 1})
    provider = None
    try:
        provider = TracedStructureOnly(factory(budget, directory, 'unit-one-structure'), request)
        result = await ChapterRuntime(store).execute(**packet['identity'], expected_revision=1,
            request_id='one-second-unit-structure', action='analyze', provider=provider)
        write(directory / 'result.json', result)
        records = getattr(provider.logger, 'records', [])
        write(directory / 'telemetry.json', [asdict(r) for r in records if isinstance(r, LLMCallRecord)])
        if result['status'] != 'SUCCEEDED':
            stop(directory, 'SECOND_UNIT_STRUCTURE_FAILED')
        budget.require_calls(1)
        restored, revision = load_store(store, packet)
        snapshot = restored.snapshot()
        candidate = snapshot['candidate']
        if (revision != result['revision'] or snapshot != result['snapshot']
                or snapshot['analysis_units']['accepted_units'] != 1
                or snapshot['accepted_structure'] != before or restored.generation_result() is not None
                or (candidate is not None and (not candidate['structure_review_snapshot']
                                               or candidate['dialogue_results']))):
            raise ValueError('SECOND_UNIT_STRUCTURE_SCOPE_OR_READBACK_CHANGED')
        check_guards(packet['guarded_sha256'])
        receipt = {'status': 'STRUCTURE_ONLY_REQUIRES_CONTENT_REVIEW' if result['status'] == 'SUCCEEDED'
                   else 'FAILED_STOPPED', 'revision': revision, 'budget': budget.status(),
                   'checkpoint_sha256': fingerprint(restored.checkpoint()), 'accepted_units': 1,
                   'candidate_accepted': False, 'generation_performed': False, 'publication_allowed': False}
        write(directory / 'FINISHED.json', receipt)
        return receipt
    except BaseException as exc:
        stop(directory, type(exc).__name__)
        raise
    finally:
        if provider is not None:
            await provider.close()


def inspect_saved(directory, packet):
    frozen = read(directory / 'plan.json')
    if frozen != plan(packet, frozen.get('authority')):
        raise ValueError('SECOND_UNIT_FROZEN_PLAN_CHANGED')
    check_guards(packet['guarded_sha256'])
    check_guards(packet['implementation_sha256'])
    before = {p.name: sha(p) for p in directory.iterdir() if p.is_file()}
    receipt, result = read(directory / 'FINISHED.json'), read(directory / 'result.json')
    budget = UnitBudget(directory / 'budget.sqlite', frozen['authority'], packet)
    budget.require_calls(1)
    restored, revision = load_store(ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True), packet)
    snapshot = restored.snapshot()
    expected = {'status': 'STRUCTURE_ONLY_REQUIRES_CONTENT_REVIEW' if result['status'] == 'SUCCEEDED'
                else 'FAILED_STOPPED', 'revision': revision, 'budget': budget.status(),
                'checkpoint_sha256': fingerprint(restored.checkpoint()), 'accepted_units': 1,
                'candidate_accepted': False, 'generation_performed': False, 'publication_allowed': False}
    candidate = snapshot['candidate']
    raw = read(directory / 'structured-unit-one-structure-001.json')
    if (revision != 2 or receipt != expected or result['snapshot'] != snapshot
            or snapshot['analysis_units']['accepted_units'] != 1
            or fingerprint(snapshot['accepted_structure']) != packet['accepted_structure_sha256']
            or restored.generation_result() is not None
            or (result['status'] == 'SUCCEEDED' and (candidate is None or candidate['dialogue_results']
                or raw.get('response') != candidate['structure_review_snapshot']['raw']
                or raw.get('prompt_version') != packet['request']['prompt_version']
                or raw.get('stage') != 'EXTRACT_STRUCTURE'))
            or before != {p.name: sha(p) for p in directory.iterdir() if p.is_file()}):
        raise ValueError('SECOND_UNIT_SAVED_RESULT_CHANGED')
    return {**receipt, 'readback': 'PASS_NO_CALLS_NO_MUTATION'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', default='preflight', choices=['preflight', 'init', 'analyze', 'inspect'])
    parser.add_argument('--authorization', type=Path)
    args = parser.parse_args(argv)
    run, packet = prepare()
    if args.action == 'init':
        if args.authorization is None:
            raise ValueError('SECOND_UNIT_ONE_CALL_AUTHORIZATION_REQUIRED')
        result = initialize(OUTPUT, run, packet, read(args.authorization))
    elif args.authorization is not None:
        raise ValueError('SECOND_UNIT_AUTHORITY_INIT_ONLY')
    elif args.action == 'analyze':
        result = asyncio.run(analyze(OUTPUT, packet))
    elif args.action == 'inspect':
        result = inspect_saved(OUTPUT, packet)
    else:
        bound, amount = reservation(packet['transport_preview'])
        result = {'status': 'PREFLIGHT_NO_CALLS', 'carry_micro_cny': CARRY,
                  'input_token_bound': bound, 'reservation_micro_cny': amount,
                  'only_unit_index': 1, 'accepted_units': 1}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

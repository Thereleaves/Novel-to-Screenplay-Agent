"""One independently authorized structure request; never attribution/generation.

Preflight is free. init records a fresh source checkpoint and a one-call budget;
analyze is single-use even if interrupted. Old trials and STOPs stay immutable.
Valid JSON/coverage is not content approval and does not accept an analysis unit.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from pathlib import Path

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.state import AgentState
from packages.agent.structure_normalization import RawStoryStructure
from packages.prompts import structure_extract_v0_1 as prompt
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import prepare_natural_10k_successor as source_prep
from scripts.run_capacity_200k import PRICING, SettledBudget, implementation
from scripts.run_last_ferry import write
from scripts.run_natural_10k_successor import provider_for, stop
from scripts.serve_fresh_workflow import ledger_rows

ROOT = source_prep.ROOT
SOURCE_HASH = source_prep.SOURCE_HASH
PARENT = ROOT / 'data/real_acceptance/natural-10k-successor-live-20261129'
PARENT_LEDGER_HASH = '706ed333f8cf5e80f66ac8d3ba7bf14c01699a0d55c6fae64aa4597540197f15'
REPORT = ROOT / 'notes/reviews/A_NATURAL_10K_SUCCESSOR_STOP_2026-11-29.json'
OUTPUT = ROOT / 'data/real_acceptance/natural-10k-structure-probe-20261129'
PROJECT, RUN = 'natural-guduzhe-structure-probe', 'run:natural-guduzhe-structure-probe:20261129'
CARRY, ADDITIONAL_LIMIT, ROUND_CEILING, TOTAL_CEILING = 5768870, 200000, 7348624, 10000000
PROMPT_VERSION = 'structure_extract@v0.1.8'
sha, read = source_prep.sha, source_prep.read


def validate_authority(value):
    fixed = {'version': 1, 'scope': 'NATURAL_10K_STRUCTURE_PROBE_20261129', 'granted': True,
        'source_file_sha256': SOURCE_HASH, 'parent_ledger_sha256': PARENT_LEDGER_HASH,
        'carry_micro_cny': CARRY, 'max_new_requests': 1, 'additional_micro_cny_limit': ADDITIONAL_LIMIT,
        'original_round_ceiling_micro_cny': ROUND_CEILING, 'cumulative_ceiling_micro_cny': TOTAL_CEILING,
        'stage': 'EXTRACT_STRUCTURE', 'unit_index': 0, 'first_failure_stop': True}
    if (not isinstance(value, dict) or set(value) != set(fixed) | {'approval_text', 'pricing_checked'}
            or any(type(value[k]) is not type(v) or value[k] != v for k, v in fixed.items())
            or any(not isinstance(value[k], str) or not value[k].strip()
                   for k in ('approval_text', 'pricing_checked'))):
        raise ValueError('ONE_STRUCTURE_CALL_AUTHORIZATION_REQUIRED')


def check_guards(guarded):
    if any(sha(ROOT / name) != digest for name, digest in guarded.items()):
        raise ValueError('PROBE_PARENT_EVIDENCE_CHANGED')


def preparation(text, guarded):
    original = source_prep.fresh(text)
    run = ChapterAnalysisSession(original._spans, state=AgentState(project_id=PROJECT, run_id=RUN,
        source_artifact_id=original._state.source_artifact_id), max_chapter_chars=2000,
        split_long_chapters=True, require_structure_review=True)
    spans, _ = run._current_source()
    snapshot = run.snapshot()
    hashes = implementation()
    for name in ('run_natural_10k_structure_probe.py', 'run_natural_10k_successor.py',
                 'prepare_natural_10k_successor.py', 'run_last_ferry.py', 'serve_fresh_workflow.py'):
        hashes[f'scripts/{name}'] = sha(ROOT / 'scripts' / name)
    packet = {'kind': 'ONE_STRUCTURE_REQUEST_PREPARATION', 'source_file_sha256':
        hashlib.sha256(text.encode('utf-8')).hexdigest(),
        'source_sha256': snapshot['source_sha256'], 'snapshot_fingerprint': snapshot['fingerprint'],
        'require_structure_review': True, 'analysis_units': snapshot['analysis_units']['units'],
        'request': {'stage': 'EXTRACT_STRUCTURE', 'prompt_version': PROMPT_VERSION,
                    'messages': prompt.build_messages(spans), 'model_tier': 'fast'},
        'implementation': hashes, 'guarded_sha256': guarded, 'accepted_units': 0,
        'publication_allowed': False, 'attribution_allowed': False, 'generation_allowed': False}
    if f'{prompt.PROMPT_ID}@{prompt.PROMPT_VERSION}' != PROMPT_VERSION:
        raise ValueError('PROBE_PROMPT_VERSION_CHANGED')
    return run, packet


def prepare():
    text, inherited = source_prep.evidence()
    report = read(REPORT)
    guarded = {path.relative_to(ROOT).as_posix(): digest for path, digest in inherited.items()}
    guarded.update({(PARENT / name).relative_to(ROOT).as_posix(): digest
                    for name, digest in report['evidence_sha256'].items()})
    guarded[REPORT.relative_to(ROOT).as_posix()] = sha(REPORT)
    if (sha(PARENT / 'budget.sqlite') != PARENT_LEDGER_HASH
            or read(PARENT / 'STOP.json')['retry_allowed'] is not False):
        raise ValueError('PROBE_LATEST_PARENT_REQUIRED')
    config, rows = ledger_rows(PARENT / 'budget.sqlite')
    if (config != (5744232, json.dumps(PRICING, sort_keys=True)) or len(rows) != 1
            or rows[0][4] != 1 or rows[0][2] != 24638 or config[0] + rows[0][2] != CARRY):
        raise ValueError('PROBE_LATEST_SETTLED_LEDGER_REQUIRED')
    check_guards(guarded)
    return preparation(text, guarded)


class ProbeBudget(SettledBudget):
    def __init__(self, path, authority):
        validate_authority(authority)
        self.authority_digest = fingerprint(authority)
        super().__init__(path, max_attempts=1)

    def create(self, carry_micro_cny):
        if carry_micro_cny != CARRY:
            raise ValueError('PROBE_WRONG_CARRY')
        super().create(carry_micro_cny)
        with self.connect() as db:
            db.execute('CREATE TABLE probe_authority (id INTEGER PRIMARY KEY CHECK(id=1), digest TEXT NOT NULL)')
            db.execute('INSERT INTO probe_authority VALUES(1,?)', (self.authority_digest,))

    def check_binding(self, db):
        if (db.execute('SELECT carry,config FROM budget WHERE id=1').fetchone()
                != (CARRY, json.dumps(PRICING, sort_keys=True))
                or db.execute('SELECT digest FROM probe_authority WHERE id=1').fetchone()
                != (self.authority_digest,)):
            raise ValueError('PROBE_BUDGET_BINDING_CHANGED')

    def reserve(self, *, model, messages, response_format):
        if model != PRICING['model']:
            raise ValueError('UNPRICED_MODEL')
        payload = json.dumps({'messages': messages, 'response_format': response_format}, ensure_ascii=False)
        if len(payload) > 40000:
            raise ValueError('INPUT_ENVELOPE_EXCEEDED')
        bound = 2 * len(payload.encode()) + 4096
        amount = bound * 2 + PRICING['max_output_tokens'] * 8
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            self.check_binding(db)
            if db.execute('SELECT count(*) FROM calls').fetchone()[0]:
                raise ValueError('ONE_REQUEST_ALREADY_RESERVED')
            if amount > ADDITIONAL_LIMIT or CARRY + amount > min(ROUND_CEILING, TOTAL_CEILING):
                raise ValueError('PROBE_CURRENCY_BUDGET_EXHAUSTED')
            return db.execute('INSERT INTO calls(reserved,charged,input_bound) VALUES(?,?,?)',
                              (amount, amount, bound)).lastrowid

    def require_calls(self, count):
        with self.connect() as db:
            self.check_binding(db)
            rows = db.execute('SELECT settled FROM calls').fetchall()
            if len(rows) != count or any(r[0] != 1 for r in rows):
                raise ValueError('PROBE_REQUEST_COUNT_OR_SETTLEMENT_MISMATCH')


class StructureOnly:
    def __init__(self, delegate, request):
        self.delegate, self.request, self.called = delegate, request, False

    @property
    def logger(self):
        # The provider currently logs to .logger rather than the supplied trace
        # buffer. Expose only diagnostics; do not forward extra callable stages.
        return getattr(self.delegate, 'logger', None)

    async def generate_json(self, **kwargs):
        if (self.called or any(kwargs.get(k) != v for k, v in self.request.items())
                or kwargs.get('response_model') is not RawStoryStructure):
            raise ValueError('ONLY_FROZEN_STRUCTURE_REQUEST_ALLOWED')
        self.called = True
        return await self.delegate.generate_json(**kwargs)

    async def close(self):
        await self.delegate.close()


def plan(packet, authority):
    validate_authority(authority)
    return {'kind': 'ONE_STRUCTURE_REQUEST_TRIAL', 'version': 1, 'preparation': packet,
            'authority': authority, 'pricing': PRICING, 'publication_allowed': False,
            'sdk_retries': 0, 'automatic_json_repair': False, 'automatic_quote_repair': False}


def initialize(directory, run, packet, authority):
    frozen = plan(packet, authority)
    snapshot = run.snapshot()
    if (packet['source_file_sha256'] != SOURCE_HASH or snapshot['fingerprint'] != packet['snapshot_fingerprint']
            or snapshot['source_sha256'] != packet['source_sha256']
            or snapshot.get('require_structure_review') is not True or snapshot['candidate'] is not None
            or snapshot['analysis_units']['accepted_units'] != 0 or run.generation_result() is not None):
        raise ValueError('FRESH_STRUCTURE_FIRST_SOURCE_REQUIRED')
    check_guards(packet['guarded_sha256'])
    directory.mkdir(mode=0o700, exist_ok=False)
    write(directory / 'plan.json', frozen)
    ProbeBudget(directory / 'budget.sqlite', authority).create(CARRY)
    store = ChapterCheckpointStore(directory / 'chapters.sqlite')
    revision = store.save(run, expected_revision=0, request_id='structure-probe-import')
    saved, current = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=packet['source_sha256'])
    if current != revision or saved.snapshot() != snapshot:
        raise ValueError('PROBE_IMPORT_READBACK_MISMATCH')
    write(directory / 'import.json', {'revision': revision, 'snapshot': snapshot, 'model_calls': 0})
    return {'status': 'INITIALIZED_NO_CALLS', 'revision': revision, 'publication_allowed': False}


async def analyze(directory, packet, *, factory=provider_for):
    frozen = read(directory / 'plan.json')
    if frozen != plan(packet, frozen.get('authority')):
        raise ValueError('FROZEN_STRUCTURE_PROBE_CHANGED')
    if any((directory / name).exists() for name in ('STOP.json', 'started.json', 'FINISHED.json')):
        raise ValueError('STRUCTURE_PROBE_SINGLE_USE')
    check_guards(packet['guarded_sha256'])
    budget = ProbeBudget(directory / 'budget.sqlite', frozen['authority'])
    budget.require_calls(0)
    store = ChapterCheckpointStore(directory / 'chapters.sqlite')
    run, revision = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=packet['source_sha256'])
    if revision != 1 or run.snapshot()['fingerprint'] != packet['snapshot_fingerprint']:
        raise ValueError('PROBE_IMPORT_CHANGED')
    write(directory / 'started.json', {'action': 'analyze', 'revision': 1, 'only_unit_index': 0})
    provider = None
    try:
        provider = StructureOnly(factory(budget, directory, 'structure-probe'), packet['request'])
        result = await ChapterRuntime(store).execute(project_id=PROJECT, run_id=RUN,
            source_sha256=packet['source_sha256'], expected_revision=1,
            request_id='one-structure-only', action='analyze', provider=provider)
        write(directory / 'result.json', result)
        if result['status'] != 'SUCCEEDED':
            stop(directory, 'STRUCTURE_PROBE_FAILED')
        budget.require_calls(1)
        restored, current = store.load(project_id=PROJECT, run_id=RUN,
                                       expected_source_sha256=packet['source_sha256'])
        snapshot = result['snapshot']
        if current != result['revision'] or restored.snapshot() != snapshot:
            raise ValueError('PROBE_RESULT_READBACK_MISMATCH')
        candidate = snapshot['candidate']
        if (snapshot['analysis_units']['accepted_units'] != 0 or restored.generation_result() is not None
                or (candidate is not None and (not candidate['structure_review_snapshot']
                                               or candidate['dialogue_results']))):
            raise ValueError('STRUCTURE_PROBE_SCOPE_VIOLATION')
        check_guards(packet['guarded_sha256'])
        receipt = {'status': 'STRUCTURE_ONLY_REQUIRES_CONTENT_REVIEW' if result['status'] == 'SUCCEEDED'
                   else 'FAILED_STOPPED', 'revision': current, 'budget': budget.status(),
                   'candidate_accepted': False, 'generation_performed': False, 'publication_allowed': False}
        write(directory / 'FINISHED.json', receipt)
        return receipt
    except BaseException as exc:
        stop(directory, type(exc).__name__)
        raise
    finally:
        if provider:
            await provider.close()


async def execute(args):
    run, packet = prepare()
    if args.action == 'preflight':
        return {'status': 'PREFLIGHT_NO_CALLS', 'source_sha256': packet['source_sha256'],
                'latest_carry_micro_cny': CARRY, 'only_unit_index': 0,
                'require_structure_review': True, 'paid_execution_authorized': False}
    if args.action == 'init':
        if args.authorization is None:
            raise ValueError('ONE_STRUCTURE_CALL_AUTHORIZATION_REQUIRED')
        return initialize(OUTPUT, run, packet, read(args.authorization))
    if args.authorization is not None:
        raise ValueError('CANNOT_REPLACE_FROZEN_AUTHORITY')
    return await analyze(OUTPUT, packet)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', default='preflight', choices=['preflight', 'init', 'analyze'])
    parser.add_argument('--authorization', type=Path)
    print(json.dumps(asyncio.run(execute(parser.parse_args(argv))), ensure_ascii=False))


if __name__ == '__main__':
    main()

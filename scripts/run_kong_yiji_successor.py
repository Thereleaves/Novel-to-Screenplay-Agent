"""Authorized successor: aggregate 0.5 CNY / 15 requests including predecessor; fail-stop."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.state import AgentState
from packages.infra.parsing import parse_text
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.run_capacity_200k import (
    PRICING,
    CapacityProvider,
    RecordedProvider,
    SettledBudget,
    implementation,
)
from scripts.run_last_ferry import write
from scripts.serve_fresh_workflow import ledger_rows

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data/real_acceptance/kong-yiji-full-preflight-20261129/source.txt'
PARENT = ROOT / 'data/real_acceptance/kong-yiji-full-live-20261129/budget.sqlite'
OUTPUT = ROOT / 'data/real_acceptance/kong-yiji-full-successor-20261129'
PROJECT, RUN = 'full-kong-yiji', 'run:full-kong-yiji:20261129'
CARRY = 5463020


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TrialBudget(SettledBudget):
    def __init__(self, path):
        super().__init__(path, max_attempts=14)

    def reserve(self, *, model, messages, response_format):
        if model != 'deepseek-flash':
            raise ValueError('UNPRICED_MODEL')
        payload = json.dumps({'messages': messages, 'response_format': response_format}, ensure_ascii=False)
        if len(payload) > 40000:
            raise ValueError('INPUT_ENVELOPE_EXCEEDED')
        bound = 2 * len(payload.encode()) + 4096
        amount = bound * 2 + 8192 * 8
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            carry, config = db.execute('SELECT carry,config FROM budget WHERE id=1').fetchone()
            if carry != CARRY or config != json.dumps(PRICING, sort_keys=True):
                raise ValueError('CURRENCY_LEDGER_CHANGED')
            used, count, pending = db.execute(
                'SELECT coalesce(sum(charged),0),count(*),sum(CASE WHEN settled=0 THEN 1 ELSE 0 END) FROM calls').fetchone()
            if pending:
                raise ValueError('UNSETTLED_REQUEST_STOP')
            if count >= 14:
                raise ValueError('REQUEST_LIMIT_REACHED')
            if used + amount > 472456 or carry + used + amount > min(7348624, 10000000):
                raise ValueError('CURRENCY_BUDGET_EXHAUSTED')
            return db.execute('INSERT INTO calls(reserved,charged,input_bound) VALUES(?,?,?)',
                              (amount, amount, bound)).lastrowid


class TrialProvider(CapacityProvider):
    async def _generate_text(self, **kwargs):
        if kwargs.get('repaired'):
            raise ValueError('AUTOMATIC_REPAIR_NOT_AUTHORIZED')
        return await super()._generate_text(**kwargs)


def fresh():
    doc = parse_text(SOURCE.read_text('utf-8'), filename='chapter-experiment.txt')
    return ChapterAnalysisSession(doc.spans, state=AgentState(project_id=PROJECT, run_id=RUN,
        source_artifact_id=f'experimental-source:{doc.source_hash}'), max_chapter_chars=6000,
        split_long_chapters=True)


def plan():
    if sha(PARENT.parent / 'chapters.sqlite') != '007f6604433aedcf819bd245589a9f82e839d37527b80f88abb797625b88ccc9':
        raise ValueError('PARENT_CHECKPOINT_CHANGED')
    if sha(SOURCE) != '6efbfd5e1b9f4ef78193f914d7fd8e06354d2a6de1d6cb06e46a4604ab875cbb':
        raise ValueError('SOURCE_CHANGED')
    if sha(PARENT) != '40480cf016b5433061c73f05f3402071bb6c3e9ea41defccb84e15974f5cb5c0':
        raise ValueError('PARENT_LEDGER_CHANGED')
    config, rows = ledger_rows(PARENT)
    if config[0] + sum(r[2] for r in rows) != CARRY or len(rows) != 1 or any(r[4] != 1 for r in rows):
        raise ValueError('PARENT_BALANCE_CHANGED')
    hashes = implementation()
    for p in [Path(__file__), ROOT / 'scripts/run_last_ferry.py', ROOT / 'scripts/serve_fresh_workflow.py',
              ROOT / 'scripts/check_kong_yiji_partition.py']:
        hashes[p.relative_to(ROOT).as_posix()] = sha(p)
    return {'version': 1, 'implementation': hashes, 'source_file_sha256': sha(SOURCE),
            'source_sha256': fresh().snapshot()['source_sha256'], 'parent_ledger_sha256': sha(PARENT),
            'carry_micro_cny': CARRY, 'additional_micro_cny_limit': 472456, 'original_round_ceiling_micro_cny': 7348624,
            'cumulative_micro_cny_limit': 10000000, 'max_new_requests': 14,
            'authorization': 'User authorized successor aggregate <=0.5 CNY / 15 requests; prior 1 request / 0.027544 CNY; original round <=2 CNY; cumulative <=10 CNY on 2026-11-29',
            'pricing_checked': '2026-11-29', 'pricing_source': PRICING['source'],
            'pricing': PRICING, 'sdk_retries': 0, 'automatic_json_repair': False,
            'publication_allowed': False, 'stop': 'First failed command or unsettled request; no retries'}


async def execute(args):
    frozen = plan()
    if args.action == 'preflight':
        print(json.dumps({'status': 'PREFLIGHT_NO_CALLS', 'limits': {k: frozen[k] for k in (
            'carry_micro_cny', 'additional_micro_cny_limit', 'cumulative_micro_cny_limit', 'max_new_requests')},
            'analysis_units': len(fresh().snapshot()['analysis_units']['units'])}))
        return
    if args.action == 'init':
        OUTPUT.mkdir(mode=0o700, exist_ok=False)
        write(OUTPUT / 'plan.json', frozen)
        TrialBudget(OUTPUT / 'budget.sqlite').create(CARRY)
        from scripts.check_kong_yiji_partition import proposal
        session, prior_revision = ChapterCheckpointStore(PARENT.parent / 'chapters.sqlite', read_only=True).load(
            project_id=PROJECT, run_id=RUN, expected_source_sha256=frozen['source_sha256'])
        if prior_revision != 2:
            raise ValueError('PARENT_REVISION_CHANGED')
        review = session._candidate.structure_review_snapshot
        decision = proposal(review).model_dump(mode='json')
        span = review.source_spans[9]
        decision['character_confirmations'] = [{'character_id': 'char:full-kong-yiji:0007',
            'citations': [{'span_id': span.id, 'quote': span.normalized_text}],
            'reason': '确认原文命名的被提及人物，不确认其在酒店现场'}]
        session.review_scene_partition(expected_fingerprint=session.snapshot()['fingerprint'], decision=decision)
        revision = ChapterCheckpointStore(OUTPUT / 'chapters.sqlite').save(
            session, expected_revision=0, request_id='import')
        write(OUTPUT / 'import.json', {'revision': revision, 'snapshot': session.snapshot()})
        print(json.dumps({'status': 'INITIALIZED_NO_CALLS', 'revision': revision}))
        return
    if json.loads((OUTPUT / 'plan.json').read_text()) != frozen:
        raise ValueError('FROZEN_TRIAL_CHANGED')
    if (OUTPUT / 'STOP.json').exists():
        raise ValueError('TRIAL_STOPPED')
    for path in OUTPUT.glob('started-*.json'):
        if not (OUTPUT / path.name.replace('started-', 'result-', 1)).exists():
            raise ValueError('INCOMPLETE_COMMAND_STOP')
    if args.revision is None:
        raise ValueError('EXPLICIT_REVISION_REQUIRED')
    arguments = json.loads(args.arguments)
    if arguments.get('retry'):
        raise ValueError('RETRY_NOT_AUTHORIZED')
    budget = TrialBudget(OUTPUT / 'budget.sqlite')
    request = f'step-{args.revision}-{args.action.replace("_", "-")}'
    provider = None
    if args.action in {'analyze', 'continue', 'generate'}:
        from dotenv import load_dotenv
        load_dotenv(ROOT / '.env')
        key = os.environ.get('DEEPSEEK_API_KEY')
        if not key:
            raise ValueError('API_KEY_MISSING')
        provider = RecordedProvider(TrialProvider(budget, key), OUTPUT, request)
    write(OUTPUT / f'started-{request}.json', {'action': args.action, 'arguments': arguments,
                                            'revision': args.revision})
    try:
        result = await ChapterRuntime(ChapterCheckpointStore(OUTPUT / 'chapters.sqlite')).execute(
            project_id=PROJECT, run_id=RUN, source_sha256=frozen['source_sha256'],
            expected_revision=args.revision, request_id=request, action=args.action,
            arguments=arguments, provider=provider)
        write(OUTPUT / f'result-{request}.json', result)
        if result['status'] != 'SUCCEEDED':
            write(OUTPUT / 'STOP.json', {'reason': 'COMMAND_FAILED', 'request': request})
        print(json.dumps({'status': result['status'], 'revision': result['revision'],
                          'budget': budget.status(), 'receipt': str(OUTPUT / f'result-{request}.json')}))
    except BaseException as exc:
        if not (OUTPUT / 'STOP.json').exists():
            write(OUTPUT / 'STOP.json', {'error_type': type(exc).__name__, 'budget': budget.status()})
        raise
    finally:
        if provider:
            await provider.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', default='preflight', choices=[
        'preflight', 'init', 'analyze', 'continue', 'accept', 'generate', 'review_structure',
        'review_dialogue', 'review_scene_metadata', 'review_entity_identity', 'review_scene_beat'])
    parser.add_argument('--revision', type=int)
    parser.add_argument('--arguments', default='{}')
    asyncio.run(execute(parser.parse_args()))

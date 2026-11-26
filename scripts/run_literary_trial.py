"""Explicit, bounded literary trial; default is read-only preflight, never publish."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import shutil
from pathlib import Path

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.state import AgentState
from packages.infra.parsing import parse_text
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.run_capacity_200k import (
    CapacityProvider,
    RecordedProvider,
    SettledBudget,
    implementation,
)
from scripts.run_last_ferry import write
from scripts.serve_fresh_workflow import ledger_rows

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'notes/fixtures/literary/kong_yiji_hui_20261126.txt'
PARENT = ROOT / 'data/real_acceptance/literary-kong-yiji-v016-20261126/budget.sqlite'
OUTPUT = ROOT / 'data/real_acceptance/literary-kong-yiji-cast-review-20261126'
PROJECT = 'literary-kong-yiji'
RUN = 'run:literary-kong-yiji:v016:20261126'
MAX_ATTEMPTS = 191


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def initial_session():
    document = parse_text(SOURCE.read_text('utf-8'), filename='chapter-experiment.txt')
    return ChapterAnalysisSession(document.spans, state=AgentState(project_id=PROJECT,
        run_id=RUN, source_artifact_id=f'experimental-source:{document.source_hash}'),
        max_chapter_chars=6000, split_long_chapters=True)


def plan():
    if digest(SOURCE) != 'd8d1a1f59a960d34273db1a6d20e2af02367b8f75db19ee19b8f3e3396844e96':
        raise ValueError('SOURCE_CHANGED')
    status = SettledBudget(PARENT).status()
    if status['new_attempts'] != 189 or status['settled_attempts'] != 189 or status['accounted_cny'] != 5.297704:
        raise ValueError('PARENT_LEDGER_CHANGED')
    if digest(PARENT) != '9668b18dbc0639d717d4adb7af645987c82f111b98be28d79b93d5dcf0c9c1d2':
        raise ValueError('PARENT_LEDGER_CHANGED')
    if digest(PARENT.parent / 'chapters.sqlite') != '2eb8ab8bc61b19ef8c1f9a6a570c31c38c3440b1330e859c97be86f48329868e':
        raise ValueError('PARENT_ANALYSIS_CHANGED')
    hashes = implementation()
    for path in [Path(__file__), SOURCE, SOURCE.with_suffix('.expected.json'),
                 ROOT / 'scripts/run_last_ferry.py', ROOT / 'scripts/serve_fresh_workflow.py']:
        hashes[str(path.relative_to(ROOT))] = digest(path)
    return {'version': 3, 'implementation': hashes, 'parent_sha256': digest(PARENT),
        'parent_checkpoint_sha256': digest(PARENT.parent / 'chapters.sqlite'),
        'migration': 'Copy validated revision-2 analysis into a new revision-1 store; no new analysis calls',
        'starting_budget': status, 'max_total_attempts': MAX_ATTEMPTS,
        'source_sha256': initial_session().snapshot()['source_sha256'],
        'pricing_checked': '2026-11-26', 'pricing_source':
        'https://api-docs.deepseek.com/zh-cn/quick_start/pricing/',
        'oracle_sent_to_model': False, 'publication_allowed': False,
        'stop': 'First failed command or unsupported review; no automatic retry',
        'scope': 'Known literary excerpt, not a blind quality benchmark'}


def validate(directory, expected):
    if json.loads((directory / 'plan.json').read_text()) != expected:
        raise ValueError('FROZEN_TRIAL_CHANGED')
    config, rows = ledger_rows(directory / 'budget.sqlite')
    prior_config, prior_rows = ledger_rows(PARENT)
    if config != prior_config or rows[:189] != prior_rows or not 189 <= len(rows) <= MAX_ATTEMPTS:
        raise ValueError('LEDGER_PREFIX_CHANGED')
    if (directory / 'STOP.json').exists():
        raise ValueError('TRIAL_STOPPED')
    started = list(directory.glob('started-*.json'))
    if any(not (directory / p.name.replace('started-', 'result-', 1)).exists() for p in started):
        raise ValueError('INCOMPLETE_COMMAND_REQUIRES_AUDIT')


async def execute(args):
    frozen = plan()
    if args.action == 'preflight':
        print(json.dumps(frozen, ensure_ascii=False, indent=2))
        return
    if args.action == 'init':
        OUTPUT.mkdir(mode=0o700, exist_ok=False)
        write(OUTPUT / 'plan.json', frozen)
        shutil.copyfile(Path(__file__), OUTPUT / 'runner-frozen.py')
        shutil.copyfile(PARENT, OUTPUT / 'budget.sqlite')
        (OUTPUT / 'budget.sqlite').chmod(0o600)
        session, prior_revision = ChapterCheckpointStore(PARENT.parent / 'chapters.sqlite', read_only=True).load(
            project_id=PROJECT, run_id=RUN, expected_source_sha256=frozen['source_sha256'])
        if prior_revision != 2 or session.snapshot()['status'] != 'WAITING_REVIEW':
            raise ValueError('UNEXPECTED_PARENT_STATE')
        revision = ChapterCheckpointStore(OUTPUT / 'chapters.sqlite').save(
            session, expected_revision=0, request_id='import')
        write(OUTPUT / 'import.json', {'revision': revision, 'parent_revision': prior_revision,
            'parent_checkpoint_sha256': frozen['parent_checkpoint_sha256'], 'snapshot': session.snapshot()})
        print(json.dumps({'revision': revision, 'directory': str(OUTPUT)}))
        return
    if args.revision is None:
        raise ValueError('EXPLICIT_REVISION_REQUIRED')
    validate(OUTPUT, frozen)
    arguments = json.loads(args.arguments)
    if arguments.get('retry'):
        raise ValueError('RETRY_NOT_AUTHORIZED')
    request = f'step-{args.revision}-{args.action.replace("_", "-")}'
    budget = SettledBudget(OUTPUT / 'budget.sqlite', max_attempts=MAX_ATTEMPTS)
    provider = None
    if args.action in {'analyze', 'continue', 'generate'}:
        from dotenv import load_dotenv
        load_dotenv(ROOT / '.env')
        key = os.environ.get('DEEPSEEK_API_KEY')
        if not key:
            raise ValueError('API_KEY_MISSING')
        provider = RecordedProvider(CapacityProvider(budget, key), OUTPUT, request)
    write(OUTPUT / f'started-{request}.json', {'action': args.action,
        'arguments': arguments, 'revision': args.revision})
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
        'preflight', 'init', 'analyze', 'continue', 'accept', 'generate',
        'review_structure', 'review_dialogue', 'review_scene_metadata',
        'review_entity_identity', 'review_scene_beat'])
    parser.add_argument('--revision', type=int)
    parser.add_argument('--arguments', default='{}')
    asyncio.run(execute(parser.parse_args()))

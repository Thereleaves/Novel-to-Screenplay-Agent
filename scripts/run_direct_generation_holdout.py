"""First analysis only: immutable evidence, existing ledger, no review/retry/publication."""
from __future__ import annotations

import argparse
import asyncio
import os
import shutil

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.state import AgentState
from packages.infra.parsing import parse_text
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_segmented_chapter import RecordedProvider
from scripts.prepare_direct_generation_holdout import OUT as PARENT_OUT
from scripts.prepare_direct_generation_holdout import SOURCE_SHA
from scripts.run_capacity_200k import implementation
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import DIRECTORY, ROOT, FinalBudget, FinalProvider, read, sha

LIVE = ROOT / 'data/real_acceptance/direct-generation-holdout-live-20261203'
OUT = ROOT / 'data/real_acceptance/direct-generation-holdout-frozen-20261203'
PROJECT, RUN = 'holdout-zhufu', 'run:holdout-zhufu:20261203'


def freeze_successor():
    # The merged tree added rehearsal_projection.py after the first freeze.
    # Preserve that plan, rather than ignoring additional files in its manifest.
    plan = read(PARENT_OUT / 'plan.json')
    if sha(PARENT_OUT / 'source.txt') != SOURCE_SHA:
        raise ValueError('HOLDOUT_SOURCE_CHANGED')
    plan['parent_plan_sha256'] = sha(PARENT_OUT / 'plan.json')
    plan['parent_plan'] = str(PARENT_OUT.relative_to(ROOT) / 'plan.json')
    plan['implementation_sha256'] = {p.relative_to(ROOT).as_posix(): sha(p)
        for folder in ('packages/agent', 'packages/prompts')
        for p in sorted((ROOT / folder).glob('*.py'))}
    plan['budget_snapshot'] = FinalBudget(DIRECTORY / 'budget.sqlite').status()
    plan['successor_reason'] = 'Merged tree added offline rehearsal projection; freeze complete file set before any holdout output.'
    OUT.mkdir(mode=0o700, exist_ok=False)
    shutil.copyfile(PARENT_OUT / 'source.txt', OUT / 'source.txt')
    shutil.copyfile(PARENT_OUT / 'preflight.json', OUT / 'preflight.json')
    write(OUT / 'plan.json', plan)
    return {'status': 'FROZEN_NOT_EXECUTED', 'directory': str(OUT)}


def validate_frozen(directory=OUT, root=ROOT):
    plan = read(directory / 'plan.json')
    if plan['status'] != 'FROZEN_NOT_EXECUTED' or plan['source_sha256'] != SOURCE_SHA:
        raise ValueError('INVALID_FROZEN_PLAN')
    if sha(directory / 'source.txt') != SOURCE_SHA:
        raise ValueError('HOLDOUT_SOURCE_CHANGED')
    current = {p.relative_to(root).as_posix(): sha(p)
               for folder in ('packages/agent', 'packages/prompts')
               for p in sorted((root / folder).glob('*.py'))}
    if current != plan['implementation_sha256']:
        raise ValueError('HOLDOUT_IMPLEMENTATION_CHANGED')
    return plan


class FirstResponseRecorder(RecordedProvider):
    async def generate_json(self, **kwargs):
        request = {k: v for k, v in kwargs.items() if k not in {'response_model', 'trace'}}
        request['response_schema'] = kwargs['response_model'].model_json_schema()
        write(self.directory / f'input-{self.calls + 1:03d}.json', request)
        return await super().generate_json(**kwargs)


def classify(result, snapshot):
    if result['status'] != 'SUCCEEDED' or snapshot.get('error'):
        return 'FIRST_ANALYSIS_FAILED'
    candidate = snapshot.get('candidate') or {}
    if candidate.get('pending_review_ids') or candidate.get('structure_core', {}).get('unresolved'):
        return 'BLOCKED_REVIEW'
    # A successful command is not proof of full-text generation.
    return 'FIRST_ANALYSIS_ONLY'


async def execute(*, live=False):
    frozen = validate_frozen()
    budget = FinalBudget(DIRECTORY / 'budget.sqlite')
    before = budget.status()
    if before['new_attempts'] != before['settled_attempts']:
        raise ValueError('UNSETTLED_REQUEST_REQUIRES_INVESTIGATION')
    if not live:
        return {'status': 'PREFLIGHT_NO_CALLS', 'budget': before, 'source_sha256': SOURCE_SHA}
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
    key = os.environ.get('DEEPSEEK_API_KEY')
    if not key:
        raise ValueError('API_KEY_MISSING')
    # Exclusive creation blocks repeats, including crashes and failed attempts.
    LIVE.mkdir(mode=0o700, exist_ok=False)
    write(LIVE / 'start.json', {'frozen_plan': frozen, 'plan_sha256': sha(OUT / 'plan.json'),
        'implementation': implementation(), 'runner_sha256': sha(ROOT / 'scripts/run_direct_generation_holdout.py'),
        'budget_before': before, 'shared_ledger': str(DIRECTORY / 'budget.sqlite'),
        'pricing_checked': '2026-12-03', 'peak_input_cny_per_million': 2,
        'peak_output_cny_per_million': 8, 'published': False})
    provider = FirstResponseRecorder(FinalProvider(budget, key, capture_prefix=LIVE / 'http'), LIVE, 'first')
    try:
        doc = parse_text((OUT / 'source.txt').read_text(encoding='utf-8'), filename='chapter-experiment.txt')
        session = ChapterAnalysisSession(doc.spans, state=AgentState(project_id=PROJECT, run_id=RUN,
            source_artifact_id=f'experimental-source:{doc.source_hash}'),
            max_chapter_chars=2000, split_long_chapters=True)
        store = ChapterCheckpointStore(LIVE / 'chapters.sqlite')
        revision = store.save(session, expected_revision=0, request_id='import')
        result = await ChapterRuntime(store).execute(project_id=PROJECT, run_id=RUN,
            source_sha256=session.snapshot()['source_sha256'], expected_revision=revision,
            request_id='first-analysis', action='analyze', provider=provider)
        write(LIVE / 'result.json', result)
        saved, _ = store.load(project_id=PROJECT, run_id=RUN,
                             expected_source_sha256=session.snapshot()['source_sha256'])
        snapshot = saved.snapshot()
        write(LIVE / 'snapshot.json', snapshot)
        after = budget.status()
        outcome = classify(result, snapshot)
        report = {'outcome': outcome, 'full_text_generated': False, 'published': False,
            'review_gate_actions': 0, 'manual_content_edits': 0, 'repair_requests': 0,
            'model_requests': after['new_attempts'] - before['new_attempts'],
            'budget_after': after, 'semantic_quality': None, 'source_coverage_and_order': None}
        write(LIVE / 'report.json', report)
        write(LIVE / 'STOP.json', {'reason': outcome, 'automatic_continuation': False})
        return report
    except BaseException as exc:
        if not (LIVE / 'STOP.json').exists():
            write(LIVE / 'STOP.json', {'reason': type(exc).__name__, 'budget': budget.status()})
        raise
    finally:
        await provider.close()


if __name__ == '__main__':
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--live', action='store_true')
    mode.add_argument('--prepare', action='store_true')
    args = parser.parse_args()
    print(json.dumps(freeze_successor() if args.prepare else asyncio.run(execute(live=args.live)), ensure_ascii=False))

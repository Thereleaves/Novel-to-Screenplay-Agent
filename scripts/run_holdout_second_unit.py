"""One second-unit structure request in an independent successor; no attribution."""
from __future__ import annotations

import argparse
import asyncio
import os

from packages.agent.chapter_runtime import ChapterRuntime
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.accept_holdout_first_unit import DEST as PARENT
from scripts.run_direct_generation_holdout import PROJECT, RUN, FirstResponseRecorder
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import DIRECTORY, ROOT, FinalBudget, FinalProvider, read, sha

DEST = ROOT / 'data/real_acceptance/direct-generation-unit1-structure-20261203'
PINS = {'chapters.sqlite': 'aad31ae5b2eb63c0486e464c566a35c4606e7b3348f2ff60542767f64035e82c',
        'snapshot.json': '2f4a76236fe5ed57e2f5a9823d233ea2dd106dab8836466a3e100fb5d5038b97'}


class StructureOnly(FirstResponseRecorder):
    async def generate_json(self, **kwargs):
        if kwargs.get('stage') != 'EXTRACT_STRUCTURE' or self.calls:
            raise ValueError('ONE_STRUCTURE_REQUEST_ONLY')
        return await super().generate_json(**kwargs)


def prepare(*, parent=None, pins=None, accepted_units=1):
    parent = PARENT if parent is None else parent
    pins = PINS if pins is None else pins
    if any(sha(parent / name) != digest for name, digest in pins.items()):
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    expected = read(parent / 'snapshot.json')
    run, _ = ChapterCheckpointStore(parent / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=expected['source_sha256'])
    snapshot = run.snapshot()
    if (snapshot != expected or snapshot['analysis_units']['accepted_units'] != accepted_units
            or snapshot['candidate'] is not None or snapshot['error']
            or not snapshot['require_structure_review'] or 'structure_source_checks' not in snapshot):
        raise ValueError('SECOND_UNIT_BOUNDARY_REQUIRED')
    return run


async def execute(*, live=False, parent=None, dest=None, pins=None, accepted_units=1):
    PARENT = globals()['PARENT'] if parent is None else parent
    DEST = globals()['DEST'] if dest is None else dest
    run = prepare(parent=PARENT, pins=pins, accepted_units=accepted_units)
    parent_hashes = {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}
    before_snapshot = run.snapshot()
    budget = FinalBudget(DIRECTORY / 'budget.sqlite')
    before = budget.status()
    if before['new_attempts'] != before['settled_attempts']:
        raise ValueError('UNSETTLED_REQUEST_REQUIRES_INVESTIGATION')
    if not live:
        return {'status': 'PREFLIGHT_NO_CALLS', 'maximum_requests': 1, 'budget': before,
                'unit': before_snapshot['analysis_units']['units'][accepted_units]}
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
    key = os.environ.get('DEEPSEEK_API_KEY')
    if not key:
        raise ValueError('API_KEY_MISSING')
    DEST.mkdir(mode=0o700, exist_ok=False)
    write(DEST / 'start.json', {'parent_evidence_sha256': parent_hashes, 'budget_before': before,
        'maximum_requests': 1, 'automatic_retry': False, 'unit_index': accepted_units,
        'implementation_sha256': {p.relative_to(ROOT).as_posix(): sha(p)
                                  for p in sorted((ROOT / 'packages').rglob('*.py'))},
        'runner_sha256': sha(ROOT / 'scripts/run_holdout_second_unit.py')})
    provider = StructureOnly(FinalProvider(budget, key, capture_prefix=DEST / 'http'), DEST,
                             f'unit{accepted_units}')
    try:
        store = ChapterCheckpointStore(DEST / 'chapters.sqlite')
        revision = store.save(run, expected_revision=0, request_id='accepted-prefix-import')
        result = await ChapterRuntime(store).execute(project_id=PROJECT, run_id=RUN,
            source_sha256=before_snapshot['source_sha256'], expected_revision=revision,
            request_id=f'unit{accepted_units}-structure', action='analyze', provider=provider)
        write(DEST / 'result.json', result)
        saved, _ = store.load(project_id=PROJECT, run_id=RUN,
                             expected_source_sha256=before_snapshot['source_sha256'])
        snapshot = saved.snapshot()
        write(DEST / 'snapshot.json', snapshot)
        if (snapshot['accepted_structure'] != before_snapshot['accepted_structure']
                or snapshot['structure_source_reviews'] != before_snapshot['structure_source_reviews']):
            raise ValueError('ACCEPTED_PREFIX_CHANGED')
        if parent_hashes != {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}:
            raise ValueError('PARENT_EVIDENCE_CHANGED')
        candidate = snapshot.get('candidate') or {}
        context = snapshot['structure_source_checks']['current']
        report = {'outcome': 'STRUCTURE_REVIEW_BOUNDARY' if result['status'] == 'SUCCEEDED'
                  else 'UNIT_ANALYSIS_FAILED', 'unit_index': accepted_units, 'model_requests': provider.calls,
            'accepted_units': snapshot['analysis_units']['accepted_units'],
            'pending_review_ids': candidate.get('pending_review_ids', []),
            'unresolved': candidate.get('structure_core', {}).get('unresolved', []),
            'source_risks': context['report']['risks'] if context else [],
            'budget_after': budget.status(), 'full_text_generated': False, 'published': False}
        write(DEST / 'report.json', report)
        write(DEST / 'STOP.json', {'reason': report['outcome'], 'automatic_continuation': False})
        return {k: v for k, v in report.items() if k not in {'source_risks', 'unresolved'}} | {
            'risk_codes': [r['code'] for r in report['source_risks']], 'unresolved_count': len(report['unresolved'])}
    except BaseException as exc:
        if not (DEST / 'STOP.json').exists():
            write(DEST / 'STOP.json', {'reason': type(exc).__name__, 'budget': budget.status()})
        raise
    finally:
        await provider.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true')
    print(asyncio.run(execute(live=parser.parse_args().live)))

"""Bounded third-unit attribution in a new checkpoint, never accept or generate."""
import argparse
import asyncio
import os

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.chapter_runtime import ChapterRuntime
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.review_holdout_third_unit import DEST as PARENT
from scripts.run_direct_generation_holdout import PROJECT, RUN, FirstResponseRecorder
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import DIRECTORY, ROOT, FinalBudget, FinalProvider, read, sha

DEST = ROOT / 'data/real_acceptance/direct-generation-unit2-attribution-20261203'
PINS = {'chapters.sqlite': '31f319fedb8bbcbd39b13ac2460ef4c07c27040d2b241ac000b0895d9489d7b3',
        'snapshot.json': 'ecde222f255feb642d75b826c642dee82cdfd5b5c1ce80dcd73b94fe1e352090'}


class AttributionOnly(FirstResponseRecorder):
    async def generate_json(self, **kwargs):
        if kwargs.get('stage') != 'ATTRIBUTE_DIALOGUE' or self.calls >= 7:
            raise ValueError('UNIT2_ATTRIBUTION_SCOPE_OR_LIMIT')
        return await super().generate_json(**kwargs)


def prepare():
    if any(sha(PARENT / name) != value for name, value in PINS.items()):
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    before = read(PARENT / 'snapshot.json')
    run, _ = ChapterCheckpointStore(PARENT / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=before['source_sha256'])
    if (run.snapshot() != before or before['analysis_units']['accepted_units'] != 2
            or before['structure_source_checks']['current']['report']['risks']
            or len(run._candidate.structure_core.structure.scenes) != 7):
        raise ValueError('EXPECTED_UNIT2_REVIEW_BOUNDARY')
    return run


async def execute(*, live=False, destination=None, provider_class=AttributionOnly,
                  parent=None, prepared_run=None, maximum_requests=7):
    if type(maximum_requests) is not int or not 1 <= maximum_requests <= 10:
        raise ValueError('INVALID_ATTRIBUTION_REQUEST_CAP')
    DEST = globals()['DEST'] if destination is None else destination
    PARENT = globals()['PARENT'] if parent is None else parent
    run = prepare() if prepared_run is None else prepared_run
    checkpoint = run.checkpoint()
    if ChapterAnalysisSession.from_checkpoint(checkpoint).checkpoint() != checkpoint:
        raise ValueError('PREFLIGHT_REOPEN_MISMATCH')
    before_snapshot = run.snapshot()
    parents = {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}
    budget = FinalBudget(DIRECTORY / 'budget.sqlite')
    before = budget.status()
    if before['new_attempts'] != before['settled_attempts']:
        raise ValueError('UNSETTLED_REQUEST_REQUIRES_INVESTIGATION')
    if not live:
        return {'status': 'PREFLIGHT_NO_CALLS', 'maximum_requests': maximum_requests, 'budget': before}
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
    key = os.environ.get('DEEPSEEK_API_KEY')
    if not key:
        raise ValueError('API_KEY_MISSING')
    DEST.mkdir(mode=0o700, exist_ok=False)
    write(DEST / 'start.json', {'parent_sha256': parents, 'budget_before': before,
        'maximum_requests': maximum_requests, 'automatic_retry': False,
        'implementation_sha256': {p.relative_to(ROOT).as_posix(): sha(p)
                                  for p in sorted((ROOT / 'packages').rglob('*.py'))},
        'runner_sha256': sha(ROOT / 'scripts/run_holdout_third_attribution.py')})
    provider = provider_class(FinalProvider(budget, key, capture_prefix=DEST / 'http'), DEST, 'unit2')
    try:
        store = ChapterCheckpointStore(DEST / 'chapters.sqlite')
        revision = store.save(run, expected_revision=0, request_id='reviewed-structure-import')
        result = await ChapterRuntime(store).execute(project_id=PROJECT, run_id=RUN,
            source_sha256=before_snapshot['source_sha256'], expected_revision=revision,
            request_id='unit2-attribution', action='continue', provider=provider)
        write(DEST / 'result.json', result)
        saved, _ = store.load(project_id=PROJECT, run_id=RUN,
                             expected_source_sha256=before_snapshot['source_sha256'])
        snapshot = saved.snapshot()
        write(DEST / 'snapshot.json', snapshot)
        if (snapshot['accepted_structure'] != before_snapshot['accepted_structure']
                or parents != {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}):
            raise ValueError('PARENT_OR_ACCEPTED_PREFIX_CHANGED')
        pending = (snapshot.get('candidate') or {}).get('pending_review_ids', [])
        report = {'outcome': 'ATTRIBUTION_FAILED' if result['status'] != 'SUCCEEDED' else
                  ('BLOCKED_REVIEW' if pending else 'ATTRIBUTION_ONLY'),
            'model_requests': getattr(provider, 'live_calls', provider.calls),
            'replayed_requests': getattr(provider, 'replayed_calls', 0),
            'pending_review_ids': pending, 'accepted_units': snapshot['analysis_units']['accepted_units'],
            'budget_after': budget.status(), 'full_text_generated': False, 'published': False}
        write(DEST / 'report.json', report)
        write(DEST / 'STOP.json', {'reason': report['outcome'], 'automatic_continuation': False})
        return report
    except BaseException as exc:
        if not (DEST / 'STOP.json').exists():
            write(DEST / 'STOP.json', {'reason': type(exc).__name__, 'budget': budget.status()})
        raise
    finally:
        await provider.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--v016-successor', action='store_true',
                        help='Independent full-unit v0.1.6 attempt; preserve the old STOP.')
    args = parser.parse_args()
    destination = (ROOT / 'data/real_acceptance/direct-generation-unit2-attribution-v016-20261204'
                   if args.v016_successor else None)
    print(asyncio.run(execute(live=args.live, destination=destination)))

"""Offline explicit duplicate-row review; no provider, acceptance or publication."""
import asyncio

from packages.agent.structure_duplicate_review import digest, review_identical_characters
from packages.agent.structure_normalization import RawStoryStructure
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.run_direct_generation_holdout import PROJECT, RUN
from scripts.run_holdout_second_unit import prepare
from scripts.run_holdout_third_unit import DEST as FAILED
from scripts.run_holdout_third_unit import PARENT, PINS
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import ROOT, read, sha

DEST = ROOT / 'data/real_acceptance/direct-generation-unit2-deduplicated-20261203'
RAW_PIN = '7acdd8d238b77aa3a6e43a8960d25a5eb628169f3a233f3c08340daec88781bc'
INPUT_PIN = '2a397fd49e1068a7f8326156554b6035582ecff614471f2c974c104788a0ffcd'


class ReviewedReplay:
    def __init__(self, reviewed, request):
        self.reviewed, self.request, self.calls = reviewed, request, 0

    async def generate_json(self, **kwargs):
        request = {k: v for k, v in kwargs.items() if k not in {'response_model', 'trace'}}
        request['response_schema'] = kwargs['response_model'].model_json_schema()
        if self.calls or request != self.request or kwargs.get('stage') != 'EXTRACT_STRUCTURE':
            raise ValueError('REPLAY_REQUEST_OR_SCOPE_CHANGED')
        self.calls += 1
        return kwargs['response_model'].model_validate(self.reviewed.model_dump(mode='json'))


async def execute():
    raw_path, input_path = FAILED / 'structured-unit2-001.json', FAILED / 'input-001.json'
    if sha(raw_path) != RAW_PIN or sha(input_path) != INPUT_PIN:
        raise ValueError('FROZEN_RESPONSE_CHANGED')
    parents = {str(p): sha(p) for folder in (PARENT, FAILED) for p in folder.iterdir() if p.is_file()}
    run = prepare(parent=PARENT, pins=PINS, accepted_units=2)
    before = run.snapshot()
    raw = RawStoryStructure.model_validate(read(raw_path)['response'])
    reviewed, receipt = review_identical_characters(raw,
        expected_sha256=digest(raw.model_dump(mode='json')), reviewer='AGENT',
        reason='原响应第5/8个人物逐字段完全相同；仅删除重复行，不认可其身份推断，不改变场景/证据/置信度。')
    replay = ReviewedReplay(reviewed, read(input_path))
    await run.analyze_next(replay)
    snapshot = run.snapshot()
    if (snapshot['accepted_structure'] != before['accepted_structure']
            or snapshot['structure_source_reviews'] != before['structure_source_reviews']):
        raise ValueError('ACCEPTED_PREFIX_CHANGED')
    if any(sha(ROOT / p) != value for p, value in parents.items()):
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    DEST.mkdir(mode=0o700, exist_ok=False)
    write(DEST / 'review.json', receipt)
    write(DEST / 'reviewed-raw.json', reviewed.model_dump(mode='json'))
    write(DEST / 'provenance.json', {'parent_sha256': parents,
        'runner_sha256': sha(ROOT / 'scripts/replay_holdout_third_unit.py'),
        'review_implementation_sha256': sha(ROOT / 'packages/agent/structure_duplicate_review.py'),
        'model_requests': 0, 'replayed_requests': replay.calls})
    store = ChapterCheckpointStore(DEST / 'chapters.sqlite')
    store.save(run, expected_revision=0, request_id='explicit-identical-row-review')
    loaded, _ = store.load(project_id=PROJECT, run_id=RUN,
                           expected_source_sha256=snapshot['source_sha256'])
    if loaded.snapshot() != snapshot:
        raise ValueError('CHECKPOINT_REPLAY_MISMATCH')
    write(DEST / 'snapshot.json', snapshot)
    report = {'outcome': 'STRUCTURE_REVIEW_REQUIRED', 'accepted_units': 2,
        'model_requests': 0, 'full_text_generated': False, 'published': False,
        'source_risks': snapshot['structure_source_checks']['current']['report']['risks']}
    write(DEST / 'report.json', report)
    write(DEST / 'STOP.json', {'reason': report['outcome'], 'automatic_continuation': False})
    return {'outcome': report['outcome'], 'source_risk_count': len(report['source_risks']),
            'model_requests': 0}


if __name__ == '__main__':
    print(asyncio.run(execute()))

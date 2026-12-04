"""One conditioned attribution attempt; shared budget, no acceptance or generation."""
from __future__ import annotations

import argparse
import asyncio
import os

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.infra.parsing import parse_text
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.review_holdout_structure_successor import DEST as PARENT
from scripts.run_direct_generation_holdout import OUT, PROJECT, RUN, FirstResponseRecorder
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import DIRECTORY, ROOT, FinalBudget, FinalProvider, read, sha

DEST = ROOT / 'data/real_acceptance/direct-generation-conditioned-attribution-20261203'
PINS = {'chapters.sqlite': 'e51a0a09d3707aefc365681c5079f157aa57e4363fccd70fd1c88ab22e0b8352',
        'report.json': 'd2d3d4feeef32b94532352a7e78a5b3cc6a3a4abfa3ce7f0211287ba8fa78f55'}


class AttributionOnly(FirstResponseRecorder):
    async def generate_json(self, **kwargs):
        if kwargs.get('stage') != 'ATTRIBUTE_DIALOGUE' or self.calls >= 4:
            raise ValueError('ATTRIBUTION_SCOPE_OR_CALL_LIMIT')
        return await super().generate_json(**kwargs)


def prepare():
    if any(sha(PARENT / name) != digest for name, digest in PINS.items()):
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    report = read(PARENT / 'report.json')
    from scripts.prepare_direct_generation_holdout import SOURCE_SHA
    if sha(OUT / 'source.txt') != SOURCE_SHA:
        raise ValueError('SOURCE_CHANGED')
    doc = parse_text((OUT / 'source.txt').read_text(encoding='utf-8'), filename='chapter-experiment.txt')
    source_hash = fingerprint({'spans': [s.model_dump() for s in doc.spans]})
    run, _ = ChapterCheckpointStore(PARENT / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=source_hash)
    context = run.snapshot()['structure_source_checks']['current']
    risks = context['report']['risks']
    if len(risks) != 1 or risks[0]['code'] != 'SCENE_DAY_TRANSITION_REVIEW':
        raise ValueError('EXPECTED_TIME_RISK_CHANGED')
    risk = risks[0]
    decision = {'context_sha256': context['context_sha256'], 'decisions': [{
        'risk_id': risk['id'], 'action': 'KEEP_WITH_SOURCE', 'reviewer': 'AGENT',
        'reason': '保留整段多日概述及习俗，不断言同一时地；生成强制携带逐字绑定的四片时间层次标注。',
        'citations': risk['citations'],
        'required_narrative_review': report['narrative_review_draft']['review']}]}
    run.review_source_checks(expected_fingerprint=run.snapshot()['fingerprint'], review=decision)
    restored = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    if restored.checkpoint() != run.checkpoint():
        raise ValueError('CONDITION_REPLAY_MISMATCH')
    return run, decision


async def execute(*, live=False):
    parent_hashes = {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}
    run, decision = prepare()
    budget = FinalBudget(DIRECTORY / 'budget.sqlite')
    before = budget.status()
    if before['new_attempts'] != before['settled_attempts']:
        raise ValueError('UNSETTLED_REQUEST_REQUIRES_INVESTIGATION')
    if not live:
        return {'status': 'CONDITION_VALIDATED_NO_CALLS', 'budget': before,
                'maximum_requests': 4, 'accepted_units': 0, 'full_text_generated': False}
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
    key = os.environ.get('DEEPSEEK_API_KEY')
    if not key:
        raise ValueError('API_KEY_MISSING')
    DEST.mkdir(mode=0o700, exist_ok=False)
    write(DEST / 'start.json', {'parent_evidence_sha256': parent_hashes, 'decision': decision,
        'budget_before': before, 'maximum_requests': 4, 'automatic_retry': False,
        'implementation_sha256': {p.relative_to(ROOT).as_posix(): sha(p)
                                  for p in sorted((ROOT / 'packages').rglob('*.py'))},
        'runner_sha256': sha(ROOT / 'scripts/run_holdout_conditioned_attribution.py')})
    provider = AttributionOnly(FinalProvider(budget, key, capture_prefix=DEST / 'http'), DEST, 'conditioned')
    try:
        store = ChapterCheckpointStore(DEST / 'chapters.sqlite')
        revision = store.save(run, expected_revision=0, request_id='conditioned-source-review')
        result = await ChapterRuntime(store).execute(project_id=PROJECT, run_id=RUN,
            source_sha256=run.snapshot()['source_sha256'], expected_revision=revision,
            request_id='conditioned-attribution', action='continue', provider=provider)
        write(DEST / 'result.json', result)
        saved, _ = store.load(project_id=PROJECT, run_id=RUN,
                             expected_source_sha256=run.snapshot()['source_sha256'])
        snapshot = saved.snapshot()
        write(DEST / 'snapshot.json', snapshot)
        pending = (snapshot.get('candidate') or {}).get('pending_review_ids', [])
        outcome = 'ATTRIBUTION_FAILED' if result['status'] != 'SUCCEEDED' else (
            'BLOCKED_REVIEW' if pending else 'ATTRIBUTION_ONLY')
        if parent_hashes != {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}:
            raise ValueError('PARENT_EVIDENCE_CHANGED')
        report = {'outcome': outcome, 'model_requests': provider.calls, 'pending_review_ids': pending,
            'budget_after': budget.status(), 'accepted_units': 0, 'full_text_generated': False,
            'published': False, 'condition_receipt_version': 2}
        write(DEST / 'report.json', report)
        write(DEST / 'STOP.json', {'reason': outcome, 'automatic_continuation': False})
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
    print(asyncio.run(execute(live=parser.parse_args().live)))

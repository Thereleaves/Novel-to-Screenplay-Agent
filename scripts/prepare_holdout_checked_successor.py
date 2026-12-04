"""Offline successor with source checks; never approve risks or call a model."""
from __future__ import annotations

import argparse
import asyncio
import json

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.state import AgentState
from packages.infra.parsing import parse_text
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.prepare_direct_generation_holdout import SOURCE_SHA
from scripts.run_direct_generation_holdout import LIVE, OUT, PROJECT, RUN
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import ROOT, read, sha

DEST = ROOT / 'data/real_acceptance/direct-generation-checked-offline-20261203'
PINS = {
    'input-001.json': '2446d4a1911508a34095703abd7b3d9bcff6deb5900f2eac36d1ba9bd64db12d',
    'structured-first-001.json': '39ddee62da9bc097a35495425206afea62c23c8176f7d4198b34cd54044a2c30',
}


class ExactStructureReplay:
    def __init__(self, request, capture):
        self.request, self.capture, self.calls = request, capture, 0

    async def generate_json(self, **kwargs):
        request = {k: v for k, v in kwargs.items() if k not in {'response_model', 'trace'}}
        request['response_schema'] = kwargs['response_model'].model_json_schema()
        if (self.calls or request != self.request or request.get('stage') != 'EXTRACT_STRUCTURE'
                or self.capture.get('status') != 'UNNORMALIZED_MODEL_OUTPUT'
                or self.capture.get('stage') != request['stage']
                or self.capture.get('prompt_version') != request.get('prompt_version')):
            raise ValueError('EXACT_STRUCTURE_REPLAY_REQUIRED')
        response = kwargs['response_model'].model_validate(self.capture['response'])
        self.calls += 1
        return response


async def prepare(*, save=False):
    # Old evidence is read only. Do not load/migrate its live checkpoint.
    for name, digest in PINS.items():
        if sha(LIVE / name) != digest:
            raise ValueError('PARENT_CAPTURE_CHANGED')
    if sha(OUT / 'source.txt') != SOURCE_SHA:
        raise ValueError('SOURCE_CHANGED')
    parent_hashes = {p.name: sha(p) for p in LIVE.iterdir() if p.is_file()}
    doc = parse_text((OUT / 'source.txt').read_text(encoding='utf-8'), filename='chapter-experiment.txt')
    run = ChapterAnalysisSession(doc.spans, state=AgentState(project_id=PROJECT, run_id=RUN,
        source_artifact_id=f'experimental-source:{doc.source_hash}'), max_chapter_chars=2000,
        split_long_chapters=True, require_structure_review=True, require_source_checks=True)
    provider = ExactStructureReplay(read(LIVE / 'input-001.json'), read(LIVE / 'structured-first-001.json'))
    await run.analyze_next(provider)
    before = run.checkpoint()
    try:
        await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    except ValueError as exc:
        if str(exc) != 'STRUCTURE_SOURCE_REVIEW_REQUIRED':
            raise
    else:
        raise ValueError('EXPECTED_SOURCE_GATE_DID_NOT_BLOCK')
    if run.checkpoint() != before or provider.calls != 1:
        raise ValueError('BLOCKED_CONTINUE_CHANGED_STATE')
    if parent_hashes != {p.name: sha(p) for p in LIVE.iterdir() if p.is_file()}:
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    context = run.snapshot()['structure_source_checks']['current']
    report = {'kind': 'OFFLINE_CHECKED_SUCCESSOR', 'model_requests': 0,
        'replayed_structure_responses': 1, 'review_actions': 0, 'accepted_units': 0,
        'full_text_generated': False, 'published': False,
        'continue_blocked_before_attribution': True, 'source_context': context,
        'parent_evidence_sha256': parent_hashes, 'source_sha256': SOURCE_SHA,
        'implementation_sha256': {p.relative_to(ROOT).as_posix(): sha(p)
            for p in sorted((ROOT / 'packages').rglob('*.py'))},
        'runner_sha256': sha(ROOT / 'scripts/prepare_holdout_checked_successor.py'),
        'identity_scope': 'Same project/run only for exact replay; isolated checkpoint, never merge into parent.'}
    if save:
        DEST.mkdir(mode=0o700, exist_ok=False)
        store = ChapterCheckpointStore(DEST / 'chapters.sqlite')
        revision = store.save(run, expected_revision=0, request_id='offline-replayed-structure')
        restored, actual_revision = store.load(project_id=PROJECT, run_id=RUN,
            expected_source_sha256=run.snapshot()['source_sha256'])
        if actual_revision != revision or restored.checkpoint() != before:
            raise ValueError('SUCCESSOR_REOPEN_MISMATCH')
        write(DEST / 'report.json', report)
        write(DEST / 'STOP.json', {'reason': 'SOURCE_REVIEW_REQUIRED', 'automatic_continuation': False})
    return {'saved': save, 'directory': str(DEST) if save else None, 'model_requests': 0,
        'risk_codes': [r['code'] for r in context['report']['risks']],
        'continue_blocked_before_attribution': True}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save', action='store_true')
    print(json.dumps(asyncio.run(prepare(save=parser.parse_args().save)), ensure_ascii=False))

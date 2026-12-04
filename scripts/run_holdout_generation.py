"""One independently frozen full-generation attempt; first failure stops, no retries."""
from __future__ import annotations

import argparse
import asyncio
import os

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.narrative_layer_review import PROMPT_VERSION, request_fingerprint
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.prepare_holdout_generation import PARENT, prepare
from scripts.review_holdout_generation_layers import DEST as REVIEWED
from scripts.review_holdout_generation_layers import load_parent
from scripts.run_direct_generation_holdout import FirstResponseRecorder
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import DIRECTORY, ROOT, FinalBudget, FinalProvider, read, sha

DEST = ROOT / 'data/real_acceptance/direct-generation-screenplay-live-20261204'
REVIEWED_MANIFEST = '8b1bfb70ec787e3bf50d7ad77c0b6aff09d7456e7c7afe07592b9c9f3d40531c'


class GenerationOnly(FirstResponseRecorder):
    def __init__(self, provider, directory, requests):
        super().__init__(provider, directory, 'generation')
        self.expected_requests = tuple(requests)

    async def generate_json(self, **kwargs):
        if (kwargs.get('stage') != 'ADAPT_SCENE' or kwargs.get('prompt_version') != PROMPT_VERSION
                or self.calls >= len(self.expected_requests)):
            raise ValueError('GENERATION_ONLY_NO_REPAIR_OR_EXTRA_CALLS')
        if request_fingerprint(kwargs['messages']) != self.expected_requests[self.calls]:
            raise ValueError('FROZEN_GENERATION_REQUEST_CHANGED')
        print(f'ADAPT {self.calls + 1}/{len(self.expected_requests)}', flush=True)
        return await super().generate_json(**kwargs)


def preflight():
    run, _, parent_hashes = load_parent()
    if sha(REVIEWED / 'manifest.json') != REVIEWED_MANIFEST:
        raise ValueError('REVIEW_MANIFEST_CHANGED')
    reviews_hashes = read(REVIEWED / 'manifest.json')
    if any(sha(REVIEWED / n) != h for n, h in reviews_hashes.items()):
        raise ValueError('REVIEW_EVIDENCE_CHANGED')
    reviews = read(REVIEWED / 'narrative-reviews.json')
    report, _ = prepare(run, reviews)
    if (report['status'] != 'INPUT_PREFLIGHT_READY' or report['fully_annotated_scenes'] != 32
            or report['scenes'] != read(REVIEWED / 'report.json')['scenes']):
        raise ValueError('REVIEWED_GENERATION_INPUT_CHANGED')
    return run, reviews, report, parent_hashes, reviews_hashes


async def execute(*, live=False):
    run, reviews, report, parents, reviewed = preflight()
    budget = FinalBudget(DIRECTORY / 'budget.sqlite')
    before = budget.status()
    if before['new_attempts'] != before['settled_attempts']:
        raise ValueError('UNSETTLED_REQUEST_REQUIRES_INVESTIGATION')
    if not live:
        return {'status': 'INPUT_PREFLIGHT_READY', 'scene_count': report['scene_count'],
                'model_calls': 0, 'budget': before}
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
    key = os.environ.get('DEEPSEEK_API_KEY')
    if not key:
        raise ValueError('API_KEY_MISSING')
    # Freeze an independent successor; existing output/STOP is never resumed.
    DEST.mkdir(mode=0o700, exist_ok=False)
    write(DEST / 'start.json', {'parent_files_sha256': parents, 'review_files_sha256': reviewed,
        'review_manifest_sha256': REVIEWED_MANIFEST, 'budget_before': before,
        'maximum_requests': 32, 'first_failure_stop': True, 'automatic_retry': False,
        'pricing_checked': '2026-12-04', 'pricing_source': 'https://api-docs.deepseek.com/zh-cn/quick_start/pricing/',
        'peak_input_cny_per_million': 2, 'peak_output_cny_per_million': 8,
        'implementation_sha256': {p.relative_to(ROOT).as_posix(): sha(p)
            for p in [*sorted((ROOT / 'packages').rglob('*.py')),
                ROOT / 'scripts/run_holdout_generation.py', ROOT / 'scripts/run_natural_10k_final.py']}})
    write(DEST / 'narrative-reviews.json', reviews)
    store = ChapterCheckpointStore(DEST / 'chapters.sqlite')
    store.path.chmod(0o600)
    revision = store.save(run, expected_revision=0, request_id='reviewed-analysis-import')
    provider = GenerationOnly(FinalProvider(budget, key, capture_prefix=DEST / 'http'), DEST,
                              [r['request_sha256'] for r in report['scenes']])
    try:
        state = run.snapshot()
        result = await ChapterRuntime(store).execute(project_id=state['project_id'], run_id=state['run_id'],
            source_sha256=state['source_sha256'], expected_revision=revision,
            request_id='generation-first-attempt', action='generate', provider=provider,
            arguments={'target_format': 'stage', 'narrative_reviews': reviews})
        write(DEST / 'result.json', result)
        saved, revision = store.load(project_id=state['project_id'], run_id=state['run_id'],
                                    expected_source_sha256=state['source_sha256'])
        checkpoint = saved.checkpoint()
        if ChapterAnalysisSession.from_checkpoint(checkpoint).checkpoint() != checkpoint:
            raise ValueError('GENERATED_CHECKPOINT_REOPEN_CHANGED')
        write(DEST / 'checkpoint.json', checkpoint)
        write(DEST / 'snapshot.json', saved.snapshot())
        generation = saved.generation_result()
        write(DEST / 'generation.json', generation)
        progress = store.scene_progress(saved, expected_revision=revision, profile=provider.scene_resume_identity())
        if (any(sha(PARENT / n) != h for n, h in parents.items())
                or any(sha(REVIEWED / n) != h for n, h in reviewed.items())):
            raise ValueError('PARENT_EVIDENCE_CHANGED_DURING_GENERATION')
        after = budget.status()
        outcome = (generation or {}).get('outcome', 'GENERATION_NOT_COMPLETED')
        result_report = {'outcome': outcome, 'runtime_status': result['status'],
            'model_requests': after['new_attempts'] - before['new_attempts'],
            'verified_scene_count': progress['cached_scene_count'], 'scene_count': 32,
            'failed_scene_id': (generation or {}).get('failed_scene_id'),
            'error_code': (generation or {}).get('error_code'), 'budget_after': after,
            'full_candidate_generated': outcome == 'READY_CANDIDATE',
            'content_acceptance': 'NOT_PERFORMED', 'published': False, 'human_signoff': False}
        write(DEST / 'report.json', result_report)
        write(DEST / 'STOP.json', {'reason': outcome, 'automatic_continuation': False})
        write(DEST / 'manifest.json', {p.name: sha(p) for p in DEST.iterdir() if p.is_file()})
        return result_report
    except BaseException as exc:
        if not (DEST / 'STOP.json').exists():
            write(DEST / 'STOP.json', {'reason': type(exc).__name__, 'budget': budget.status(),
                                      'automatic_continuation': False})
        raise
    finally:
        await provider.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true')
    print(asyncio.run(execute(live=parser.parse_args().live)))

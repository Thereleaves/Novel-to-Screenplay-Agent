"""Reviewed block permutation plus cached prefix, in a new private successor."""
from __future__ import annotations

import argparse
import asyncio
import os
import shutil
from copy import deepcopy

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.narrative_layer_review import PROMPT_VERSION, request_fingerprint
from packages.agent.screenplay_normalization import RawScreenplayScene
from packages.agent.single_scene_execution import execute_single_scene
from packages.agent.state import RunLifecycleStatus
from packages.domain import Phase, StoryStructure
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.run_holdout_generation import DEST as PARENT
from scripts.run_holdout_generation import preflight as original_preflight
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import (
    DIRECTORY,
    ROOT,
    FinalBudget,
    FinalProvider,
    InputRecordedProvider,
    read,
    sha,
)

DEST = ROOT / 'data/real_acceptance/direct-generation-screenplay-order-successor-20261204'
PARENT_MANIFEST = '52738b6bf4a81539ba5537dfdbdebb212281add3f7da0da38584d83dbd856973'
RAW_SHA = '1e8422caa03a87c4926748aa02544298c1db12c228f118e054b3363d03135c2a'
INPUT_SHA = '363376276a66d2fb992b278ddae4e58b3c64d9010f6e724bd605f1c4efdf172e'
ORDER = [0, 1, 3, 2, 5, 4, 6, 8, 7, 9, 10, 11, 12, 13, 14, 15, 16, 18, 17, 19, 20, 21]


def reorder(raw):
    blocks = raw['blocks']
    if len(blocks) != len(ORDER) or sorted(ORDER) != list(range(len(blocks))):
        raise ValueError('REVIEWED_BLOCK_SCOPE_CHANGED')
    # Explicit pairs were read against source paragraphs 86, 87, 88, 96.
    for action, dialogue, paragraph in ((2, 3, 86), (4, 5, 87), (7, 8, 88), (17, 18, 96)):
        sid = f'src:chapter_experiment_txt_3278f42c:0:{paragraph}'
        if (blocks[action]['block_type'] != 'ACTION' or blocks[dialogue]['block_type'] != 'DIALOGUE'
                or blocks[action]['source_span_ids'] != [sid] or blocks[dialogue]['source_span_ids'] != [sid]):
            raise ValueError('REVIEWED_SPEECH_CUE_PAIR_CHANGED')
    result = {**deepcopy(raw), 'blocks': [deepcopy(blocks[i]) for i in ORDER]}
    if sorted(map(fingerprint, blocks)) != sorted(map(fingerprint, result['blocks'])):
        raise ValueError('REORDER_CHANGED_BLOCK_CONTENT')
    return result


class SuccessorProvider(InputRecordedProvider):
    def __init__(self, provider, directory, requests):
        super().__init__(provider, directory, 'generation-successor')
        self.expected_requests = tuple(requests)

    async def generate_json(self, **kwargs):
        if (kwargs.get('stage') != 'ADAPT_SCENE' or kwargs.get('prompt_version') != PROMPT_VERSION
                or self.calls >= len(self.expected_requests)
                or request_fingerprint(kwargs['messages']) != self.expected_requests[self.calls]):
            raise ValueError('SUCCESSOR_GENERATION_REQUEST_CHANGED')
        print(f'ADAPT successor {self.calls + 26}/32', flush=True)
        return await super().generate_json(**kwargs)


async def preflight():
    _, reviews, report, _, _ = original_preflight()
    if (sha(PARENT / 'manifest.json') != PARENT_MANIFEST
            or sha(PARENT / 'structured-generation-026.json') != RAW_SHA
            or sha(PARENT / 'input-026.json') != INPUT_SHA):
        raise ValueError('GENERATION_PARENT_CHANGED')
    parents = read(PARENT / 'manifest.json')
    if any(sha(PARENT / n) != h for n, h in parents.items()):
        raise ValueError('GENERATION_PARENT_MANIFEST_MISMATCH')
    # Cached scenes may only be reused under unchanged executable packages.
    implementation = read(PARENT / 'start.json')['implementation_sha256']
    if any(sha(ROOT / n) != h for n, h in implementation.items()):
        raise ValueError('PARENT_GENERATION_IMPLEMENTATION_CHANGED')
    run = ChapterAnalysisSession.from_checkpoint(read(PARENT / 'checkpoint.json'))
    result = run.generation_result()
    if (result['outcome'] != 'FAILED' or result['failed_scene_id'] != 'scene:holdout-zhufu:0026'
            or result['error_code'] != 'SINGLE_SCENE_VERIFY_FAILED'
            or len(result['verified_scene_ids']) != 25):
        raise ValueError('EXPECTED_ORDER_FAILURE_REQUIRED')
    raw = read(PARENT / 'structured-generation-026.json')['response']
    revised = reorder(raw)
    source_scene = next(s for s in run._accepted.scenes if s.id == result['failed_scene_id'])
    spans = [s for s in run._spans if s.id in source_scene.source_span_ids]
    story = StoryStructure(characters=run._accepted.characters, scenes=[source_scene],
        dialogues=[d for d in run._accepted.dialogues if d.scene_id == source_scene.id])
    binding = run.checkpoint()['payload']['generation']['binding']

    class Replay:
        async def generate_json(self, **kwargs):
            if request_fingerprint(kwargs['messages']) != report['scenes'][25]['request_sha256']:
                raise ValueError('OFFLINE_REVIEW_REQUEST_CHANGED')
            return RawScreenplayScene.model_validate(revised)

    checked = await execute_single_scene(Replay(), story, spans,
        state=run._state.model_copy(update={'phase': Phase.ADAPT, 'lifecycle_status': RunLifecycleStatus.RUNNING,
            'structure_artifact_id': binding['structure_artifact_id']}),
        structure_artifact_id=binding['structure_artifact_id'], scene_id=source_scene.id,
        target_format='stage', narrative_review=reviews[source_scene.id], allow_quote_repair=False)
    if checked.outcome != 'READY_TO_PUBLISH':
        raise ValueError('REORDER_OFFLINE_VERIFY_FAILED')
    return run, reviews, report, revised, checked, parents


async def execute(*, live=False):
    run, reviews, inputs, revised, checked, parents = await preflight()
    budget = FinalBudget(DIRECTORY / 'budget.sqlite')
    before = budget.status()
    if before['new_attempts'] != before['settled_attempts']:
        raise ValueError('UNSETTLED_REQUEST_REQUIRES_INVESTIGATION')
    if not live:
        return {'status': 'OFFLINE_REORDER_VERIFIED', 'reusable_prefix': 25,
                'offline_scene_replay': 1, 'maximum_new_requests': 6, 'budget': before}
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
    key = os.environ.get('DEEPSEEK_API_KEY')
    if not key:
        raise ValueError('API_KEY_MISSING')
    DEST.mkdir(mode=0o700, exist_ok=False)
    write(DEST / 'start.json', {'parent_manifest_sha256': PARENT_MANIFEST, 'parent_files_sha256': parents,
        'budget_before': before, 'maximum_new_requests': 6, 'reusable_prefix': 25,
        'automatic_retry': False, 'runner_sha256': sha(ROOT / 'scripts/recover_holdout_generation_order.py')})
    for name in ('chapters.sqlite', 'input-026.json', 'structured-generation-026.json'):
        shutil.copyfile(PARENT / name, DEST / name)
        (DEST / name).chmod(0o600)
    write(DEST / 'offline-validation.json', checked.model_dump(mode='json'))
    write(DEST / 'reviewed-generation-order.json', {'reviewer': 'AGENT',
        'reason': '原86、87、88、96段台词在说话提示之前；仅交换四对块以恢复原文顺序。正文、台词、人物、证据和全部块均保留。',
        'capture': 'structured-generation-026.json', 'capture_sha256': RAW_SHA,
        'input': 'input-026.json', 'request_sha256': fingerprint(read(PARENT / 'input-026.json')),
        'order': ORDER, 'response': revised, 'human_signoff': False})
    store = ChapterCheckpointStore(DEST / 'chapters.sqlite')
    state = run.snapshot()
    saved, revision = store.load(project_id=state['project_id'], run_id=state['run_id'],
        expected_source_sha256=state['source_sha256'])
    if saved.checkpoint() != run.checkpoint():
        raise ValueError('SUCCESSOR_COPY_CHANGED')
    provider = SuccessorProvider(FinalProvider(budget, key, capture_prefix=DEST / 'http'), DEST,
                                 [r['request_sha256'] for r in inputs['scenes'][25:]])
    try:
        response = await ChapterRuntime(store).execute(project_id=state['project_id'], run_id=state['run_id'],
            source_sha256=state['source_sha256'], expected_revision=revision,
            request_id='generation-source-order-successor', action='generate', provider=provider,
            arguments={'target_format': 'stage', 'narrative_reviews': reviews, 'retry': True})
        saved, revision = store.load(project_id=state['project_id'], run_id=state['run_id'],
            expected_source_sha256=state['source_sha256'])
        write(DEST / 'result.json', response)
        write(DEST / 'checkpoint.json', saved.checkpoint())
        write(DEST / 'snapshot.json', saved.snapshot())
        result = saved.generation_result()
        write(DEST / 'generation.json', result)
        progress = store.scene_progress(saved, expected_revision=revision, profile=provider.scene_resume_identity())
        if any(sha(PARENT / n) != h for n, h in parents.items()):
            raise ValueError('PARENT_CHANGED_DURING_SUCCESSOR')
        after = budget.status()
        report = {'outcome': result['outcome'], 'model_requests': after['new_attempts'] - before['new_attempts'],
            'verified_scene_count': progress['cached_scene_count'], 'scene_count': 32,
            'failed_scene_id': result['failed_scene_id'], 'error_code': result['error_code'],
            'budget_after': after, 'full_candidate_generated': result['outcome'] == 'READY_CANDIDATE',
            'published': False, 'content_acceptance': 'NOT_PERFORMED', 'human_signoff': False}
        write(DEST / 'report.json', report)
        write(DEST / 'STOP.json', {'reason': result['outcome'], 'automatic_continuation': False})
        write(DEST / 'manifest.json', {p.name: sha(p) for p in DEST.iterdir() if p.is_file()})
        return report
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

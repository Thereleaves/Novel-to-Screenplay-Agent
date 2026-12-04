"""Review second-unit source partitions, then optionally attribute once; never accept."""
from __future__ import annotations

import argparse
import asyncio
import os

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.chapter_runtime import ChapterRuntime
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.run_direct_generation_holdout import PROJECT, RUN, FirstResponseRecorder
from scripts.run_holdout_second_unit import DEST as PARENT
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import DIRECTORY, ROOT, FinalBudget, FinalProvider, read, sha

DEST = ROOT / 'data/real_acceptance/direct-generation-unit1-attribution-20261203'
PINS = {'chapters.sqlite': 'a8e2a785ddba80fcec9b30f1ad25ab7c7727b0fea11cc6a8153588f6e8fd7a14',
        'snapshot.json': '11ffab6c140ebb6d9047b8a9b7ded73a5dcedac3c7ad00d4b7af1d5007175829'}
PLAN = [
    (16, 16, ['我'], '书房', '过夜后的不安与明天出城意图，不将福兴楼意图变成已发生事件。'),
    (17, 18, ['我', '四叔'], None, '傍晚听见四叔高声说话，祥林嫂只是被谈论者。'),
    (19, 28, ['我', '短工'], None, '晚饭前冲茶和问答；死亡时间与原因保留短工的表述和不确定性。'),
    (29, 29, ['我', '四叔'], None, '晚饭与未说出口的想法，不能让被谈论的祥林嫂出现在场。'),
    (30, 31, ['我'], None, '夜里独坐思索，末段为往事回忆的过渡，不新增现场人物。'),
    (32, 34, ['祥林嫂', '卫老婆子', '四叔', '四婶'], '四叔家里',
     '冬初至年底的往事概述，不作为一个连续时刻；叙述者我无明确在场依据，婆婆小叔子只是提及。'),
    (35, 37, ['祥林嫂', '四叔', '四婶'], None,
     '新年后的传闻与推测，保留很像、恐怕；原文随后证实逃出，不提前把堂伯身份当成确定。'),
    (38, 38, ['卫老婆子', '祥林嫂的婆婆'], None,
     '此后大约十几天的来访；保留大约，祥林嫂只是婆婆要求叫回的儿媳，不推定她在场。'),
]


class AttributionOnly(FirstResponseRecorder):
    async def generate_json(self, **kwargs):
        if kwargs.get('stage') != 'ATTRIBUTE_DIALOGUE' or self.calls >= len(PLAN):
            raise ValueError('UNIT1_ATTRIBUTION_SCOPE_OR_LIMIT')
        return await super().generate_json(**kwargs)


def build_parts(spans):
    by_index = {s.paragraph_index: s for s in spans}
    if list(by_index) != list(range(16, 39)):
        raise ValueError('UNIT1_SOURCE_SCOPE_CHANGED')
    parts = []
    for start, end, names, location, reason in PLAN:
        local = [by_index[i] for i in range(start, end + 1)]
        cast, evidence = [], {local[0].id: local[0]}
        for name in names:
            matches = [s for s in local if name in s.normalized_text]
            antecedents = []
            if not matches:
                antecedents = [s for s in spans if s.paragraph_index < start and name in s.normalized_text][-1:]
                if not antecedents:
                    raise ValueError('CAST_SOURCE_REQUIRED')
                matches = local[:1]
            evidence[matches[0].id] = matches[0]
            cast.append({'name': name, 'citations': [{'span_id': matches[0].id, 'quote': matches[0].normalized_text}],
                'antecedent_citations': [{'span_id': s.id, 'quote': s.normalized_text} for s in antecedents],
                'reason': '按原段显式参与或连续代词指代审阅，不以谈及人物替代现场cast。'})
        parts.append({'start_span_id': local[0].id, 'end_span_id': local[-1].id,
            'summary': ''.join(s.normalized_text for s in local), 'location': location, 'cast': cast,
            'citations': [{'span_id': s.id, 'quote': s.normalized_text} for s in evidence.values()],
            'boundary_reason': reason})
    return parts


def prepare():
    if any(sha(PARENT / name) != value for name, value in PINS.items()):
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    original = read(PARENT / 'snapshot.json')
    run, _ = ChapterCheckpointStore(PARENT / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=original['source_sha256'])
    if run.snapshot() != original:
        raise ValueError('PARENT_SNAPSHOT_CHANGED')
    spans = run._current_source()[0]
    decision = {'scene_index': 0, 'end_scene_index': 1, 'parts': build_parts(spans),
        'reviewer': 'AGENT', 'reason': '按原段区分当前时序与往事，纠正被谈论人物混入现场及限定词丢失，全部原文范围保持。'}
    run.review_scene_partition(expected_fingerprint=run.snapshot()['fingerprint'], decision=decision)
    run = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    after = run.snapshot()
    if after['accepted_structure'] != original['accepted_structure']:
        raise ValueError('ACCEPTED_PREFIX_CHANGED')
    risks = after['structure_source_checks']['current']['report']['risks']
    if (len(risks) == 1 and risks[0]['code'] == 'CAST_LITERAL_ANCHOR_MISSING'
            and risks[0]['scene_index'] == 6 and risks[0]['candidate_value'] == '祥林嫂'):
        # Explicit antecedent review: this is not a lexical false-positive waiver
        # for arbitrary missing cast. Bind both the named subject and continuation.
        selected = [s for s in spans if s.paragraph_index in (32, 35)]
        review = {'context_sha256': after['structure_source_checks']['current']['context_sha256'],
            'decisions': [{'risk_id': risks[0]['id'], 'action': 'KEEP_WITH_SOURCE', 'reviewer': 'AGENT',
                'reason': '第32段明确引入祥林嫂，后续做工叙述连续；第35段她淘米回来、四婶询问与四叔评论承接同一人物，非新增在场推断。',
                'citations': [{'span_id': s.id, 'start': 0, 'end': len(s.normalized_text),
                               'quote': s.normalized_text} for s in selected]}]}
        run.review_source_checks(expected_fingerprint=run.snapshot()['fingerprint'], review=review)
        run = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
        risks = []
    if risks:
        raise ValueError('SOURCE_REVIEW_STILL_REQUIRED:' + ','.join(r['code'] for r in risks))
    return run, decision


async def execute(*, live=False):
    parent_hashes = {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}
    run, decision = prepare()
    budget = FinalBudget(DIRECTORY / 'budget.sqlite')
    before = budget.status()
    if before['new_attempts'] != before['settled_attempts']:
        raise ValueError('UNSETTLED_REQUEST_REQUIRES_INVESTIGATION')
    if not live:
        return {'status': 'OFFLINE_PARTITION_REPLAY_PASSED', 'scenes': len(PLAN), 'budget': before,
                'source_risks': 0, 'semantic_fidelity_certified': False}
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
    key = os.environ.get('DEEPSEEK_API_KEY')
    if not key:
        raise ValueError('API_KEY_MISSING')
    DEST.mkdir(mode=0o700, exist_ok=False)
    write(DEST / 'start.json', {'parent_evidence_sha256': parent_hashes, 'decision': decision,
        'budget_before': before, 'maximum_requests': len(PLAN), 'automatic_retry': False,
        'implementation_sha256': {p.relative_to(ROOT).as_posix(): sha(p)
                                  for p in sorted((ROOT / 'packages').rglob('*.py'))},
        'runner_sha256': sha(ROOT / 'scripts/advance_holdout_second_unit.py')})
    provider = AttributionOnly(FinalProvider(budget, key, capture_prefix=DEST / 'http'), DEST, 'unit1')
    try:
        store = ChapterCheckpointStore(DEST / 'chapters.sqlite')
        revision = store.save(run, expected_revision=0, request_id='source-partition-review')
        result = await ChapterRuntime(store).execute(project_id=PROJECT, run_id=RUN,
            source_sha256=run.snapshot()['source_sha256'], expected_revision=revision,
            request_id='unit1-attribution', action='continue', provider=provider)
        write(DEST / 'result.json', result)
        saved, _ = store.load(project_id=PROJECT, run_id=RUN,
                             expected_source_sha256=run.snapshot()['source_sha256'])
        snapshot = saved.snapshot()
        write(DEST / 'snapshot.json', snapshot)
        if (snapshot['accepted_structure'] != run.snapshot()['accepted_structure'] or
                parent_hashes != {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}):
            raise ValueError('PARENT_OR_ACCEPTED_PREFIX_CHANGED')
        pending = (snapshot.get('candidate') or {}).get('pending_review_ids', [])
        report = {'outcome': 'ATTRIBUTION_FAILED' if result['status'] != 'SUCCEEDED' else
                  ('BLOCKED_REVIEW' if pending else 'ATTRIBUTION_ONLY'), 'model_requests': provider.calls,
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
    print(asyncio.run(execute(live=parser.parse_args().live)))

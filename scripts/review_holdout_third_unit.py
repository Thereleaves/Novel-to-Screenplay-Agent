"""Offline source-bound repartition of unit 3; no attribution or acceptance."""
from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.replay_holdout_third_unit import DEST as PARENT
from scripts.run_direct_generation_holdout import PROJECT, RUN
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import ROOT, read, sha

DEST = ROOT / 'data/real_acceptance/direct-generation-unit2-partitioned-20261203'
PINS = {'chapters.sqlite': 'be35fcea071a43450660e38e52f3f70b0e70748f9d13d48f49dd4676a9d1ac42',
        'snapshot.json': '6c6eaacf4e8ac666212c56d5b793d416d43d52522e3b7e2cb2bdba335d1129a7'}
PLAN = [
    (39, 39, ['四叔', '婆婆'], None, '正午结算工钱及婆婆离开；祥林嫂只是交接事项中的被谈论者。'),
    (40, 43, ['四婶', '四叔'], None,
     '发现未归、寻找和听闻报告；第42段绑架为目击者转述，非当前亲见现场，需生成分层。'),
    (44, 44, ['四婶', '阿牛'], None, '当天煮中饭；原文明确他们的儿子阿牛烧火。'),
    (45, 50, ['卫老婆子', '四叔', '四婶'], None, '午饭后质问与赔罪；末句为叙事收束，不增加现场事件。'),
    (51, 51, ['四婶'], None, '一段时期内反复自言自语及第二年新正前的背景概述，非单次现场发言。'),
    (52, 62, ['卫老婆子', '四婶'], None,
     '新正将尽拜年问答；再嫁、婚礼及生子均为对话转述，不把祥林嫂、婆婆或贺老六加入问答现场。'),
    (63, 63, ['祥林嫂', '卫老婆子', '四婶'], '四叔家的堂前',
     '随后某年秋季再次来访；保留大约又过两个新年的不确定时间，不补写下一单元发言。'),
]


def build_parts(spans):
    by_index = {s.paragraph_index: s for s in spans}
    if list(by_index) != list(range(39, 64)):
        raise ValueError('UNIT2_SOURCE_SCOPE_CHANGED')
    parts = []
    for start, end, names, location, reason in PLAN:
        local = [by_index[i] for i in range(start, end + 1)]
        cast, evidence = [], {local[0].id: local[0]}
        for name in names:
            # The existing raw structure explicitly owns 四嫂 as 四婶's alias;
            # retain the source spelling, never rewrite the frozen paragraph.
            labels = [name, '四嫂'] if name == '四婶' else [name]
            matches = [s for s in local if any(label in s.normalized_text for label in labels)]
            if not matches:
                raise ValueError('CAST_SOURCE_REQUIRED')
            span = matches[0]
            evidence[span.id] = span
            cast.append({'name': name, 'citations': [{'span_id': span.id, 'quote': span.normalized_text}],
                         'reason': '依据原段当前参与者或明确惯常叙述主体，不把谈论对象视为现场演员。'})
        parts.append({'start_span_id': local[0].id, 'end_span_id': local[-1].id,
            'summary': ''.join(s.normalized_text for s in local), 'location': location, 'cast': cast,
            'citations': [{'span_id': s.id, 'quote': s.normalized_text} for s in evidence.values()],
            'boundary_reason': reason})
    return parts


def prepare():
    if any(sha(PARENT / name) != value for name, value in PINS.items()):
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    before = read(PARENT / 'snapshot.json')
    run, _ = ChapterCheckpointStore(PARENT / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=before['source_sha256'])
    if run.snapshot() != before or before['analysis_units']['accepted_units'] != 2:
        raise ValueError('PARENT_SNAPSHOT_CHANGED')
    decision = {'scene_index': 0, 'end_scene_index': 3, 'parts': build_parts(run._current_source()[0]),
        'reviewer': 'AGENT', 'reason': '保持25段逐字覆盖及原顺序，拆开当前动作、长期背景和拜年转述，未放行生成。'}
    run.review_scene_partition(expected_fingerprint=before['fingerprint'], decision=decision)
    run = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    after = run.snapshot()
    if (after['accepted_structure'] != before['accepted_structure']
            or after['structure_source_reviews'] != before['structure_source_reviews']):
        raise ValueError('ACCEPTED_PREFIX_CHANGED')
    return run, decision


def execute():
    parents = {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}
    run, decision = prepare()
    snapshot = run.snapshot()
    DEST.mkdir(mode=0o700, exist_ok=False)
    write(DEST / 'decision.json', decision)
    write(DEST / 'provenance.json', {'parent_sha256': parents,
        'runner_sha256': sha(ROOT / 'scripts/review_holdout_third_unit.py'), 'model_requests': 0})
    store = ChapterCheckpointStore(DEST / 'chapters.sqlite')
    store.save(run, expected_revision=0, request_id='third-unit-source-partition')
    loaded, _ = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=snapshot['source_sha256'])
    if loaded.snapshot() != snapshot or parents != {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}:
        raise ValueError('REPLAY_OR_PARENT_CHANGED')
    write(DEST / 'snapshot.json', snapshot)
    report = {'outcome': 'NARRATIVE_REVIEW_REQUIRED', 'model_requests': 0, 'accepted_units': 2,
        'source_risks': snapshot['structure_source_checks']['current']['report']['risks'],
        'semantic_fidelity_certified': False, 'full_text_generated': False, 'published': False}
    write(DEST / 'report.json', report)
    write(DEST / 'STOP.json', {'reason': report['outcome'], 'automatic_continuation': False})
    return {'outcome': report['outcome'], 'source_risk_count': len(report['source_risks']), 'scenes': len(PLAN)}


if __name__ == '__main__':
    print(execute())

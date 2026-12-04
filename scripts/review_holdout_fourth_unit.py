"""Explicit editorial successor of raw unit-4 structure, preserving original capture."""
import asyncio

from packages.agent.structure_normalization import RawStoryStructure
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.accept_holdout_third_unit import DEST as ACCEPTED
from scripts.replay_holdout_third_unit import ReviewedReplay
from scripts.run_direct_generation_holdout import PROJECT, RUN
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import ROOT, read, sha

PARENT = ROOT / 'data/real_acceptance/direct-generation-unit3-structure-20261204'
DEST = ROOT / 'data/real_acceptance/direct-generation-unit3-reviewed-20261204'
PINS = {'input-001.json': 'd557762aa6f3fe9cd33adea6d3f4a952c185f31c05850868378b3e1846931f2a',
        'structured-unit3-001.json': '3b1d35b25e73258ea518cae0870549c184058574a5dee5fc18e0ce708dbe82c0'}
PLAN = [(64, 67, ['卫老婆子', '祥林嫂', '四婶'], '承接上一单元63的卫老婆子说话提示，回到主家；夫死失子为转述。'),
    (68, 68, ['祥林嫂', '四叔', '四婶'], '上工两三天的背景概述及四叔间接告诫，非逐字台词。'),
    (69, 73, ['祥林嫂', '四婶'], '祭祀现场两次阻止，保持两句不同台词。'),
    (74, 79, ['祥林嫂', '大家'], '日常反复讲述及群众从同情到厌烦；不固定为一次现场。'),
    (80, 83, ['祥林嫂', '大家'], '借孩子引话与众人反问的惯常情景，阿毛不在场。')]


def revise(raw, spans):
    if [s.paragraph_index for s in spans] != list(range(64, 84)):
        raise ValueError('UNIT3_SOURCE_CHANGED')
    if [u.mention for u in raw.unresolved] != ['四婢', '他们（问阿毛年龄的镇上人）']:
        raise ValueError('UNIT3_ISSUES_CHANGED')
    if any('四婢' in s.normalized_text for s in spans):
        raise ValueError('UNEXPECTED_LOCAL_MENTION')
    value = raw.model_dump(mode='json')
    for c in value['characters']:
        if c['mention'] == '四婶': c['aliases'] = [a for a in c['aliases'] if a != '四婢']
    value['characters'].append({'mention': '大家', 'aliases': [], 'role_type': '未具名镇民群体，非同一个人',
        'traits': [], 'confidence': 0.8, 'evidence_span_ids': [spans[10].id, spans[18].id]})
    value['unresolved'] = []
    by_index = {s.paragraph_index: s for s in spans}
    value['scenes'] = []
    for start, end, cast, reason in PLAN:
        local = [by_index[i] for i in range(start, end + 1)]
        value['scenes'].append({'start_span_id': local[0].id, 'end_span_id': local[-1].id,
            'location': None, 'time_of_day': 'UNKNOWN', 'cast_mentions': cast,
            'summary': ''.join(s.normalized_text for s in local), 'beats': [],
            'boundary_reason': reason, 'confidence': 0.72, 'evidence_span_ids': [s.id for s in local]})
    return RawStoryStructure.model_validate(value)


async def execute():
    if any(sha(PARENT / n) != h for n, h in PINS.items()): raise ValueError('PARENT_CHANGED')
    hashes = {str(p): sha(p) for folder in (PARENT, ACCEPTED) for p in folder.iterdir() if p.is_file()}
    expected = read(ACCEPTED / 'snapshot.json')
    run, _ = ChapterCheckpointStore(ACCEPTED / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=expected['source_sha256'])
    if run.snapshot() != expected or expected['analysis_units']['accepted_units'] != 3:
        raise ValueError('ACCEPTED_PREFIX_CHANGED')
    raw = RawStoryStructure.model_validate(read(PARENT / 'structured-unit3-001.json')['response'])
    reviewed = revise(raw, run._current_source()[0])
    await run.analyze_next(ReviewedReplay(reviewed, read(PARENT / 'input-001.json')))
    after = run.snapshot()
    if after['accepted_structure'] != expected['accepted_structure']:
        raise ValueError('PREFIX_CHANGED')
    if any(sha(ROOT / p) != h for p, h in hashes.items()): raise ValueError('EVIDENCE_CHANGED')
    DEST.mkdir(mode=0o700, exist_ok=False)
    write(DEST / 'explicit-review.json', {'reviewer': 'AGENT', 'original_raw': raw.model_dump(mode='json'),
        'reviewed_raw': reviewed.model_dump(mode='json'), 'parent_sha256': hashes,
        'reason': '64承接前63卫老婆子原文提示；本单元无四婢，72明确四婶；74/79/82群众是未具名群体而非需虚构姓名，原错误issues保存在original_raw。',
        'model_requests': 0, 'semantic_fidelity_certified': False})
    store = ChapterCheckpointStore(DEST / 'chapters.sqlite')
    store.save(run, expected_revision=0, request_id='explicit-unit3-editorial-review')
    restored, _ = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=expected['source_sha256'])
    if restored.snapshot() != after: raise ValueError('REOPEN_MISMATCH')
    write(DEST / 'snapshot.json', after)
    report = {'outcome': 'EXPLICIT_STRUCTURE_REVIEW', 'model_requests': 0,
        'source_risks': after['structure_source_checks']['current']['report']['risks'],
        'pending': after['candidate']['pending_review_ids'], 'full_text_generated': False}
    write(DEST / 'report.json', report)
    return report


if __name__ == '__main__': print(asyncio.run(execute()))

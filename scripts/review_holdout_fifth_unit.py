"""Explicit final-unit editorial structure successor, not fresh model output."""
import asyncio

from packages.agent.narrative_layer_review import narrative_context_fingerprint
from packages.agent.structure_normalization import RawStoryStructure
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.accept_holdout_fourth_unit import DEST as ACCEPTED
from scripts.replay_holdout_third_unit import ReviewedReplay
from scripts.run_direct_generation_holdout import PROJECT, RUN
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import ROOT, read, sha

PARENT = ROOT / 'data/real_acceptance/direct-generation-unit4-structure-20261204'
DEST = ROOT / 'data/real_acceptance/direct-generation-unit4-reviewed-20261204'
PINS = {'input-001.json': '34efde875e007028a47c3640e839cebd904cbc85d1d842b5646f02577abe3ab7',
        'structured-unit4-001.json': '0248873a844bdce20d079c0521c6aab1ad7f2f09a69f63eb8c6c8d7058c285d2'}
PLAN = [(84, 84, ['祥林嫂', '人们'], None, '承接前单元群众反问后的反应，不新增台词。'),
    (85, 98, ['祥林嫂', '柳妈'], '四叔家里', '腊月忙年，柳妈与祥林嫂对话；阴司恐吓是柳妈所说，不是现场事实。'),
    (99, 101, ['祥林嫂', '人们'], None, '当时沉默、第二日求捐与后来众人嘲笑为多层叙事；庙祝无直接引语。'),
    (102, 102, ['祥林嫂', '四婶'], None, '整日沉默、近一年后支薪及返家报告，不改间接转述为逐字台词。'),
    (103, 104, ['祥林嫂', '四婶', '阿牛'], '堂屋中央', '冬至祭祖：四婶和阿牛抬桌；祥林嫂取杯筷被制止。'),
    (105, 106, ['祥林嫂', '四叔', '四婶'], None, '现场缩手、次日精神变化、不半年白头与四婶有时说话，不能压为一个时刻。'),
    (107, 107, [], None, '离开主家后路径为叙述者不确定推测，不把我、卫老婆子加入未见证的往事现场。'),
    (108, 108, ['我'], None, '回到我被祝福爆竹惊醒的当下；天地圣众属只觉得的想象，不呈现为现场事实。')]


def time_layers(scene, spans):
    paragraphs = []
    for s in spans:
        text = s.normalized_text
        if s.paragraph_index == 99:
            cuts = [0, text.index('第二天'), text.index('她久已'), len(text)]
            layers = ['CURRENT_EVENT', 'REPORTED_EVENT', 'BACKGROUND']
            anchors = [None, '第二天早上起来的时候', None]
        elif s.paragraph_index == 105:
            cuts = [0, text.index('这一回她的变化'), text.index('不半年'), len(text)]
            layers = ['CURRENT_EVENT', 'BACKGROUND', 'BACKGROUND']
            anchors = [None, '第二天', '不半年']
        else:
            cuts, layers, anchors = [0, len(text)], ['BACKGROUND'], [None]
        fragments = []
        for start, end, layer, anchor in zip(cuts[:-1], cuts[1:], layers, anchors, strict=True):
            part = {'start': start, 'end': end, 'quote': text[start:end], 'layer': layer}
            if anchor:
                at = text.index(anchor, start, end)
                part['time_anchor'] = {'start': at, 'end': at + len(anchor), 'quote': anchor}
            fragments.append(part)
        paragraphs.append({'span_id': s.id, 'fragments': fragments})
    return {'context_fingerprint': narrative_context_fingerprint(scene, spans),
        'paragraphs': paragraphs, 'reviewer': 'AGENT',
        'reason': '按原段偏移保留当时、次日和后续习惯/变化层次；不把反复嘲笑或精神变化压为单次现场，也不增造口播。'}


def review_source(session):
    spans = {s.paragraph_index: s for s in session._spans}
    story = session._candidate.structure_core.structure
    if session._candidate.pending_review_ids != ['char:holdout-zhufu:0005']:
        raise ValueError('UNIT4_PENDING_CHANGED')
    char = next(c for c in story.characters if c.id == 'char:holdout-zhufu:0005')
    if char.canonical_name != '阿牛' or '和阿牛将桌子抬到堂屋中央' not in spans[103].normalized_text:
        raise ValueError('ANIU_EVIDENCE_CHANGED')
    session.review_structure(expected_fingerprint=session.snapshot()['fingerprint'], review_id=char.id)
    context = session.snapshot()['structure_source_checks']['current']
    risks = context['report']['risks']
    expected = [('CAST_LITERAL_ANCHOR_MISSING', 0), ('SCENE_DAY_TRANSITION_REVIEW', 2),
        ('CAST_ONLY_IN_QUOTES', 2), ('CAST_LITERAL_ANCHOR_MISSING', 3), ('CAST_ONLY_IN_QUOTES', 4),
        ('SCENE_DAY_TRANSITION_REVIEW', 5), ('CAST_ONLY_IN_QUOTES', 5)]
    if [(r['code'], r['scene_index']) for r in risks] != expected:
        raise ValueError('UNIT4_SOURCE_RISKS_CHANGED')
    decisions = []
    for risk in risks:
        decision = {'risk_id': risk['id'], 'action': 'KEEP_WITH_SOURCE', 'reviewer': 'AGENT'}
        if risk['code'] == 'SCENE_DAY_TRANSITION_REVIEW':
            scene = story.scenes[risk['scene_index']]
            decision.update(reason='保留来源全文及跨日层次，后续生成必须携带逐字时间分片条件，不能把次日事件放在当前现场。',
                citations=[{'span_id': s.id, 'start': 0, 'end': len(s.normalized_text),
                            'quote': s.normalized_text} for s in spans.values()
                           if s.id in {c['span_id'] for c in risk['citations']}],
                required_narrative_review=time_layers(scene,
                    [s for s in session._current_source()[0] if s.id in scene.source_span_ids]))
        else:
            indexes = {0: [83, 84], 2: [98, 99, 100], 3: [100, 102],
                       4: [102, 103, 104], 5: [104, 105, 106]}[risk['scene_index']]
            decision.update(reason='原文当面称呼祥林嫂及连续她指代同一人物，保留在场/参与者而非仅被谈及；没有据此新增个人身份或台词。',
                citations=[{'span_id': spans[i].id, 'start': 0, 'end': len(spans[i].normalized_text),
                            'quote': spans[i].normalized_text} for i in indexes])
        decisions.append(decision)
    session.review_source_checks(expected_fingerprint=session.snapshot()['fingerprint'],
        review={'context_sha256': context['context_sha256'], 'decisions': decisions})


def revise(raw, spans):
    if [s.paragraph_index for s in spans] != list(range(84, 109)):
        raise ValueError('UNIT4_SOURCE_CHANGED')
    if [u.mention for u in raw.unresolved] != ['阿牛']:
        raise ValueError('UNIT4_ISSUE_CHANGED')
    value = raw.model_dump(mode='json')
    value['unresolved'] = []
    value['characters'].append({'mention': '人们', 'aliases': [], 'role_type': '未具名镇民群体，非同一个人',
        'traits': [], 'confidence': 0.8, 'evidence_span_ids': [spans[0].id, spans[15].id]})
    by_index = {s.paragraph_index: s for s in spans}
    value['scenes'] = []
    for start, end, cast, location, reason in PLAN:
        local = [by_index[i] for i in range(start, end + 1)]
        value['scenes'].append({'start_span_id': local[0].id, 'end_span_id': local[-1].id,
            'location': location, 'time_of_day': 'UNKNOWN', 'cast_mentions': cast,
            'summary': ''.join(s.normalized_text for s in local), 'beats': [],
            'boundary_reason': reason, 'confidence': 0.72, 'evidence_span_ids': [s.id for s in local]})
    return RawStoryStructure.model_validate(value)


async def execute():
    if any(sha(PARENT / n) != h for n, h in PINS.items()):
        raise ValueError('PARENT_CHANGED')
    hashes = {str(p): sha(p) for folder in (PARENT, ACCEPTED) for p in folder.iterdir() if p.is_file()}
    expected = read(ACCEPTED / 'snapshot.json')
    run, _ = ChapterCheckpointStore(ACCEPTED / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=expected['source_sha256'])
    if run.snapshot() != expected or expected['analysis_units']['accepted_units'] != 4:
        raise ValueError('ACCEPTED_PREFIX_CHANGED')
    earlier = next(s for s in run._spans if s.paragraph_index == 44)
    if '他们的儿子阿牛烧火' not in earlier.normalized_text:
        raise ValueError('EARLIER_IDENTITY_EVIDENCE_CHANGED')
    raw = RawStoryStructure.model_validate(read(PARENT / 'structured-unit4-001.json')['response'])
    reviewed = revise(raw, run._current_source()[0])
    await run.analyze_next(ReviewedReplay(reviewed, read(PARENT / 'input-001.json')))
    after = run.snapshot()
    if after['accepted_structure'] != expected['accepted_structure']:
        raise ValueError('PREFIX_CHANGED')
    if any(sha(ROOT / p) != h for p, h in hashes.items()):
        raise ValueError('EVIDENCE_CHANGED')
    DEST.mkdir(mode=0o700, exist_ok=False)
    write(DEST / 'explicit-review.json', {'reviewer': 'AGENT', 'original_raw': raw.model_dump(mode='json'),
        'reviewed_raw': reviewed.model_dump(mode='json'), 'parent_sha256': hashes,
        'identity_evidence': [earlier.model_dump(mode='json'), run._spans[103].model_dump(mode='json')],
        'reason': '阿牛承接44段主家之子及103同一家冬至帮工；低置信度保留待确认。100/101不同未具名人以群体记录，不断言同一人。删除模型误写祥林嫂抬桌的beat，原文整段保留。',
        'model_requests': 0, 'semantic_fidelity_certified': False})
    store = ChapterCheckpointStore(DEST / 'chapters.sqlite')
    store.save(run, expected_revision=0, request_id='explicit-unit4-editorial-review')
    restored, _ = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=expected['source_sha256'])
    if restored.checkpoint() != run.checkpoint():
        raise ValueError('REOPEN_MISMATCH')
    write(DEST / 'snapshot.json', after)
    report = {'outcome': 'EXPLICIT_STRUCTURE_REVIEW', 'model_requests': 0,
        'source_risks': after['structure_source_checks']['current']['report']['risks'],
        'pending': after['candidate']['pending_review_ids'], 'full_text_generated': False}
    write(DEST / 'report.json', report)
    return report


if __name__ == '__main__':
    print(asyncio.run(execute()))

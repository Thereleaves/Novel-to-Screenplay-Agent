"""Explicit AGENT reading of frozen Zhufu; not an automatic literary classifier."""
from __future__ import annotations

from copy import deepcopy

from packages.agent.narrative_layer_review import narrative_context_fingerprint
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.accept_holdout_fifth_unit import audit_all
from scripts.prepare_holdout_generation import PARENT, prepare
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import DIRECTORY, ROOT, FinalBudget, read, sha

DEST = ROOT / 'data/real_acceptance/direct-generation-narrative-reviewed-20261204'
PARENT_MANIFEST = '9b0ab1c705617bd7c4ea1864c6d262ba496e8c784309a75947e1cd0d75be064f'

# Every index is an explicit reading decision, never a fallback inferred from
# punctuation, a model confidence score, or an unexamined default layer.
WHOLE = {
    'MEMORY': [3, 4, 5, 6, 7, 9, 10, 11, 12, 36, 39, 40, 41, 43, 44,
               45, 46, 47, 48, 49, 53, 54, 55, 56, 57, 58, 59, 60, 61, 63, 64, 65,
               70, 71, 72, 73, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 103, 104],
    'CURRENT_EVENT': [18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28],
    'BACKGROUND': [15, 33, 34, 37, 50, 51, 62, 67, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83],
    'MEMORY_TRANSITION': [31],  # Encoded below as MEMORY; explicit transition, not extra domain enum.
    'REPORTED_EVENT': [42],
}

# Each marker starts the next contiguous fragment. Markers must be unique in
# that paragraph; offsets/quotes are then verified by the ordinary review API.
PARTS = {
    0: [(None, 'BACKGROUND'), ('灰白色的沉重的晚云', 'CURRENT_EVENT'),
        ('虽说故乡', 'BACKGROUND'), ('一见面是寒暄', 'CURRENT_EVENT'),
        ('但我知道', 'INTENTION'), ('但是，谈话是总不投机的了', 'CURRENT_EVENT')],
    2: [(None, 'INTENTION'), ('那是下午', 'MEMORY')],
    8: [(None, 'MEMORY'), ('对于魂灵的有无', 'BACKGROUND'), ('但在此刻', 'INTENTION')],
    13: [(None, 'MEMORY'), ('这时我已知道', 'INTENTION'), ('“那是，', 'MEMORY')],
    14: [(None, 'MEMORY'), ('自己想', 'INTENTION')],
    16: [(None, 'BACKGROUND'), ('不如走罢', 'INTENTION')],
    17: [(None, 'INTENTION'), ('果然，特别的情形开始了', 'CURRENT_EVENT')],
    29: [(None, 'INTENTION'), ('晚饭摆出来了', 'CURRENT_EVENT'), ('我也还想打听', 'INTENTION'),
         ('便立刻告诉他', 'REPORTED_EVENT'), ('他也不很留', 'CURRENT_EVENT')],
    30: [(None, 'CURRENT_EVENT'), ('想，这百无聊赖', 'INTENTION'), ('我静听著窗外', 'CURRENT_EVENT')],
    32: [(None, 'MEMORY'), ('试工期内', 'BACKGROUND')],
    35: [(None, 'MEMORY'), ('说刚才远远地看见', 'REPORTED_EVENT'), ('四婶很惊疑', 'MEMORY')],
    38: [(None, 'MEMORY'), ('就赔罪', 'REPORTED_EVENT')],
    52: [(None, 'MEMORY'), ('自说因为', 'REPORTED_EVENT'), ('她们问答之间', 'MEMORY')],
    66: [(None, 'MEMORY'), ('她从此又在鲁镇做女工了', 'BACKGROUND')],
    68: [(None, 'BACKGROUND'), ('当她初到的时候', 'MEMORY'), ('只是暗暗地告诫', 'REPORTED_EVENT')],
    69: [(None, 'BACKGROUND'), ('桌子放在堂中央', 'MEMORY')],
    84: [(None, 'INTENTION'), ('她单是一瞥他们', 'BACKGROUND')],
    85: [(None, 'BACKGROUND'), ('四叔家里这回', 'MEMORY'), ('然而柳妈是', 'BACKGROUND'),
         ('祥林嫂除烧火之外', 'MEMORY')],
    102: [(None, 'BACKGROUND'), ('快够一年', 'MEMORY'), ('高兴似的对四婶说', 'REPORTED_EVENT')],
    107: [(None, 'BACKGROUND'), ('他们于是想打发她走了', 'INTENTION'),
          ('但当我还在鲁镇的时候', 'BACKGROUND'), ('看现在的情状', 'INTENTION')],
    108: [(None, 'CURRENT_EVENT'), ('我在这繁响的拥抱中', 'INTENTION')],
}

ANCHORS = {0: ['正在这一夜'], 2: ['那是下午'], 16: ['过了一夜', '明天进城去'], 17: ['傍晚'],
    19: ['晚饭前'], 30: ['夜色'], 32: ['有一年的冬初', '第三天'], 33: ['十几天之后'],
    34: ['到年底'], 35: ['新年才过'], 38: ['此后大约十几天'], 39: ['正午'],
    44: ['这一天'], 45: ['午饭之后'], 51: ['第二年的新正'], 52: ['新正将尽'],
    63: ['又过了两个新年'], 68: ['上工之后的两三天', '当她初到的时候'],
    85: ['腊月二十以后'], 102: ['快够一年'], 103: ['冬至'], 108: ['五更将近时候']}

REASONS = {
    1: '返乡当夜、临时寓居及四叔身份须分层；寒暄是间接叙述，“胖了”不是新增完整对白。谈话不投机不证明四叔在骂叙述者。',
    3: '这是昨天河边相遇的回忆；问答仍是已复核对白，回忆标注不删除台词。叙述者的诧异、猜想与魂灵疑问不证明鬼魂或地狱存在。',
    4: '离开河边承接昨天的回忆，随后是叙述者的自我辩解和评论；假设、预感不是真实后果，也不是新的口播。',
    5: '过夜后的不安与计划离开；鱼翅、同游朋友属于念头或往事，原文没有实际进城就餐。',
    6: '傍晚听到内室议论及四叔说话；开头担忧是叙述者心理，内室谈话没有逐字内容，不能补写。',
    7: '晚饭前向短工打听死亡消息；死亡时间仍是昨天夜里或者今天，死因穷死为短工之说，不升级为精确事实。',
    8: '晚饭现场与心理猜测区分；想打听而未问、不知道隐语均保留。离镇告知是间接转述，不编造具体台词。',
    9: '夜间灯下独坐与主观感想分开，末段引出此后往事；关于死者的比喻和无常不是舞台现场事实。',
    10: '从先前所见所闻回忆第一次到鲁家及后来做工；试工、十几天、年底是概述，不压成一次到访。大概姓卫保留不确定。',
    11: '回忆新年后报告看见疑似堂伯；她的猜测、四叔的逃出推想及后文证实时间不同。',
    12: '回忆婆婆来访；人手不够等是婆婆的间接说辞，不额外生成直接对白或采信其理由为唯一真相。',
    13: '回忆结算工钱、交给婆婆、取衣离开；一千七百五十文及正午保留，祥林嫂不因此被写成在场领钱。',
    14: '回忆寻找淘箩；绑架经过属于看见的人报告，像是、看不分明及大约堵嘴的推测保留，不变成当前确定现场。',
    15: '往事中这一天四婶煮饭、阿牛烧火；阿牛是四叔四婶之子，不是祥林嫂之子。',
    16: '往事午饭后卫老婆子来解释；对白中的辩解是她的说法。结尾不久忘却是后来概述，不新增和解行为。',
    17: '每当、往往自言自语与第二年新正构成跨时概述；保留原文四嫂写法的来源记录及已复核说话人，不造一次确定问答。',
    18: '回忆拜年时问答；婚礼暴力、生育及听说第二天等在人物对白内，未发生在当前问答现场。不得让贺老六、婆婆或小叔子作为现场参与者。',
    19: '又过两个新年后秋季重返鲁家，承接往事；本段只到卫老婆子说话提示，具体话在下一片段，不补齐或重复生成。',
    20: '卫老婆子和祥林嫂讲述过去遭遇，延续上一片段；阿毛遇害不是此刻现场。两份讲述逐字对白分别保留，不因题材相同去重。',
    21: '重新做工后的概述与初到告诫分开；四叔告诫四婶是间接转述，不是新增可口播台词，也不证明祖宗真的拒食。',
    22: '祭祀往事；两次放著罢分别对应摆杯筷、拿烛台，不能合并。缩手、走开和只能烧火保留。',
    23: '反复讲述、听众由流泪到烦厌跨多次，非同一时刻。阿毛的故事是人物讲述，未具名群体接话不等同某个已知个人。',
    24: '倘一看见、后来大家又都等为重复条件与后来习惯；阿毛如果还在是反事实，不能让阿毛在场。孩子与母亲未具名。',
    25: '未必、仿佛是叙述者对心理的推断，沉默与瞥视是原文行为；不回答一句话不填充独白。',
    26: '腊月的往事问答；柳妈的再嫁指责、阴司锯开和门槛赎罪为人物言论，不证明超自然事实。柳妈不杀生、只洗器皿保留。',
    28: '默默做工是概述，快够一年后支钱、去镇西再回来不同于前日求捐；十二元鹰洋不改成十二千。已捐告知为间接转述。',
    29: '冬至往事；四婶与阿牛抬桌，祥林嫂拿杯筷，不把抬桌动作归给祥林嫂。四婶的制止对白只出现一次。',
    31: '打发她走是意图，后来实行是叙述者从现状推想；出去即乞讨还是先到卫老婆子家明确不知道，不补造路线。',
    32: '回到叙述者被爆竹惊醒的外层时线；近五更与灯火可见，神灵醉后蹒跚是只觉得的主观想象，不作为现场动作或对白。',
}


def fragments(text, decisions, anchors=()):
    if not decisions or decisions[0][0] is not None:
        raise ValueError('EXPLICIT_START_REQUIRED')
    starts = [0]
    for marker, _ in decisions[1:]:
        if text.count(marker) != 1:
            raise ValueError('AMBIGUOUS_REVIEW_MARKER')
        starts.append(text.index(marker))
    if starts != sorted(set(starts)):
        raise ValueError('REVIEW_MARKER_ORDER_CHANGED')
    result = []
    for (start, end), (_, layer) in zip(zip(starts, [*starts[1:], len(text)], strict=True), decisions, strict=True):
        result.append({'start': start, 'end': end, 'quote': text[start:end], 'layer': layer})
    for anchor in anchors:
        if text.count(anchor) != 1:
            raise ValueError('AMBIGUOUS_TIME_ANCHOR')
        start = text.index(anchor)
        matches = [f for f in result if f['start'] <= start < start + len(anchor) <= f['end']]
        if len(matches) != 1 or 'time_anchor' in matches[0]:
            raise ValueError('TIME_ANCHOR_FRAGMENT_CHANGED')
        matches[0]['time_anchor'] = {'start': start, 'end': start + len(anchor), 'quote': anchor}
    return result


def build(run, required):
    reviews = deepcopy(required)
    whole = {}
    for layer, indices in WHOLE.items():
        for index in indices:
            if index in whole:
                raise ValueError('DUPLICATE_EXPLICIT_PARAGRAPH')
            whole[index] = 'MEMORY' if layer == 'MEMORY_TRANSITION' else layer
    if set(whole) & set(PARTS):
        raise ValueError('DUPLICATE_EXPLICIT_PARAGRAPH')
    used = set()
    for number, scene in enumerate(run._accepted.scenes, 1):
        if scene.id in required:
            continue
        spans = [s for s in run._spans if s.id in scene.source_span_ids]
        paragraphs = []
        for source in spans:
            index = source.paragraph_index
            if index not in whole and index not in PARTS:
                raise ValueError('UNREVIEWED_PARAGRAPH')
            used.add(index)
            decisions = PARTS[index] if index in PARTS else [(None, whole[index])]
            paragraphs.append({'span_id': source.id, 'fragments': fragments(
                source.normalized_text, decisions, ANCHORS.get(index, ()))})
        reviews[scene.id] = {'context_fingerprint': narrative_context_fingerprint(scene, spans),
            'paragraphs': paragraphs, 'reviewer': 'AGENT', 'reason': REASONS[number]}
    if used != set(whole) | set(PARTS):
        raise ValueError('EXPLICIT_REVIEW_SCOPE_CHANGED')
    report, worksheet = prepare(run, reviews)
    if report['status'] != 'INPUT_PREFLIGHT_READY' or report['fully_annotated_scenes'] != 32:
        raise ValueError('INCOMPLETE_NARRATIVE_REVIEW')
    return reviews, report, worksheet


def load_parent():
    if sha(PARENT / 'manifest.json') != PARENT_MANIFEST:
        raise ValueError('PARENT_MANIFEST_CHANGED')
    manifest = read(PARENT / 'manifest.json')
    if any(sha(PARENT / n) != h for n, h in manifest.items()):
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    snapshot = read(PARENT / 'snapshot.json')
    run, _ = ChapterCheckpointStore(PARENT / 'chapters.sqlite', read_only=True).load(
        project_id=snapshot['project_id'], run_id=snapshot['run_id'], expected_source_sha256=snapshot['source_sha256'])
    if run.snapshot() != snapshot or run.checkpoint() != read(PARENT / 'checkpoint.json'):
        raise ValueError('PARENT_REOPEN_CHANGED')
    _, required = audit_all(run)
    if required != read(PARENT / 'required-generation-reviews.json'):
        raise ValueError('REQUIRED_REVIEWS_CHANGED')
    return run, required, manifest


def execute():
    run, required, parents = load_parent()
    ledger = DIRECTORY / 'budget.sqlite'
    ledger_sha = sha(ledger)
    reviews, report, worksheet = build(run, required)
    report['budget'] = FinalBudget(ledger).status()
    report['annotation_judgment'] = 'AGENT_EXPLICIT_SOURCE_READING_NOT_HUMAN_SIGNOFF'
    if sha(ledger) != ledger_sha or any(sha(PARENT / n) != h for n, h in parents.items()):
        raise ValueError('PARENT_OR_LEDGER_CHANGED')
    DEST.mkdir(mode=0o700, exist_ok=False)
    write(DEST / 'narrative-reviews.json', reviews)
    write(DEST / 'report.json', report)
    write(DEST / 'review-worksheet.json', worksheet)
    write(DEST / 'provenance.json', {'parent_files_sha256': parents,
        'parent_manifest_sha256': PARENT_MANIFEST, 'ledger_sha256': ledger_sha,
        'review_script_sha256': sha(ROOT / 'scripts/review_holdout_generation_layers.py'),
        'mandatory_reviews_unchanged': True, 'source_modified': False, 'model_calls': 0})
    write(DEST / 'manifest.json', {n: sha(DEST / n) for n in (
        'narrative-reviews.json', 'report.json', 'review-worksheet.json', 'provenance.json')})
    return {k: report[k] for k in ('status', 'fully_annotated_scenes', 'model_calls', 'budget')}


if __name__ == '__main__':
    print(execute())

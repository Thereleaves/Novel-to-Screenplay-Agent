"""Offline, explicitly edited performance copy of the frozen seven-scene composite.

This is a fixed literary sample, not automatic psychological inference. Never
creates a Provider or ChapterState/ChapterSession, alters canonical data, or
converts an AGENT review into human signoff. Default: read-only preflight.
"""
from __future__ import annotations

import argparse
import copy
import json

from packages.agent.chapter_analysis import fingerprint
from packages.agent.single_scene_execution import _validate
from packages.agent.validation import derive_rolebook
from packages.domain import CanonicalScreenplay
from scripts import run_kong_yiji_generation_tail as tail
from scripts.run_last_ferry import write

OUTPUT = tail.ROOT / 'data/real_acceptance/kong-yiji-full-performance-20261129'
COMPOSITE_HASH = 'c169aef452024804d013b2b4c3fd9220e4ac603083ddc3b218088db9ac5dd6fd'

# (one-based scene, block): (explicit editorial reason, ordered labelled parts).
# Every non-heading/non-dialogue block requires a decision, including pure cues.
# B = non-spoken background; A = observable action; N = non-spoken staging note.
EDITS = {
    (1, 2): ('概括酒店空间与惯常营业，不把二十多年前/现在两套酒价放在同一现场。', [
        ('B', '酒店当街设曲尺形柜台，柜内备热水温酒。短衣主顾多在柜外站着喝，长衫主顾到隔壁房间坐喝。'),
        ('B', '故事回顾中的酒价是一碗四文，可另买盐煮笋或茴香豆；十文是叙述者“现在”的酒价，不用于当时场面。')]),
    (1, 3): ('任职变动与监看温酒均属背景，掌柜的间接说法不改成新增对白。', [
        ('B', '小伙计从十二岁起在咸亨酒店做事，起初侍候外面的短衣主顾；主顾常盯着舀酒、壶底和温酒过程。掌柜后来又说他做不了这事，因荐头的情面未辞退，改让他专管温酒。')]),
    (1, 4): ('单调/无聊和至今记得属于叙述者回顾，不添加人物独白或心理动作。', [
        ('B', '小伙计平日站在柜台里温酒；掌柜脸色凶，主顾语气不善。叙述者回顾这段单调的日子，记得孔乙己来时众人会笑。')]),
    (2, 2): ('外貌用作造型资料；习惯、绰号及似乎的推测不作为本场新事件。', [
        ('B', '孔乙己身材高大，青白脸色，皱纹间夹着伤痕，花白胡子乱蓬蓬；长衫又脏又破。他是站着喝酒却穿长衫的人。'),
        ('B', '孔乙己说话惯用“之乎者也”；绰号来自描红纸上的“上大人孔乙己”。原文说衣衫“似乎”多年未补洗，这是叙述判断。')]),
    (2, 3): ('保留到店、众人看着笑及喊话，不增加走位或动作。', [
        ('A', '孔乙己到店，喝酒的人都看着他笑，有人向他喊话。')]),
    (2, 5): ('他按当前明确人物改称孔乙己；对柜里是对白方向。', [
        ('A', '孔乙己不答，向柜里说话。')]),
    (2, 7): ('九文钱与酒客故意高声均保留。', [
        ('A', '孔乙己排出九文大钱。酒客故意高声嚷叫。')]),
    (2, 9): ('保留可见的睁眼动作，不添加情绪命题。', [('A', '孔乙己睁大眼睛。')]),
    (2, 12): ('保留脸红、青筋和争辩状态。', [('A', '孔乙己涨红了脸，额上青筋绽出，争辩。')]),
    (2, 14): ('未记录完整的片语不补写成新对白；哄笑保留，快活不等于孔乙己高兴。', [
        ('N', '孔乙己接着说难懂的话。原文只举“君子固穷”“者乎”等片语，本稿不擅自补齐或另列完整台词。'),
        ('A', '众人哄笑，店内外充满笑声。')]),
    (2, 15): ('明确背后传闻与叙述者店内观察的区别；不演成偷窃/抄书现场。', [
        ('B', '关于孔乙己读书未进学、代人抄书谋生、连人和纸笔失踪及偶尔偷窃，原文以“听人家背地里谈论”引出；本场不重演这些传闻。'),
        ('B', '叙述者另说孔乙己以往在酒店不拖欠：偶尔先记在粉板上，不出一月便还清并拭去名字。这是习惯概述，不另加本场还债动作。')]),
    (2, 16): ('保留饮半碗、脸色变化和旁人发问。', [
        ('A', '孔乙己喝过半碗酒，脸色渐渐恢复。旁人又向他发问。')]),
    (2, 18): ('显出不屑是原文表情指引，不确定新的内心事实。', [
        ('A', '孔乙己看着问话的人，显出不屑置辩的神气。对方接着说。')]),
    (2, 20): ('保留颓唐不安、脸色、说话与哄笑；未记录的话不凭空编出。', [
        ('A', '孔乙己立刻显出颓唐不安的模样，脸色灰暗，嘴里说些话。众人又哄笑起来。'),
        ('N', '原文没有记下此处完整话语，只说是听不懂的“之乎者也”一类；不补写台词。')]),
    (3, 2): ('惯常打趣与向孩子说话的背景单列，不让掌柜成为教字现场人物。', [
        ('B', '平日众人打趣孔乙己时，小伙计也可附和着笑；掌柜常以同样的问题逗他。原文随后转入孔乙己向孩子说话的往事；这些背景不说明掌柜在下列教字现场发问。')]),
    (3, 3): ('本次问话的我为小伙计，不将成年回顾者放进现场。', [
        ('A', '有一回，孔乙己向小伙计问话。')]),
    (3, 5): ('只转换已明确的现场第一人称。', [('A', '小伙计略略点一点头。')]),
    (3, 6): ('纯说话人提示由紧接的孔乙己标签表达，不删动作。', []),
    (3, 8): ('内心原句不口播；紧接的回脸不理会保留，但不能完整表达“讨饭者是否配考我”的判断。', []),
    (3, 9): ('原文已有的回脸不理会留在原位，不重复添加心理替代动作。', [
        ('A', '小伙计回过脸去，不再理会孔乙己。')]),
    (3, 10): ('保留等待许久和恳切语气。', [('A', '孔乙己等了许久，语气恳切。')]),
    (3, 12): ('内心原句不口播；等级差距和茴香豆不上账的命题无法由懒懒回答完整表达，保留在改编说明。', []),
    (3, 13): ('只用原文已有的懒懒语气，不增加冷笑或翻白眼。', [('A', '小伙计懒懒地回答。')]),
    (3, 15): ('保留高兴表情、指甲敲柜台和点头。', [
        ('A', '孔乙己显出极高兴的样子，用两个指头的长指甲敲着柜台，点头。')]),
    (3, 17): ('不耐烦不直接口播，只保留努嘴走远的已有动作。', [('A', '小伙计努着嘴走远。')]),
    (3, 18): ('蘸酒已经发生，想写字只是意图，不能写成已经写完。', [
        ('A', '孔乙己刚用指甲蘸了酒，正要在柜上写字。')]),
    (3, 19): ('保持承接顺序，不新添小伙计动作。', [
        ('A', '见小伙计毫不热心，孔乙己又叹一口气，显出极惋惜的样子。')]),
    (4, 2): ('有几回必须显式保留为多次往事的代表性呈现，不能假定单一日期或复制台词。', [
        ('N', '以下表现原文“有几回”的相似往事，不指定某一次日期；两句台词各保留一次。'),
        ('A', '邻舍孩子听到笑声，围住孔乙己。孔乙己给孩子茴香豆，一人一颗。孩子吃完仍不散，眼睛望着碟子。')]),
    (4, 3): ('保留原文慌张与护碟动作，不添加打赶孩子。', [
        ('A', '孔乙己显得慌张，伸开五指罩住碟子，弯下腰。')]),
    (4, 5): ('保留直身、看豆、摇头。', [('A', '孔乙己直起身，又看一看豆，摇头。')]),
    (4, 7): ('保留孩子在笑声中散去。', [('A', '孩子们在笑声里走散。')]),
    (4, 8): ('叙述评价留作非口播阅读说明，不虚构“众人冷漠”的新场面。', [
        ('B', '叙述者评价：孔乙己让人快活，可是没有他，别人也照样过日子；此评价不安排角色口播。')]),
    (5, 2): ('保留大约、中秋前两三天，不武断指定日期或日夜。', [
        ('A', '有一天，大约是中秋前两三天。掌柜慢慢结账，取下粉板，忽然开口。')]),
    (5, 4): ('认识变化非可见动作，移作非口播说明，不安排小伙计新增台词。', [
        ('B', '此时叙述者才意识到孔乙己确实很久没来了；不把这段心理认识改成现场动作。')]),
    (5, 5): ('保留一名酒客的问答；集合角色名不证明与前场是同一人。', [
        ('A', '一名喝酒的人接话。')]),
    (5, 7): ('纯掌柜说提示由下一角色标签表达。', []),
    (5, 16): ('保留停止追问与继续慢慢算账；不演出丁举人家或确认孔乙己死亡。', [
        ('A', '掌柜不再问，仍然慢慢算账。')]),
    (6, 2): ('季节与日常靠火为背景；下半天按原文保留，不改黄昏。', [
        ('B', '中秋后渐冷，近初冬；小伙计平日靠着火，已须穿棉袄。'),
        ('A', '一天的下半天，没有顾客，小伙计合着眼坐着。')]),
    (6, 3): ('现场可听到声音，不擅自选择画外音或画面外的呈现技术。', [
        ('A', '忽然有声音传来。')]),
    (6, 5): ('仅改现场我；保留低声、起身外望、坐门槛和服装道具，不提前演成死亡。', [
        ('A', '声音很低。小伙计起先未看见人，站起向外望：孔乙己坐在柜台下、对着门槛。'),
        ('A', '孔乙己脸黑而瘦，穿破夹袄，盘着两腿，身下垫蒲包，用草绳挂在肩上。他看见小伙计，再次开口。')]),
    (6, 7): ('保留掌柜伸头动作。', [('A', '掌柜也伸出头。')]),
    (6, 9): ('保留仰面与颓唐状态。', [('A', '孔乙己很颓唐地仰面回答。')]),
    (6, 11): ('保留笑着取笑，不给掌柜添加新动作。', [('A', '掌柜仍像平常一样，笑着对孔乙己说。')]),
    (6, 13): ('明确原文不十分分辩，不添加争吵。', [('A', '孔乙己不怎么分辩，只答一句。')]),
    (6, 16): ('保留低声说话。', [('A', '孔乙己低声回答。')]),
    (6, 18): ('很像是眼神观感，不确证心理；此时聚拢者不指定为前场酒客。保留酒、四文钱、泥手及用手离开顺序。', [
        ('A', '孔乙己的眼色很像恳求掌柜不要再提。此时已聚起几个人，同掌柜一起笑。'),
        ('A', '小伙计温好酒，端出去，放在门槛上。孔乙己从破衣袋里摸出四文大钱，放在小伙计手里；他的手上满是泥。'),
        ('B', '原文由手上的泥补述孔乙己此前也是用手走来的，不另安排一次进店动作。'),
        ('A', '不一会，孔乙己喝完酒，在旁人的说笑声中，坐着用手慢慢走去。')]),
    (7, 2): ('未见是叙述者经历，不创作另一场死亡或失踪行动。', [
        ('B', '此后，叙述者又长久没有见到孔乙己。')]),
    (7, 3): ('跨年第一节点与取粉板绑定；与端午台词独立保留。', [
        ('N', '时间转至年关。'), ('A', '掌柜取下粉板。')]),
    (7, 5): ('第二节点明确是第二年端午；不复制没有记载的取粉板动作。', [
        ('N', '时间转至第二年端午。掌柜再次提起欠款。')]),
    (7, 7): ('中秋未提、年关未见均不变成第三句欠款对白。', [
        ('B', '到中秋，掌柜没有再提；再到年关，叙述者也没见到孔乙己。')]),
    (7, 8): ('保留大约与叙述者视角，不把成年回顾分配给十二岁现场，不选择画外音。', [
        ('N', '结尾保留原文的不确定性：叙述者至今未再见孔乙己，以“大约孔乙己的确死了”作结。不设置死亡场面，也不安排角色说出这段结语。')]),
}

SCENE_TITLES = ['开场资料（非口播）', '到店与争辩', '教写茴字', '分豆（多次往事）',
                '谈及断腿', '最后一次出现', '欠款与未再见（跨年）']
LIMITS = [
    '本稿是七场来源候选的显式表演改编副本，不是新模型运行、正式发布或真人签收。',
    '背景资料与非口播说明供理解和排练使用，不要求演员念出，也未选择画外音。角色称呼“小伙计”只对应当时现场的“我”。',
    '35句人物对白逐字保留，包括重复台词和原文字形；未完整记下的“之乎者也”等片语不擅自补成完整对白。',
    '两条内心来源退出表演正文，采用原文已有的回脸、不理会、懒懒回答等指引。对乞讨者的评价、等级距离与茴香豆记账习惯未被动作完整表达。',
    '酒客为原归属的集合角色，不确认各场为同一个人；第六场聚集的旁人不与此前某位酒客等同。孩子等无对白角色仍在全文动作中，未自动新增台词角色本。',
    '第六场小伙计虽无台词，角色稿仍收入温酒、端酒、接钱等动作；其他角色的台词一律标为对手台词。',
    '分豆以多次往事的代表性呈现处理；年关与第二年端午分开。“许是死了”和结尾“大约”保持推测，不证明死亡。',
    '自动校验针对原阅读候选；SOURCE_ORDER_PARTIAL与SOURCE_ORDER_SCOPE_LIMITED保留，不认证本改编的全部语义、因果或表演质量。',
    '字体、间距与人物/台词分页约束沿用共享Word导出器；仍需最终Windows Word实际检查，不保证超长台词永不跨页。',
]


def load_evidence():
    path = tail.OUTPUT / 'assembled-result.json'
    if tail.sha(path) != COMPOSITE_HASH:
        raise ValueError('PERFORMANCE_PARENT_CHANGED')
    report = tail.read(tail.ROOT / 'notes/reviews/A_KONG_YIJI_GENERATION_TAIL_2026-11-29.json')
    guarded = {tail.OUTPUT / name: digest for name, digest in report['frozen_sha256'].items()}
    accepted = tail.read(tail.ROOT / 'notes/reviews/A_LITERARY_USER_ACCEPTANCE_2026-11-26.json')
    old = tail.ROOT / 'data/real_acceptance/literary-kong-yiji-cast-review-20261126/word-performance-v1'
    guarded.update({old / f['name']: f['sha256'] for f in accepted['files']})
    if any(tail.sha(p) != digest for p, digest in guarded.items()):
        raise ValueError('PERFORMANCE_EVIDENCE_CHANGED')
    run, packet, parent_plan, prefix = tail.inputs()
    frozen = tail.read(tail.OUTPUT / 'plan.json')
    if frozen != tail.plan(run, packet, parent_plan, prefix):
        raise ValueError('PERFORMANCE_ORIGIN_PLAN_CHANGED')
    saved = tail.read(path)
    records = [*prefix, *[tail.validate_record(tail.OUTPUT, i, frozen, run, packet,
                      prompt_version='v0.1.16') for i in (5, 6, 7)]]
    if (saved['origins'] != [o for _, o in records]
            or saved['screenplay']['scenes'] != [c.screenplay.scenes[0].model_dump(mode='json') for c, _ in records]
            or saved['analysis'] != run._accepted.model_dump(mode='json')
            or run.generation_result() is not None):
        raise ValueError('PERFORMANCE_COMPOSITE_BINDING_CHANGED')
    screenplay = CanonicalScreenplay.model_validate(saved['screenplay'])
    books = [derive_rolebook(screenplay, b['character_id']) for b in saved['rolebooks']]
    validation = _validate(run._accepted, run._spans, screenplay, books)
    if (not validation.passed or validation.model_dump(mode='json') != saved['validation']
            or [b.model_dump(mode='json') for b in books] != saved['rolebooks']):
        raise ValueError('PERFORMANCE_REDERIVATION_FAILED')
    return saved, [s.model_dump(mode='json') for s in run._spans], guarded


def make_review(composite, spans):
    """Bind these authored decisions to the exact frozen output, never guess edits."""
    actions = []
    span_map = {s['id']: s for s in spans}
    seen = set()
    for i, scene in enumerate(composite['screenplay']['scenes'], 1):
        for j, block in enumerate(scene['blocks'], 1):
            if block['block_type'] in ('SCENE_HEADING', 'DIALOGUE'):
                continue
            note, parts = EDITS[(i, j)]
            seen.add((i, j))
            citations = []
            for sid in block['source_span_ids']:
                source = span_map[sid]['normalized_text']
                quote = block['text'] if block['text'] in source else source
                citations.append({'span_id': sid, 'quote': quote})
            actions.append({'block_id': block['id'], 'scene_id': scene['id'], 'before': block['text'],
                'parts': [{'layer': layer, 'text': text} for layer, text in parts],
                'note': note, 'citations': citations})
    if seen != set(EDITS):
        raise ValueError('EDITORIAL_SCOPE_CHANGED')
    return {'kind': 'EXPLICIT_OFFLINE_PERFORMANCE_REVIEW', 'version': 1,
        'composite_fingerprint': fingerprint(composite), 'source_spans_fingerprint': fingerprint(spans),
        'reviewer': 'AGENT', 'human_signoff': False, 'published': False, 'model_calls': 0,
        'reason': '逐块区分非口播背景和现场动作；对白不改，心理不自动变画外音或虚构动作。',
        'actions': actions}


def validate_review(composite, spans, review):
    if (review.get('kind') != 'EXPLICIT_OFFLINE_PERFORMANCE_REVIEW' or review.get('version') != 1
            or review.get('composite_fingerprint') != fingerprint(composite)
            or review.get('source_spans_fingerprint') != fingerprint(spans)
            or review.get('reviewer') != 'AGENT' or review.get('human_signoff') is not False
            or review.get('published') is not False or type(review.get('model_calls')) is not int
            or review['model_calls'] != 0 or not isinstance(review.get('reason'), str) or not review['reason'].strip()):
        raise ValueError('PERFORMANCE_REVIEW_BINDING_INVALID')
    blocks = {b['id']: b for s in composite['screenplay']['scenes'] for b in s['blocks']
              if b['block_type'] not in ('SCENE_HEADING', 'DIALOGUE')}
    span_map = {s['id']: s.get('normalized_text', s['original_text']) for s in spans}
    if not isinstance(review.get('actions'), list):
        raise TypeError('PERFORMANCE_ACTIONS_MISSING')
    decisions = {}
    for action in review['actions']:
        if not isinstance(action, dict):
            raise TypeError('PERFORMANCE_ACTION_INVALID')
        block = blocks.get(action.get('block_id'))
        if (not block or block['id'] in decisions or action.get('before') != block['text']
                or action.get('scene_id') != block['scene_id']
                or not isinstance(action.get('note'), str) or not action['note'].strip()
                or not isinstance(action.get('parts'), list)):
            raise ValueError('PERFORMANCE_ACTION_INVALID')
        for part in action['parts']:
            if (not isinstance(part, dict) or part.get('layer') not in ('A', 'B', 'N')
                    or not isinstance(part.get('text'), str) or not part['text'].strip()):
                raise ValueError('PERFORMANCE_PART_INVALID')
        citations = action.get('citations')
        if (not isinstance(citations, list) or not citations or any(not isinstance(c, dict)
                or c.get('span_id') not in block['source_span_ids']
                or not isinstance(c.get('quote'), str) or not c['quote'].strip()
                or c['quote'] not in span_map.get(c['span_id'], '') for c in citations)):
            raise ValueError('PERFORMANCE_CITATION_INVALID')
        decisions[block['id']] = action
    if set(decisions) != set(blocks):
        raise ValueError('PERFORMANCE_ACTION_COVERAGE_INCOMPLETE')
    return decisions


def build_documents(composite, spans, review):
    """Standalone presentation documents; deliberately not a fake ChapterState."""
    decisions = validate_review(composite, spans, review)
    names = {c['id']: ('小伙计' if c['canonical_name'] == '我' else c['canonical_name'])
             for c in composite['analysis']['characters']}
    narrator = next(c['id'] for c in composite['analysis']['characters'] if c['canonical_name'] == '我')
    roles = [b['character_id'] for b in composite['rolebooks']]
    documents = []
    labels = {'A': '本场动作', 'B': '背景资料·非口播', 'N': '呈现说明·非口播'}
    for role in [None, *roles]:
        paragraphs = []
        def add(text, _paragraphs=paragraphs, **attributes):
            _paragraphs.append({'text': text, **attributes})
        title = f'孔乙己·{names[role]}角色表演稿' if role else '孔乙己·全文表演稿'
        add(title, heading='title')
        add('来源：鲁迅《孔乙己》全文。七个叙事单元（含背景和跨年），显式改编待验收；未正式发布。')
        add('黑体为角色，宋体为台词，楷体为动作及说明。非口播文字不要求演员念出；原文“我”的现场称呼为“小伙计”。')
        if role:
            add('角色稿保留所涉场次的动作与对手台词。仅本角色名下的宋体段落是本角色台词；“对手台词”只供接话。')
        if role and names[role] == '短衣主顾':
            add('此名称是酒客集合标签，不表示各场同一人；第六场新聚拢的旁人不并入此角色。')
        own_lines = []
        included = []
        for index, scene in enumerate(composite['screenplay']['scenes']):
            own = [b for b in scene['blocks'] if b['block_type'] == 'DIALOGUE' and b['speaker_id'] == role]
            action_only = role == narrator and index == 5
            if role and not own and not action_only:
                continue
            included.append(index + 1)
            add(f'第 {index + 1} 场｜{SCENE_TITLES[index]}', heading='section')
            if action_only:
                add('本场无小伙计台词；温酒、端酒、接钱等动作仍须排练。', kind='narrative')
            for block in scene['blocks']:
                if block['block_type'] == 'SCENE_HEADING':
                    continue  # Editorial titles are not changed canonical headings/metadata.
                meta = {'source_block_id': block['id'], 'scene_number': index + 1}
                if block['block_type'] == 'DIALOGUE':
                    if role is None or block['speaker_id'] == role:
                        add(names[block['speaker_id']], kind='speaker', **meta)
                        add(block['text'], kind='dialogue', line_id=block['line_id'],
                            speaker_id=block['speaker_id'], **meta)
                        own_lines.append(block['line_id'])
                    else:
                        # A context line must NOT keep chaining whole scenes across a page.
                        add(f'对手台词（{names[block["speaker_id"]]}）：{block["text"]}',
                            kind='narrative', context_line_id=block['line_id'], **meta)
                else:
                    for part in decisions[block['id']]['parts']:
                        add(f'【{labels[part["layer"]]}】{part["text"]}', kind='narrative',
                            layer=part['layer'], **meta)
        add('附录：改编范围与校验说明', heading='section', appendix=True)
        for text in LIMITS:
            add(text)
        add('逐块改编前后文本、原文引证、原始生成版本与校验报告随同JSON保存；未删除或覆盖阅读候选。')
        add(f'原文摘要：{composite["source_sha256"]}')
        add(f'阅读候选文件摘要：{COMPOSITE_HASH}')
        documents.append({'name': f'{title}.docx', 'character_id': role, 'scene_numbers': included,
                          'own_line_ids': own_lines, 'paragraphs': paragraphs})
    return documents


def package_data():
    composite, spans, guarded = load_evidence()
    before = copy.deepcopy(composite)
    review = make_review(composite, spans)
    documents = build_documents(composite, spans, review)
    if composite != before:
        raise ValueError('CANONICAL_WAS_MUTATED')
    package = {'kind': 'OFFLINE_SEVEN_SCENE_PERFORMANCE_PACKAGE', 'version': 1,
        'composite_file_sha256': COMPOSITE_HASH, 'composite': composite, 'source_spans': spans,
        'review': review, 'documents': documents, 'model_calls': 0, 'new_accounted_cny': 0,
        'publication_allowed': False, 'chapter_session_written': False,
        'human_signoff': False, 'windows_word_acceptance': False}
    return package, guarded


def prepare(save=False, verify_saved=False):
    if save and verify_saved:
        raise ValueError('CHOOSE_SAVE_OR_READBACK')
    package, guarded = package_data()
    if verify_saved:
        if tail.read(OUTPUT / 'performance-package.json') != package:
            raise ValueError('SAVED_PERFORMANCE_NOT_CURRENT_REVIEW')
        receipt = tail.read(OUTPUT / 'preparation-receipt.json')
        if receipt['package_sha256'] != tail.sha(OUTPUT / 'performance-package.json'):
            raise ValueError('SAVED_PERFORMANCE_HASH_MISMATCH')
    if save:
        OUTPUT.mkdir(mode=0o700, exist_ok=False)
        write(OUTPUT / 'performance-package.json', package)
        if tail.read(OUTPUT / 'performance-package.json') != package:
            raise ValueError('PERFORMANCE_SAVED_READBACK_CHANGED')
        write(OUTPUT / 'preparation-receipt.json', {
            'status': 'AGENT_REVIEWED_PERFORMANCE_DRAFT', 'model_calls': 0, 'new_accounted_cny': 0,
            'package_sha256': tail.sha(OUTPUT / 'performance-package.json'),
            'original_evidence_sha256': {str(p.relative_to(tail.ROOT)): h for p, h in guarded.items()},
            'human_signoff': False, 'windows_word_acceptance': False, 'published': False})
    if any(tail.sha(path) != digest for path, digest in guarded.items()):
        raise ValueError('ORIGINAL_EVIDENCE_WAS_CHANGED')
    return {'status': 'SAVED_READBACK_PASS' if verify_saved else 'SAVED_DRAFT' if save else 'PREFLIGHT_NO_CALLS',
        'model_calls': 0, 'action_decisions': len(package['review']['actions']), 'documents': [
            {'name': d['name'], 'scenes': d['scene_numbers'], 'own_lines': len(d['own_line_ids'])}
            for d in package['documents']], 'output_directory': str(OUTPUT) if save or verify_saved else None}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save', action='store_true', help='Create a new offline draft, never overwrite old evidence')
    parser.add_argument('--verify-saved', action='store_true', help='Rebuild and compare saved draft without writes or calls')
    args = parser.parse_args()
    print(json.dumps(prepare(args.save, args.verify_saved), ensure_ascii=False, indent=2))

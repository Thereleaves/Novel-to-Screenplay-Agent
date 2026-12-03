"""Recorded AGENT reading of the frozen 152-paragraph v2 edition; offline v3.

This is one source-bound editorial review, not an automatic semantic evaluator.
The assessments below were written after reading original and final texts together.
"""
import argparse
import copy
import json
import shutil
import zipfile

from scripts.prepare_natural_10k_delivery_v2 import package
from scripts.review_natural_10k_performance import validate_actions
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import DIRECTORY, read, sha
from scripts.verify_performance_bundle import canonical, coverage, digest, semantic_bindings

PARENT_SHA = 'eee67a284e9a47f6929220ae3727b35185dae2cea8bf67797a25a128937766a2'
PARENT = DIRECTORY / 'final-performance-v2'
OUT = DIRECTORY / 'final-performance-v3'

# Paragraph indices are the frozen source's zero-based identifiers, not Word page numbers.
ASSESSMENTS = [
    (0, 0, '章号一显式不入表演正文，不涉及情节删除。'),
    (1, 3, '相识以两次送殓首尾呼应；游学、职业、汇钱与村人评价保留。外国人/异类是村人看法，未变成身份事实。'),
    (4, 5, '痢疾、无医生、专差路程及未能见连殳的临终话保留；死亡信息为转述，临终对白属于过去，不指示死者现场发言。'),
    (6, 7, '族长等聚议、三项丧仪要求和预期冲突保留；祖母亲丁归属连殳，吃洋教/新党保留为村人评价。'),
    (8, 10, '谈判后答都可以、村人失望仍去观看顺序保留。同一对白兼引8/9段是来源重叠，实际正文只出现一次。'),
    (11, 14, '穿衣、跪拜哭丧、入棺、众人不满、连殳后发长嚎再睡下顺序保留；狼比喻和探报未变成新增现场事件。'),
    (15, 18, '烧器具、分赠女工、借屋和申飞吊慰保留；多谢归属连殳。18仅章号；17台词收窄引用不删16叙述。'),
    (19, 19, '初识至失业访问、接见和吸烟保留。衔接串按冻结输入原文引用，不断言缺文；不能据此认证权威底本或消除阅读别扭。'),
    (20, 24, '取烟、孩子入内取口琴再出门争斗、连殳嘱咐顺序保留；买口琴不是新增事件。'),
    (25, 29, '问孩子和房东者为申飞，回答者为连殳；三四年/大概等不确定表达保留，未把想问婚事变成已问。'),
    (30, 35, '惯常访客与三良生病是背景/传闻；孩子天真争辩双方归属正确，连殳不悦、吸烟、申飞离开顺序保留。'),
    (36, 39, '三月后缓和原因仍是申飞推测；地点为申飞寓所。街头孩子杀字在连殳回述内，非现场新增孩子。'),
    (40, 47, '申飞换话题；连殳解释堂兄过继及夺房动机。台词中的我的寓里指连殳住处，不作全局人称替换。'),
    (48, 52, '申飞劝慰、连殳回忆夺屋、申飞问婚事、连殳沉默对应原顺序。往事不作为当前强迫画押现场。'),
    (53, 55, '章号三省略；匿名攻击、辞退、隔近三月见善本出售、决定探访及购酒食保留，不改成已确知售书原因。'),
    (56, 59, '敲门者申飞，答话者大良们祖母；58段我问由角色标识表达，未丢失说话主体或另增台词。'),
    (60, 65, '入客厅、见凄凉、放酒食、连殳返回、对坐喝酒顺序保留；连殳不愿详谈失业，不新增争执。'),
    (66, 71, '问访客者申飞，反问求职者连殳；抓花生出去、孩子散去、回来放回花生保留，没有让孩子吃下。'),
    (72, 77, '申飞慰解与连殳反问轮次正确；祖母命运及先前已哭为连殳自述，未擅定亲生关系。'),
    (78, 82, '申飞回想大殓；点灯、喝酒吃鱼及连殳叙述祖母次序保留。父亲继母/画像生祖母与抚养祖母区分未倒置。'),
    (83, 89, '添煤油、旋灯头、谈生计与祖母、沉默后自语的次序保留；祖母生平在连殳长对白内，不新增现场人物。'),
    (90, 93, '双方求职话与申飞离开保留。连自己这一原文残句未扩写补情节；93章号四未入候选已披露。'),
    (94, 98, '山阳欠薪与临别托付分为背景/回忆；求职者连殳，承诺设法者申飞，不把往事当山阳现场访谈。'),
    (99, 100, '回忆中重复我还得活几天明确非新增现场对白；推荐失败、周报攻击与闭门躲避保留。'),
    (101, 102, '雪夜枯坐和儿童塑雪罗汉属于回忆联想；黑眼变为连殳眼睛不指示真实变身。重复声音未新增现场连殳。'),
    (103, 105, '申飞自问、坐直点烟看雪、杂役送信、拆信顺序保留。问句前移问的提示为同时言语动作，不是新的先后事件。'),
    (106, 108, '书信收信人申飞；称呼留空、三封未回及无邮资保留，全部为连殳信中转述，不新增舞台口播。'),
    (109, 110, '先前自认失败/现在真正失败、想活却活不下去/如今仍要活的对比及反问均保留；转述非逐字对白。'),
    (111, 112, '被诱杀者身份与凶手未知不擅补；求乞冻馁等、拒斥旧主张、失败却胜利的矛盾表达仍在信中视角。'),
    (113, 115, '顾问、杜师长、现洋八十元、非英雄自述及申飞称呼保留；他都可以指连殳，不改成申飞同意。'),
    (116, 117, '旧客厅与一系列新的现象完整保留；介绍工作为连殳向申飞提出的条件性建议，不当成已任职。'),
    (118, 118, '深夜大雪/吐两口血/秋以来三封信/寄消息均保留；v3明确下雪处为连殳所在处，未改为申飞处。'),
    (119, 120, '大约不再写、倘早相见、大概不同路、带引号的好和十二月十四日署名保留，未提升为确定预言。'),
    (121, 121, '不舒服夹杂快意、放下生计负担、想回信又取消均保留；v3只修在这申飞一面的替换语病。'),
    (122, 125, '报刊吹捧、后续流言攻击、淡忘与离开山阳保留；秋季至五月底按冻结叙述顺序，不臆改年份；125章号省略。'),
    (126, 130, '辗转后返S城、看斜角纸误猜祖母死、见祖母仍在、询问获知连殳前天死的揭示顺序正确。'),
    (131, 135, '看孝帏、问停灵处、被拦后证明关系、鞠躬见哭儿、说服揭帏顺序正确；亲属关系保留。'),
    (136, 137, '死者穿衣血迹与静卧保留；几乎伸手试呼吸仍为意图而非已实施动作；堂兄道歉色彩不当客观定论。'),
    (138, 140, '退院闲谈、寿衣未到、生肖避让和祖母对连殳变样的回述保留；原话内买鞋磕头不新增现场虐待动作。'),
    (141, 142, '祖母不清楚病因、似乎未看医生、十三大人疑装哑仍属转述/猜测；未作确诊，未认定有存款。'),
    (143, 143, '三块均是祖母当前发言；中间一句转引连殳旧话。v3加非口播引语提示，不改说话人、不让已死连殳现场接话。'),
    (144, 147, '衣服送到、换里衣再外衣、穿军衣入棺、哭泣、生肖退出和申飞最后看依原顺序，未补军衔。'),
    (148, 149, '冷笑保留为申飞观感，不让死者动；钉棺哭声、退院出门、云散月现顺序保留。'),
    (150, 151, '快步与内在长嗥比喻分层，没有实体狼；最后心地轻松、月下继续行走保留，不重写情绪结局。'),
]


def build():
    if sha(PARENT / '孤独者-万字全文最终候选包-v2.zip') != PARENT_SHA:
        raise ValueError('UNREVIEWED_PARENT')
    with zipfile.ZipFile(PARENT / '孤独者-万字全文最终候选包-v2.zip') as archive:
        if archive.read('完整追溯.json') != (PARENT / 'performance-state.json').read_bytes():
            raise ValueError('PARENT_STATE_CHANGED')
    state = read(PARENT / 'performance-state.json')
    parent = copy.deepcopy(state)
    edits = []
    substitutions = {
        '0023:0002': ('虽然在这申飞一面', '虽然在申飞这一面'),
        '0022:0014': ('连殳说那里下大雪了，问对方那里怎样', '连殳说自己所在处下大雪了，问申飞那里怎样'),
    }
    for action in state['performance_review']['actions']:
        key = ':'.join(action['block_id'].split(':')[-2:])
        if key in substitutions:
            old, new = substitutions[key]
            if action['text'].count(old) != 1:
                raise ValueError('EDIT_BINDING')
            before = action['text']
            action['text'] = before.replace(old, new)
            action['note'] += ' v3语义复核：修正第三人称语病或明确书信地点指代，不改事实。'
            edits.append({'block_id': action['block_id'], 'v2': before, 'v3': action['text']})
    if len(edits) != 2:
        raise ValueError('MISSING_EDITS')
    target = next(b for s in state['generation_result']['candidate']['screenplay']['scenes']
                  for b in s['blocks'] if b['id'].endswith(':0027:0006'))
    state['delivery_dialogue_cues'] = [{'block_id': target['id'], 'before': target['text'],
        'text': '【引语提示·非口播】以下仍由大良们的祖母转引连殳生前的话，不是连殳在此刻发言。',
        'citations': [{'span_id': target['source_span_ids'][0],
                       'quote': '可是他一听到就笑起来，说道，‘老家伙，你还是总替别人惦记著这等事么？’'}]}]
    state['delivery_revision'] = {'edition': 'v3', 'parent_state_sha256': sha(PARENT / 'performance-state.json'),
        'edits': edits, 'semantic_acceptance': 'AGENT_REVIEWED_WITH_LIMITATIONS',
        'human_signoff': False, 'windows_word_acceptance': 'PENDING'}
    if state['generation_result'] != parent['generation_result']:
        raise ValueError('CANONICAL_CHANGED')
    validate_actions(state, state['performance_review']['actions'])
    report = coverage(state)
    decisions = []
    for row in report['source_paragraphs']:
        matching = [note for start, end, note in ASSESSMENTS if start <= row['paragraph_index'] <= end]
        if len(matching) != 1:
            raise ValueError('REVIEW_RANGE_COVERAGE')
        decisions.append({'source_id': row['source_id'], 'source_sha256': digest(row['source_text'].encode()),
                          'final_mapping_sha256': canonical(row), 'assessment': matching[0]})
    review = {'reviewer': 'AGENT', 'date': '2026-12-02', 'state_sha256': canonical(state),
        'scope': 'All 152 frozen paragraphs, 29 units and 76 dialogue speaker assignments read against final edition.',
        'status': 'AGENT_REVIEWED_WITH_LIMITATIONS', 'human_signoff': False,
        'windows_word_acceptance': False, 'semantic_fidelity_certified': False,
        'finding_summary': '未发现明确新增重大情节、整段情节遗漏、对白重复或说话人错置；修正两处叙述表达并补一处引语提示。',
        'limitations': ['单次AGENT阅读不是独立人工签收或形式化语义证明。',
                        '第19/90段冻结输入衔接不顺，不据模型记忆补文或认证权威底本。',
                        '书信/背景仍是非口播制作资料，不是完整导演调度或压缩演出版。',
                        '29叙事单元并非29个物理场景；地点未知不擅自补齐。'],
        'paragraph_decisions': decisions}
    semantic_bindings(state, review)
    return state, report, review


def prepare():
    state, report, review = build()
    OUT.mkdir(mode=0o700, exist_ok=False)
    write(OUT / 'performance-state.json', state)
    write(OUT / '最终稿覆盖与顺序报告.json', report)
    write(OUT / 'semantic-review.json', review)
    receipt = read(PARENT / 'review-receipt.json')
    receipt['edition'] = 'v3'
    receipt['semantic_review'] = review['status']
    write(OUT / 'review-receipt.json', receipt)
    shutil.copytree(PARENT / 'evidence', OUT / 'evidence')
    shutil.copyfile(PARENT / 'performance-state.json', OUT / 'evidence/v2-state.json')
    print(json.dumps({'prepared': str(OUT), 'paragraphs_reviewed': len(review['paragraph_decisions']),
                      'new_model_calls': 0}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'package'))
    args = parser.parse_args()
    prepare() if args.action == 'prepare' else package(OUT)

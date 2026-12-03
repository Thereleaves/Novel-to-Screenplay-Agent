"""Explicit AGENT editorial decisions for one frozen novel, never a generic rewriter.

The paid notes are drafts, not an approval. Context copied from neighbouring blocks
and two mistaken referents are rejected below. Canonical output, raw responses and
source remain unchanged. No network, acceptance command or publication is involved.
"""
import argparse
import copy
import json
import re

from packages.storage.checkpoint_evidence import read_checkpoint_evidence
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import AUTHORITY, DIRECTORY, ROOT, FinalBudget, read, sha

FROZEN = {
    'performance-draft.json': 'c655a327e53b16d2869df14052a23960cd4f8d8e12b958ab1312c56f3449cec0',
    'delivery/reading-state.json': '7092fba436d42a42e4ffb82b98b7501a7298664272b12a92dd31070995b7aa02',
    'delivery/source-spans.json': '2763df24ea3b9bc46edc6062ff123703e096ff37d1f886893b4810576081f2c1',
}

# Keys identify exact blocks in the hash-bound candidate, not scene-name heuristics.
EDITS = {
    '0003:0002': '【本场动作】族长，近房，连殳的祖母的母家的亲丁，闲人，聚集了一屋子，',
    '0003:0010': '【背景说明·非口播】村人认为连殳是“吃洋教”的“新党”，向来就不讲什么道理。（村人看法，不是客观定论。）',
    '0004:0004': '【背景说明·非口播】这又很出于他们的意外，大家的心的重担都放下了，但又似乎反加重，觉得太“异样”，倒很有些可虑似的。\n【本场动作】打听新闻的村人们也很失望，口口相传道：',
    '0007:0002': '【人物意图·非口播】申飞此行恐怕大半也还是因为好奇心。\n【本场动作】申飞归途中经过连殳家的门口，便又顺便去吊慰。',
    '0008:0005': '【背景说明·非口播】但是世事升沉无定，失意人也不会……\n【来源说明·非口播】冻结输入在此疑有缺文，不补造缺失情节。\n【本场动作】申飞一投名片，',
    '0009:0015': '【本场动作】魏连殳说着，冷冷地微笑了。',
    '0012:0022': '【本场动作】魏连殳两眼向上凝视。\n【人物意图·非口播】仿佛要在空中寻出那时的情景来。',
    '0017:0018': '【本场动作】魏连殳低声，嘲笑似的说。',
    '0017:0020': '【人物意图·非口播】申飞很觉得悲凉。\n【本场动作】申飞却强装着微笑，说：',
    '0017:0026': '【本场动作】申飞叹惜着说。',
    '0017:0032': '【本场动作】魏连殳一面点灯，一面冷静地说：',
    '0017:0034': '【本场动作】魏连殳想着，默默地喝酒，吃完了一个熏鱼头。',
    '0018:0006': '【本场动作】魏连殳旋好了灯头，慢慢地说。',
    '0018:0012': '【本场动作】魏连殳自言自语似的说；略略一停，便仰起脸来向申飞道：',
    '0018:0015': '【人物意图·非口播】申飞这时正是无法可想，连自己。',
    '0019:0002': '【背景说明·非口播】山阳的教育事业的状况很不佳。申飞到校两月，得不到一文薪水，只得连烟卷也节省起来。但是学校里的人们，虽是月薪十五六元的小职员，也没有一个不是乐天知命的，仗著逐渐打熬成功的铜筋铁骨，面黄肌瘦地从早办公一直到夜，其间看见名位较高的人物，还得恭恭敬敬地站起，实在都是不必“衣食足而知礼节”的人民。',
    '0019:0003': '【回忆说明·非口播】申飞每看见这情状，不知怎的总记起连殳临别托付他的话来。连殳那时生计更其不堪了，窘相时时显露，看去似乎已没有往时的深沉，知道申飞就要动身，深夜来访，迟疑了许久，才吞吞吐吐地说道：',
    '0019:0008': '【回忆说明·非口播】这是申飞当日一口承当的答话，后来常常自己听见；眼前也同时浮出连殳的相貌，而且吞吞吐吐地说道——',
    '0019:0009': '【回忆说明·非口播】申飞记起连殳那句“我还得活几天”。（回忆中的话，不新增现场口播。）',
    '0020:0002': '【本场动作】下了一天雪，到夜还没有止，屋外一切静极，静到要听出静的声音来。申飞在小小的灯火光中，闭目枯坐。\n【人物意图·非口播】申飞如见雪花片片飘坠，来增补这一望无际的雪堆。\n【回忆说明·非口播】申飞想起故乡准备过年、人们忙碌的情景；自己还是一个儿童，在后园的平坦处和一伙小朋友塑雪罗汉。雪罗汉的眼睛是用两块小炭嵌出来的，颜色很黑，这一闪动，便变了连殳的眼睛。（记忆与联想，不新增现场儿童或变身动作。）',
    '0020:0003': '【回忆说明·非口播】申飞想到连殳那句“我还得活几天！”。',
    '0020:0004': '【回忆说明·非口播】仍是这样的声音。',
    '0020:0007': '【人物意图·非口播】申飞立刻连自己也觉得可笑了。',
    '0022:0002': '【转述资料·非口播】书信开头，连殳称呼对方“申飞……”。',
    '0022:0010': '【转述资料·非口播】连殳在信中再次称呼“申飞……”。',
    '0024:0004': '【人物意图·非口播】申飞在道上，就想起连殳的了；到后，便决定晚饭后去看他。',
    '0024:0005': '【本场动作】申飞提著两包闻喜名产的煮饼，走了许多潮湿的路，让道给许多拦路高卧的狗，这才总算到了连殳的门前。里面仿佛特别明亮似的。',
    '0024:0006': '【人物意图·非口播】申飞以为连殳一做顾问，连寓里也格外光亮起来了。（申飞当时的猜想，不是确认的原因。）',
    '0024:0007': '【本场动作】申飞不觉在暗中一笑。但仰面一看，门旁却白白的，分明帖著一张斜角纸。',
    '0024:0008': '【人物意图·非口播】申飞猜测也许是大良们的祖母死了。（下文即发现她仍在场；不能把此猜想演成死亡事实。）',
    '0026:0004': '【本场动作】申飞和他们寒暄后，知道一个是连殳的从堂兄弟，要算最亲的了；一个是远房侄子。申飞请求看一看故人，他们却竭力拦阻。',
    '0026:0005': '【转述资料·非口播】他们以“不敢当”推辞。',
    '0026:0006': '【本场动作】然而终于被申飞说服了，将孝帏揭起。',
    '0026:0008': '【本场动作】一切是死一般静，死的人和活的人。申飞退开了，连殳的从堂兄弟却又来周旋。',
    '0026:0009': '【转述资料·非口播】从堂兄弟说“舍弟”正在年富力强，前程无限的时候，竟遽尔“作古”了，这不但是“衰宗”不幸，也太使朋友伤心。',
    '0028:0003': '【人物意图·非口播】这很出申飞意外。\n【本场动作】一条土黄的军裤穿上了，嵌著很宽的红条，其次穿上去的是军衣，金闪闪的肩章，也不知道是什么品级，那里来的品级。到入棺，是连殳很不妥帖地躺著，脚边放一双黄皮鞋，腰边放一柄纸糊的指挥刀，骨瘦如柴的灰黑的脸旁，是一顶金边的军帽。',
    '0028:0005': '【本场动作】粗人打起棺盖来，申飞走近去最后看一看永别的连殳。',
    '0028:0006': '【本场动作】连殳在不妥帖的衣冠中，安静地躺著，合了眼，闭著嘴。\n【观感说明·非口播】在申飞的观感中，他口角间仿佛含著冰冷的微笑，冷笑著这可笑的死尸。（比喻与观感，不让死者做出冷笑动作。）',
}
OMIT_CHAPTER_MARKS = {'0001:0002': '一', '0007:0006': '二', '0014:0002': '三', '0023:0008': '五'}


def reviewed_actions(draft):
    actions = copy.deepcopy(draft['actions'])
    seen = set()
    for action in actions:
        key = ':'.join(action['block_id'].split(':')[-2:])
        if key in seen:
            raise ValueError('DUPLICATE_ACTION')
        seen.add(key)
        if key in OMIT_CHAPTER_MARKS:
            original = re.sub(r'^【[^】]*】', '', action['before'])
            if original != OMIT_CHAPTER_MARKS[key]:
                raise ValueError('CHAPTER_MARK_CHANGED')
            action['text'] = None
            action['note'] = '显式省略小说章节数字，叙事单元标题承担导航；不删除情节或对白。'
        elif key in EDITS:
            action['text'] = EDITS[key]
            action['note'] = ('AGENT逐块对照原文及上下文修订；纠正代词/层次、移除草案抄入的相邻对白或叙述；'
                              '只处理此块，不重复相邻块，不新增内心口播。旧值、原文和未采用草案另存。')
        else:
            if action['note'].startswith('既有'):
                # Only these individually inspected, frozen non-dialogue blocks use this name.
                action['text'] = re.sub(r'｜N\d+(?=】)', '', action['text']).replace('叙述者', '申飞')
            action['text'] = action['text'].replace('\\n', '\n')
            action['note'] = 'AGENT已对照本块及原文复核；非口播层次和不确定语气保留。草案理由：' + action['note']
    if not (set(EDITS) | set(OMIT_CHAPTER_MARKS)) <= seen:
        raise ValueError('REVIEW_BLOCK_MISSING')
    return actions


def validate_actions(state, actions):
    blocks = {b['id']: b for s in state['generation_result']['candidate']['screenplay']['scenes']
              for b in s['blocks'] if b['block_type'] not in ('SCENE_HEADING', 'DIALOGUE')}
    source = {s['id']: s['normalized_text'] for s in state['source_spans']}
    if len(actions) != len(blocks) or len({a['block_id'] for a in actions}) != len(actions):
        raise ValueError('EXACT_ACTION_COVERAGE_REQUIRED')
    for action in actions:
        block = blocks.get(action['block_id'])
        if (not block or block['text'] != action['before'] or block['scene_id'] != action['scene_id']
                or not action['note'] or not action['citations']
                or (action['text'] is not None and not action['text'].strip())):
            raise ValueError('ACTION_BINDING_MISMATCH')
        for citation in action['citations']:
            if (citation['span_id'] not in block['source_span_ids'] or not citation['quote']
                    or citation['quote'] not in source.get(citation['span_id'], '')):
                raise ValueError('SOURCE_CITATION_MISMATCH')


def frozen_checkpoint(state, draft):
    """Archive verification must not require resuming a run with today's prompt."""
    plan = read(DIRECTORY / 'plan.json')
    if plan['authority'] != AUTHORITY:
        raise ValueError('FINAL_AUTHORITY_CHANGED')
    for name, digest in plan['guards'].items():
        if sha(ROOT / name) != digest:
            raise ValueError(f'PARENT_EVIDENCE_CHANGED:{name}')
    identity = {k: state['snapshot'][k] for k in ('project_id', 'run_id', 'source_sha256')}
    if identity != plan['identity']:
        raise ValueError('CHECKPOINT_OWNER_CHANGED')
    return read_checkpoint_evidence(DIRECTORY / 'chapters.sqlite',
        project_id=identity['project_id'], run_id=identity['run_id'],
        expected_source_sha256=identity['source_sha256'], expected_revision=state['revision'],
        expected_checkpoint_sha256=draft['checkpoint_sha256'])


def prepare():
    for name, digest in FROZEN.items():
        if sha(DIRECTORY / name) != digest:
            raise ValueError('FROZEN_INPUT_CHANGED')
    state = read(DIRECTORY / 'delivery/reading-state.json')
    state['source_spans'] = read(DIRECTORY / 'delivery/source-spans.json')
    original_result = copy.deepcopy(state['generation_result'])
    draft = read(DIRECTORY / 'performance-draft.json')
    checkpoint = frozen_checkpoint(state, draft)
    if checkpoint['payload']['generation']['result'] != original_result:
        raise ValueError('CHECKPOINT_CHANGED')
    actions = reviewed_actions(draft)
    validate_actions(state, actions)
    state['performance_review'] = {
        'project_id': state['snapshot']['project_id'], 'run_id': state['snapshot']['run_id'],
        'source_sha256': state['snapshot']['source_sha256'], 'revision': state['revision'],
        'reviewer': 'AGENT',
        'reason': '逐块复核的独立表演副本：人物对白不改；叙述改第三人称，背景、回忆、书信和心理不自动口播。纠正祖母归属，保留原候选及未采用草案。不是人工签收或权威底本认证。',
        'roles': [{'character_id': 'char:natural-guduzhe-structure-probe:0001',
                   'original_name': '我', 'label': '申飞',
                   'reason': '冻结原文第106/114段书信称呼绑定叙述者；只改显示称呼，不新建或合并身份。'}],
        'actions': actions,
    }
    if state['generation_result'] != original_result:
        raise ValueError('CANONICAL_CANDIDATE_CHANGED')
    # Text, speaker and order checks are separate from literal source-citation coverage.
    lines = state['snapshot']['accepted_structure']['dialogues']
    generated = [b for s in original_result['candidate']['screenplay']['scenes'] for b in s['blocks'] if b['line_id']]
    by_id = {d['id']: d for d in lines}
    if [b['line_id'] for b in generated] != [d['id'] for d in lines]:
        raise ValueError('EXACT_LINE_ORDER_REQUIRED')
    narrowed = []
    for block in generated:
        line = by_id[block['line_id']]
        if block['text'] != line['text'] or block['speaker_id'] != line['speaker_id']:
            raise ValueError('LINE_CONTENT_CHANGED')
        if set(block['source_span_ids']) != set(line['source_span_ids']):
            if (line['text'] != '多谢你的好意。'
                    or set(line['source_span_ids']) != {'src:chapter_experiment_txt_74e77b21:0:16', 'src:chapter_experiment_txt_74e77b21:0:17'}
                    or block['source_span_ids'] != ['src:chapter_experiment_txt_74e77b21:0:17']):
                raise ValueError('UNREVIEWED_CITATION_DIFFERENCE')
            narrowed.append({'line_id': line['id'], 'text': line['text'], 'reason': '台词实际位于第17段；原归属兼引16段提示，生成收窄至17段，16段叙述仍保留。'})
    receipt = {
        'kind': 'AGENT_REVIEWED_NATURAL_10K_PERFORMANCE', 'revision': state['revision'],
        'checkpoint_sha256': draft['checkpoint_sha256'], 'frozen_inputs': FROZEN,
        'narrative_decisions': len(actions), 'explicit_block_overrides': len(EDITS),
        'omitted_chapter_marks': len(OMIT_CHAPTER_MARKS), 'dialogue_text_speaker_order': 'PASS',
        'attributed_records': len(lines), 'spoken_records': sum(d['speaker_type'] == 'CHARACTER' for d in lines),
        'nonspoken_records': sum(d['speaker_type'] != 'CHARACTER' for d in lines),
        'reviewed_citation_narrowing': narrowed, 'human_signoff': False, 'published': False,
        'windows_word_acceptance': False, 'new_model_calls': 0,
        'budget': FinalBudget(DIRECTORY / 'budget.sqlite').status(),
        'source_caveats': ['冻结第19段疑有衔接缺文，不据模型记忆补文；不是权威原作版本认证。',
                           '第93段为章节数字四，原候选未引用；其他151段均有引用，不代表语义全自动认证。'],
        'limitations': ['29个顺序叙事单元不是29个物理舞台场景。',
                        '角色稿提供有台词单元及接话上下文；非完整导演调度本，无台词群众仍见全文。',
                        '源文复述、书信和回忆保留为非口播制作资料，不擅自新增画外音或动作。',
                        '原候选存在一处祖母归属错误；只在此独立表演副本纠正，原候选仍供追溯。'],
    }
    return state, receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save', action='store_true')
    args = parser.parse_args()
    state, receipt = prepare()
    if args.save:
        out = DIRECTORY / 'final-performance'
        out.mkdir(mode=0o700, exist_ok=False)
        write(out / 'performance-state.json', state)
        write(out / 'review-receipt.json', receipt)
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

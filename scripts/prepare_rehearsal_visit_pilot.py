"""Offline editorial pilot, not a full-book rewrite or a model generation result."""
import html
import json

from packages.agent.rehearsal_projection import project_rehearsal, state_digest
from scripts.run_natural_10k_final import DIRECTORY

# Explicit choices, not label stripping. None means retained in the companion
# source notes, not erased. Scope is a single visit, not the entire life story.
TEXT = {
    '0008:0001': '内景 · 连殳住处的客厅 · 时间未详',
    '0008:0002': None, '0008:0003': None, '0008:0004': None,
    '0008:0005': None,
    '0008:0006': '连殳接见申飞。',
    '0008:0007': '两间连通的客厅。桌椅之外，排列着书架。',
    '0008:0008': None,
    '0008:0009': '书架上没有多少新书。',
    '0008:0010': '寒暄结束，主客默默相对。',
    '0008:0011': None,
    '0008:0012': '连殳很快吸完一支烟，直到烟蒂快烧到手指，才把它抛到地上。',
    '0009:0001': None,
    '0009:0003': '连殳伸手取第二支烟。',
    '0009:0004': '申飞也取了一支烟，吸着，谈教书和书籍。门外响起喧嚷和脚步声，四个孩子闯进来。',
    '0009:0005': '连殳眼中露出喜色，连忙站起来，向客厅隔壁的房间走去。',
    '0009:0007': '孩子们跟着拥进房里，各自吹着一把口琴跑出来。刚出客厅门便打起来，一个孩子哭了。',
    '0009:0009': '连殳跟在孩子们后面嘱咐。',
    '0009:0011': None,
    '0009:0015': '连殳冷冷地微笑。',
    '0009:0016': None,
}


def build(state):
    scenes = state['generation_result']['candidate']['screenplay']['scenes'][7:9]
    decisions = []
    seen = set()
    for scene in scenes:
        for block in scene['blocks']:
            key = ':'.join(block['id'].split(':')[-2:])
            if block['block_type'] == 'DIALOGUE':
                text = block['text']
                reason = '台词及说话人原样保留。'
            else:
                text = TEXT[key]
                seen.add(key)
                reason = ('明确保留可见动作或空间，不追加对白、心理外化动作。' if text else
                          '本次拜访片段的背景、主观感受或重复提示移入来源说明；不等于全文情节可省略。')
                if key == '0008:0009':
                    reason += '连殳已知申飞失业的背景保留在来源说明，不冒充观众已获知。'
                if key == '0009:0001':
                    reason = '延续同一次客厅拜访，不因分析单元边界强行换场。'
                if key == '0008:0005':
                    reason = '冻结输入的衔接串仅保留供核对，不断言缺文，不写进演员正文。'
            decisions.append({'block_id': block['id'], 'before': block['text'],
                              'route': 'BODY' if text is not None else 'SUPPORT',
                              'text': text, 'reason': reason, 'essential': False})
    if seen != set(TEXT):
        raise ValueError('PILOT_SCOPE_CHANGED')
    plan = {'parent_sha256': state_digest(state), 'scene_ids': [s['id'] for s in scenes],
            'decisions': decisions, 'scope': '拜访片段试排；非全文完整性验收',
            'editor': 'AGENT', 'audience_background_review': 'PENDING_FULL_BOOK_PLAN'}
    return plan, project_rehearsal(state, plan)


def main():
    parent = DIRECTORY / 'final-performance-v3' / 'performance-state.json'
    raw = parent.read_bytes()
    state = json.loads(raw)
    plan, result = build(state)
    out = DIRECTORY / 'rehearsal-visit-pilot-20261203'
    out.mkdir(exist_ok=False)
    (out / 'parent-state.json').write_bytes(raw)
    for name, value in [('plan.json', plan), ('projection.json', result)]:
        (out / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    names = {c['id']: c['canonical_name'] for c in state['snapshot']['accepted_structure']['characters']}
    names.update({r['character_id']: r['label'] for r in state['performance_review']['roles']})
    lines = ['孤独者 · 拜访片段试排稿', '局部编辑样例，非全文最终稿；未经实际排练验收。', '']
    rendered = []
    for row in result['body']:
        text = row['text']
        kind = row['kind']
        if kind == 'DIALOGUE':
            speaker = names[row['speaker_id']] + '：'
            lines.extend([speaker, text, ''])
            rendered.append(f'<div class="turn"><p class="speaker">{html.escape(speaker)}</p>'
                            f'<p class="dialogue">{html.escape(text)}</p></div>')
        else:
            lines.extend([text, ''])
            rendered.append(f'<p class="action">{html.escape(text)}</p>')
    (out / '拜访片段-排练正文.txt').write_text('\n'.join(lines))
    notes = ['拜访片段 · 来源与改编说明',
             '背景未自动变为字幕或旁白。本片段不证明全文的情节、因果和人物弧线完整。',
             '全文阶段仍须安排：失业后接近、连殳对失意者的态度、书信等关键背景如何让观众获知。']
    for row in result['appendix']:
        notes.extend(['', row['block_id'], '原候选：' + row['original'],
                      '去向：' + row['route'], '理由：' + row['reason']])
    (out / '拜访片段-来源说明.txt').write_text('\n'.join(notes))
    page = '''<!doctype html><meta charset="utf-8"><title>拜访片段试排稿</title>
<style>body{max-width:760px;margin:40px auto;padding:24px;line-height:1.8}
.speaker{font-family:SimHei,sans-serif;font-weight:bold;margin-bottom:0}
.dialogue{font-family:SimSun,serif;margin-top:0;margin-bottom:1.8em}
.action{font-family:KaiTi,serif}.turn{break-inside:avoid}</style>
<h1>孤独者 · 拜访片段试排稿</h1><p>局部编辑样例，非全文最终稿；待排练验收。</p>'''
    (out / '拜访片段-排练正文.html').write_text(page + '\n'.join(rendered))
    print(json.dumps({'output': str(out), 'status': result['status'],
                      'body_blocks': len(result['body']), 'mapped_blocks': len(result['appendix']),
                      'model_requests': 0}, ensure_ascii=False))


if __name__ == '__main__':
    main()

"""Frozen-source full rehearsal draft; explicit choices, no paid calls or publication."""
import hashlib
import html
import json

from packages.agent.rehearsal_projection import project_rehearsal, state_digest
from scripts.rehearsal_full_choices import HEADINGS, TEXT
from scripts.run_natural_10k_final import DIRECTORY

PARENT = DIRECTORY / 'final-performance-v3' / 'performance-state.json'
PARENT_SHA = 'd84ad392de61b4d0339da5604e99b3610863e2b1abf9bf49488f4f4c52003676'
OUT = DIRECTORY / 'rehearsal-full-draft-20261203'
LIMITS = [
    '独立编辑试排稿，不是模型一次生成结果，也未替换系统默认导出。',
    '字幕和书信投影是本版明确选择的呈现手段，不新增旁白角色；现场须有相应显示条件。',
    '原有76条人物对白的文本、归属、先后顺序不变；信中第一人称是投影原文，不是现场角色发言。',
    '书信15个来源段全部保留为逐段投影；是否过长、能否读完仍需排练计时，未宣称适合固定演出时长。',
    '压缩了评论、推测及部分人物背景；逐块映射不等于原作主题、全部信息或完整语义无损。',
    '商议、寒暄等原文未给出台词的言语动作仍采用动作概述，不擅造台词；正式排演需决定默剧处理。',
    '原始模型的校验报告只评原候选；本稿仅做绑定、来源和台词保留检查，等待全文内容与Word实机验收。',
]


def build(state):
    scenes = state['generation_result']['candidate']['screenplay']['scenes']
    if len(scenes) != 29:
        raise ValueError('FULL_SCOPE_CHANGED')
    spans = {s['id']: s.get('normalized_text') or s['original_text'] for s in state['source_spans']}
    decisions, seen, letters = [], set(), []
    for scene in scenes:
        for block in scene['blocks']:
            key = ':'.join(block['id'].split(':')[-2:])
            unit, ordinal = map(int, key.split(':'))
            kind = block['block_type']
            essential = False
            if kind == 'DIALOGUE':
                text = block['text']
                reason = '原台词、说话人及轮次保留。'
                essential = True
            elif kind == 'SCENE_HEADING':
                text = HEADINGS[unit]
                reason = '明确场景或时间层次；同次事件的分析单元连接，不按单元强行换场。'
            elif unit == 22:
                span_id = f'src:chapter_experiment_txt_74e77b21:0:{ordinal + 104}'
                if span_id not in block['source_span_ids']:
                    raise ValueError('LETTER_SOURCE_BINDING')
                text = '书信投影：' + spans[span_id]
                reason = '投影冻结书信原段，不再以第三人称长篇解释；不新增现场对白或画外音。'
                essential = True
                letters.append({'block_id': block['id'], 'span_id': span_id, 'text': spans[span_id]})
            else:
                text = TEXT[key]
                seen.add(key)
                essential = bool(text and '字幕' in text)
                reason = ('基于绑定原文，压缩为可见动作、空间或明确字幕；不是自动抽取。' if text else
                          '移出表演正文，原内容留在来源附件；属于有损改编，不冒称观众已经获知。')
            decisions.append({'block_id': block['id'], 'before': block['text'],
                              'route': 'BODY' if text is not None else 'SUPPORT',
                              'text': text, 'reason': reason, 'essential': essential})
    if seen != set(TEXT) or len(letters) != 15:
        raise ValueError(f'UNACCOUNTED_BLOCKS:{set(TEXT) ^ seen}')
    plan = {'parent_sha256': state_digest(state), 'scene_ids': [s['id'] for s in scenes],
            'decisions': decisions, 'editor': 'AGENT', 'limitations': LIMITS,
            'presentation': {'background': 'ON_SCREEN_CARDS', 'letter': 'EXACT_SOURCE_PROJECTION',
                             'new_voiceover': False}, 'letter_bindings': letters}
    projection = project_rehearsal(state, plan)
    original = [(b['id'], b.get('speaker_id'), b['text']) for s in scenes for b in s['blocks']
                if b['block_type'] == 'DIALOGUE']
    actual = [(b['block_id'], b['speaker_id'], b['text']) for b in projection['body']
              if b['kind'] == 'DIALOGUE']
    if original != actual or len(actual) != 76:
        raise ValueError('DIALOGUE_CHANGED')
    projection['limitations'] = LIMITS
    return plan, projection


def documents(state, projection):
    names = {c['id']: c['canonical_name'] for c in state['snapshot']['accepted_structure']['characters']}
    names.update({r['character_id']: r['label'] for r in state['performance_review']['roles']})
    cues = {c['block_id']: c for c in state.get('delivery_dialogue_cues', [])}
    full = [{'text': '孤独者 · 全文试排稿', 'heading': 'title'},
            {'text': '独立改编初稿；字幕与书信投影均有意安排，非口播。待全文内容与实际排演验收。'}]
    sections, current = [], None
    for row in projection['body']:
        if row['kind'] == 'SCENE_HEADING':
            current = {'heading': row['text'], 'entries': []}
            sections.append(current)
            full.append({'text': row['text'], 'heading': 'section'})
            continue
        if current is None:
            raise ValueError('MISSING_HEADING')
        entry = []
        if row['kind'] == 'DIALOGUE':
            if row['block_id'] in cues:
                if cues[row['block_id']]['before'] != row['text']:
                    raise ValueError('STALE_QUOTATION_CUE')
                entry.append({'text': '祖母转引连殳生前的话，仍由祖母说。', 'kind': 'cue'})
            entry.extend([{'text': names[row['speaker_id']], 'kind': 'speaker'},
                          {'text': row['text'], 'kind': 'dialogue'}])
        else:
            # Split only explicitly authored display instructions, not novel prose.
            entry.extend({'text': line, 'kind': 'narrative'} for line in row['text'].split('\n'))
        current['entries'].append((row, entry))
        full.extend(entry)
    docs = [{'name': '孤独者-全文试排稿', 'paragraphs': full}]
    for character_id in dict.fromkeys(r['speaker_id'] for r in projection['body'] if r['kind'] == 'DIALOGUE'):
        role = [{'text': f'{names[character_id]} · 角色试排稿', 'heading': 'title'},
                {'text': '台词、上一句对手台词及间隔动作；完整调度、字幕与书信投影参见全文。'}]
        for section in sections:
            entries = section['entries']
            if not any(r['kind'] == 'DIALOGUE' and r['speaker_id'] == character_id for r, _ in entries):
                continue
            role.append({'text': section['heading'], 'heading': 'section'})
            previous, context = None, []
            for row, paragraphs in entries:
                if row['kind'] != 'DIALOGUE':
                    context.extend(paragraphs)
                    continue
                if row['speaker_id'] == character_id:
                    if previous and previous['speaker_id'] != character_id:
                        role.append({'text': f'接话提示（{names[previous["speaker_id"]]}）：{previous["text"]}', 'kind': 'cue'})
                    role.extend(context)
                    role.extend(paragraphs)
                previous, context = row, []
            role.extend(context)
        docs.append({'name': f'角色试排稿-{names[character_id]}', 'paragraphs': role})
    return docs


def main():
    raw = PARENT.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PARENT_SHA:
        raise ValueError('UNREVIEWED_PARENT')
    state = json.loads(raw)
    plan, projection = build(state)
    docs = documents(state, projection)
    OUT.mkdir(exist_ok=False)
    (OUT / 'parent-state.json').write_bytes(raw)
    for name, value in [('plan.json', plan), ('projection.json', projection), ('documents.json', docs)]:
        (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for document in docs:
        lines, parts = [], []
        for p in document['paragraphs']:
            text = p['text'] + ('：' if p.get('kind') == 'speaker' else '')
            lines.append(text)
            tag = 'h1' if p.get('heading') == 'title' else 'h2' if p.get('heading') else 'p'
            parts.append(f'<{tag} class="{p.get("kind", "")}">{html.escape(text)}</{tag}>')
        (OUT / (document['name'] + '.txt')).write_text('\n\n'.join(lines), encoding='utf-8')
        css = ('body{max-width:800px;margin:40px auto;padding:24px;line-height:1.8}'
               '.speaker{font-family:SimHei,sans-serif;font-weight:bold;margin-bottom:0;break-after:avoid}'
               '.dialogue{font-family:SimSun,serif;margin-top:0;margin-bottom:1.8em}'
               '.narrative,.cue{font-family:KaiTi,serif}h2{break-after:avoid}')
        (OUT / (document['name'] + '.html')).write_text(
            '<!doctype html><meta charset="utf-8"><title>' + html.escape(document['name'])
            + '</title><style>' + css + '</style>' + '\n'.join(parts), encoding='utf-8')
    notes = ['全文试排稿 · 改编与来源说明', *LIMITS]
    actions = {a['block_id']: a for a in state['performance_review']['actions']}
    for row in projection['appendix']:
        notes.extend(['', row['block_id'], '去向：' + row['route'],
                      '原候选：' + row['original'], '本稿：' + (row['text'] or '移入本附件'),
                      '说明：' + row['reason'], '来源段：' + ', '.join(row['source_span_ids'])])
        if row['block_id'] in actions:
            for citation in actions[row['block_id']]['citations']:
                notes.append('原文依据：' + citation['quote'])
    (OUT / '改编与来源说明.txt').write_text('\n'.join(notes), encoding='utf-8')
    receipt = {'status': projection['status'], 'parent_sha256': PARENT_SHA,
               'mapped_blocks': len(projection['appendix']), 'body_blocks': len(projection['body']),
               'spoken_dialogues': 76, 'exact_letter_paragraphs': 15, 'documents': len(docs),
               'model_requests': 0, 'human_signoff': False, 'windows_word_verified': False,
               'semantic_certified': False, 'published': False}
    (OUT / 'receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(receipt, ensure_ascii=False))


if __name__ == '__main__':
    main()

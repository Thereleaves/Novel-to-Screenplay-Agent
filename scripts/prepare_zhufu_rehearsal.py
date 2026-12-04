"""Free, explicitly edited reading draft; immutable candidate, no provider calls."""
from __future__ import annotations

import copy
import hashlib
import html
import json

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.rehearsal_projection import project_rehearsal, state_digest
from packages.agent.rehearsal_rolebook import render_rolebooks
from scripts.audit_narrative_coverage import audit
from scripts.recover_holdout_generation_order import DEST as PARENT
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import ROOT, read, sha
from scripts.zhufu_rehearsal_choices import CUES, HEADINGS, ROLE_SCENES, SPECIAL_REASONS, TEXT

PREVIOUS = ROOT / 'data/real_acceptance/zhufu-rehearsal-draft-20261204'
OUT = ROOT / 'data/real_acceptance/zhufu-rehearsal-v2-20261204'
PARENT_MANIFEST_SHA = 'fe2e609795d8628193fdd0fee10e45c5608402f80d6673c6ada0f0842e37039d'
STATE_SHA = 'cb4c1f7b882b64074b983ec55f6cb77ca6998850b5aab84c6ae8d60b28d82d7d'
LIMITS = [
    '《祝福》独立编辑阅读／试排初稿；32个分析片段不等于32个物理舞台场景。',
    '保留70条原候选人物台词的文字、归属、顺序；人物称呼“返乡客”对应原文“我”，不是新增角色。',
    '本稿明确选择字幕呈现部分背景和转述，不默认加入旁白或画外音；实际演出需要字幕条件及计时。',
    '对原候选137个非对白块逐一压缩、分流或保留；这是有损改编，不宣称主题、信息与语义完整无损。',
    '原文没有直接台词的寒暄、告知等保留为言语动作概述；正式排演尚需安排，不擅自补写台词。',
    '往事、转述、重复讲述和时间跳跃保留明确界限；神鬼言论为人物观点，不是客观事实。',
    '原候选校验结论不适用于本稿；另附本稿台词、来源去向和字面覆盖检查，均不是人工内容签收。',
    '保留原文用字，不自动现代化台词；本样例9173非空白字符，不是新的万字以上容量证明。',
    'Word仅做OOXML文本与样式检查，尚未在Windows Word实际验证分页，也未作舞台排演验收。',
    ('角色稿按显式场次关联保留全部场内动作与对手台词；对手台词只供接戏，不由本角色朗读。'
     '群体角色及未单列的临时人物仍需导演安排；角色关联不是逐时刻在场证明。'),
]


def verify_previous():
    archive = PREVIOUS.parent / '祝福-全文试排初稿-20261204.zip'
    if sha(archive) != 'af4f431338e2a42a8386b09a91c4298583f16688269f58c988a69fb5f3a62584':
        raise ValueError('PREVIOUS_ARCHIVE_CHANGED')
    for name, expected in read(PREVIOUS / 'manifest.json')['files'].items():
        if not (PREVIOUS / name).resolve().is_relative_to(PREVIOUS.resolve()) or sha(PREVIOUS / name) != expected:
            raise ValueError('PREVIOUS_PACKAGE_CHANGED')


def load_parent():
    if sha(PARENT / 'manifest.json') != PARENT_MANIFEST_SHA:
        raise ValueError('UNREVIEWED_PARENT_MANIFEST')
    manifest = read(PARENT / 'manifest.json')
    if any('/' in n or '\\' in n or sha(PARENT / n) != h for n, h in manifest.items()):
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    checkpoint = read(PARENT / 'checkpoint.json')
    run = ChapterAnalysisSession.from_checkpoint(checkpoint)
    state = {'snapshot': read(PARENT / 'snapshot.json'),
             'generation_result': read(PARENT / 'generation.json'),
             'source_spans': checkpoint['payload']['spans']}
    if run.snapshot() != state['snapshot'] or run.generation_result() != state['generation_result']:
        raise ValueError('PARENT_REPLAY_CHANGED')
    if state_digest(state) != STATE_SHA:
        raise ValueError('UNREVIEWED_PARENT_STATE')
    return state


def build(state):
    if state_digest(state) != STATE_SHA:
        raise ValueError('UNREVIEWED_PARENT_STATE')
    scenes = state['generation_result']['candidate']['screenplay']['scenes']
    spans = {s['id']: s.get('normalized_text') or s['original_text'] for s in state['source_spans']}
    decisions, cues, used, headings = [], [], set(), set()
    for i, scene in enumerate(scenes, 1):
        for j, block in enumerate(scene['blocks']):
            key, kind = f'{i}:{j}', block['block_type']
            if kind == 'DIALOGUE':
                text, reason = block['text'], '原台词、原归属与顺序不变。'
            elif kind == 'SCENE_HEADING':
                text, reason = HEADINGS[i], '显式标出时间层次；相邻分析片段不强制换景。'
                headings.add(i)
            else:
                text = TEXT[key]
                used.add(key)
                reason = SPECIAL_REASONS.get(key) or (
                    '依据所引原文，压缩为具名动作、表演提示或明确字幕；不新增人物台词。'
                    if text else '移至改编附件，非台词；这是有损分流，不代表观众已获知该信息。')
            decisions.append({'block_id': block['id'], 'before': block['text'],
                              'route': 'BODY' if text else 'SUPPORT', 'text': text,
                              'reason': reason, 'essential': kind == 'DIALOGUE'})
            if key in CUES:
                cue = CUES[key]
                sid = f'src:chapter_experiment_txt_3278f42c:0:{cue["source_index"]}'
                if kind != 'DIALOGUE' or sid not in block['source_span_ids'] or cue['quote'] not in spans[sid]:
                    raise ValueError('CUE_NOT_SOURCE_BOUND')
                cues.append({**cue, 'after_block_id': block['id'], 'source_span_id': sid,
                             'reason': '补回候选遗漏的说话提示，作为舞台提示，不改台词正文。'})
    if used != set(TEXT) or headings != set(HEADINGS) or len(cues) != len(CUES):
        raise ValueError('UNACCOUNTED_EDITORIAL_CHOICES')
    plan = {'parent_sha256': state_digest(state), 'scene_ids': [s['id'] for s in scenes],
            'decisions': decisions, 'editor': 'AGENT', 'limitations': LIMITS, 'cues': cues,
            'presentation': {'background': 'EXPLICIT_CAPTIONS', 'new_voiceover': False},
            'role_labels': {'char:holdout-zhufu:0001': '返乡客（原文“我”）'},
            'special_reasons': SPECIAL_REASONS}
    projection = project_rehearsal(state, plan)
    if set(ROLE_SCENES) != set(range(1, len(scenes) + 1)):
        raise ValueError('ROLE_SCOPE_INCOMPLETE')
    present = {r['block_id'] for r in projection['body']}
    plan['role_scope'] = []
    for i, scene in enumerate(scenes, 1):
        ids, reason = ROLE_SCENES[i]
        rows = [b for b in scene['blocks'] if b['id'] in present]
        plan['role_scope'].append({'scene_id': scene['id'], 'heading_block_id': rows[0]['id'],
            'block_ids': [b['id'] for b in rows],
            'source_span_ids': list(dict.fromkeys(sid for b in rows for sid in b['source_span_ids'])),
            'character_ids': [f'char:holdout-zhufu:{n:04d}' for n in ids], 'reason': reason})
    plan['role_scope_kind'] = 'EXPLICIT_REHEARSAL_ASSOCIATION_NOT_CONTINUOUS_PRESENCE'
    return plan, projection


def documents(state, plan, projection):
    names = {c['id']: c['canonical_name'] for c in state['snapshot']['accepted_structure']['characters']}
    names.update(plan['role_labels'])
    cues = {c['after_block_id']: c['text'] for c in plan['cues']}
    full = [{'text': '祝福 · 全文试排稿 v2', 'heading': 'title'},
                         {'text': '独立有损改编；字幕不口播；往事中的转述不演成当前事实。'}]
    for row in projection['body']:
        if row['kind'] == 'SCENE_HEADING':
            full.append({'text': row['text'], 'heading': 'section'})
            continue
        if row['kind'] == 'DIALOGUE':
            entry = [{'text': names[row['speaker_id']], 'kind': 'speaker'},
                     {'text': row['text'], 'kind': 'dialogue'}]
        else:
            entry = [{'text': line, 'kind': 'narrative'} for line in row['text'].split('\n')]
        if row['block_id'] in cues:
            entry.append({'text': cues[row['block_id']], 'kind': 'narrative'})
        full.extend(entry)
    return [{'name': '祝福-全文试排稿-v2', 'paragraphs': full},
            *render_rolebooks(projection, plan['role_scope'], names, plan['cues'])]


def inspect(state, plan, projection, docs):
    # Audit the edited BODY, not the previous candidate. SUPPORT remains traceable
    # but must not be counted as audience-visible coverage.
    generated = copy.deepcopy(state['generation_result'])
    by_id = {d['block_id']: d for d in plan['decisions']}
    before = []
    for scene in generated['candidate']['screenplay']['scenes']:
        retained = []
        for block in scene['blocks']:
            if block['block_type'] == 'DIALOGUE':
                before.append((block['id'], block['speaker_id'], block['text']))
            decision = by_id[block['id']]
            if decision['route'] == 'BODY':
                retained.append({**block, 'text': decision['text']})
        scene['blocks'] = retained
    after = [(b['block_id'], b['speaker_id'], b['text']) for b in projection['body'] if b['kind'] == 'DIALOGUE']
    if before != after or len(after) != 70:
        raise ValueError('DIALOGUE_CHANGED')
    literal = audit(state['source_spans'], state['snapshot']['accepted_structure'], generated)
    headings = {b['id'] for s in state['generation_result']['candidate']['screenplay']['scenes']
                for b in s['blocks'] if b['block_type'] == 'SCENE_HEADING'}
    mapped = []
    for span in state['source_spans']:
        rows = [r for r in projection['appendix'] if span['id'] in r['source_span_ids']
                and r['block_id'] not in headings]
        mapped.append({'source_span_id': span['id'], 'body_block_ids': [r['block_id'] for r in rows if r['route'] == 'BODY'],
                       'support_block_ids': [r['block_id'] for r in rows if r['route'] == 'SUPPORT'],
                       'meaning_complete': None})
    names = {c['id']: c['canonical_name'] for c in state['snapshot']['accepted_structure']['characters']}
    names.update(plan['role_labels'])

    def pairs(doc):
        paragraphs = doc['paragraphs']
        result = []
        for i, p in enumerate(paragraphs):
            if p.get('kind') == 'dialogue':
                if i == 0 or paragraphs[i - 1].get('kind') != 'speaker':
                    raise ValueError('MISSING_DOCUMENT_SPEAKER')
                result.append((paragraphs[i - 1]['text'], p['text']))
        return result

    if pairs(docs[0]) != [(names[r[1]], r[2]) for r in before]:
        raise ValueError('DOCUMENT_DIALOGUE_CHANGED')
    expected_roles = render_rolebooks(projection, plan['role_scope'], names, plan['cues'])
    if [d.get('character_id') for d in docs[1:]] != [d['character_id'] for d in expected_roles]:
        raise ValueError('ROLE_SET_CHANGED')
    for doc in docs[1:]:
        expected = [(names[r[1]], r[2]) for r in before if r[1] == doc['character_id']]
        if pairs(doc) != expected:
            raise ValueError('ROLE_DIALOGUE_CHANGED')
    if docs[1:] != expected_roles:
        raise ValueError('ROLE_CONTEXT_CHANGED')
    report = {'status': 'EDITORIAL_REVIEW_REQUIRED', 'revision': 'v2', 'model_calls': 0,
              'role_context_matches_scope': True, 'rolebooks': len(expected_roles),
              'silent_rolebooks': sum(not any(p.get('kind') == 'dialogue' for p in d['paragraphs'])
                                      for d in expected_roles), 'source_paragraphs': len(mapped),
              'mapped_blocks': len(projection['appendix']), 'body_blocks': len(projection['body']),
              'support_blocks': sum(d['route'] == 'SUPPORT' for d in plan['decisions']),
              'spoken_dialogues': len(after), 'spoken_text_owner_order_exact': before == after,
              'all_source_paragraphs_have_trace': all(r['body_block_ids'] or r['support_block_ids'] for r in mapped),
              'source_dispositions': mapped, 'restored_source_cues': plan['cues'],
              'literal_coverage_status': literal['status'], 'literal_paragraph_counts': literal['paragraph_counts'],
              'semantic_certified': False, 'human_signoff': False, 'windows_word_verified': False,
              'published': False, 'limitations': LIMITS,
              'literal_scope': 'Edited BODY only; two separately bound direction cues are listed above. '
                               'References and exact dialogue checks do not certify narrative completeness.'}
    return report, literal


def main():
    verify_previous()
    state = load_parent()
    plan, projection = build(state)
    docs = documents(state, plan, projection)
    report, literal = inspect(state, plan, projection, docs)
    previous_plan = read(PREVIOUS / 'plan.json')
    changes = [{'block_id': old['block_id'], 'before': old['text'], 'after': new['text']}
               for old, new in zip(previous_plan['decisions'], plan['decisions'], strict=True)
               if old['text'] != new['text']]
    if len(changes) != 2:
        raise ValueError('UNEXPECTED_EDITORIAL_DELTA')
    OUT.mkdir(mode=0o700, exist_ok=False)
    for name, value in [('parent-state.json', state), ('plan.json', plan), ('projection.json', projection),
                        ('documents.json', docs), ('report.json', report), ('edited-body-literal-coverage.json', literal)]:
        write(OUT / name, value)
    write(OUT / 'revision-changes.json', {'revision': 'v2', 'body_changes': changes,
        'rolebook_change': 'Explicit scene associations, all directions and opponent context retained in order.',
        'default_model_generation_changed': False, 'model_calls': 0})
    notes = ['《祝福》改编与来源说明', *LIMITS, '',
             '第14段原文“自己想”明确限定为返乡客心理；未作为事实或新对白。',
             '正文中未补写的言语动作须由导演处理；不得把转述或神鬼恐吓理解为作者认定的事实。']
    for row in projection['appendix']:
        notes.extend(['', row['block_id'], '去向：' + row['route'], '原候选：' + row['original'],
                      '本稿：' + (row['text'] or '移入本附件'), '依据：' + row['reason'],
                      '来源：' + ', '.join(row['source_span_ids'])])
    (OUT / '改编与来源说明.txt').write_text('\n'.join(notes), encoding='utf-8')
    for doc in docs:
        lines, parts = [], []
        for p in doc['paragraphs']:
            text = p['text'] + ('：' if p.get('kind') == 'speaker' else '')
            lines.append(text)
            tag = 'h1' if p.get('heading') == 'title' else 'h2' if p.get('heading') else 'p'
            parts.append(f'<{tag} class="{p.get("kind", "")}">{html.escape(text)}</{tag}>')
        (OUT / (doc['name'] + '.txt')).write_text('\n\n'.join(lines), encoding='utf-8')
        css = ('body{max-width:800px;margin:40px auto;padding:24px;line-height:1.8}'
               '.speaker{font-family:SimHei,sans-serif;font-weight:bold;margin-bottom:0;break-after:avoid}'
               '.dialogue{font-family:SimSun,serif;margin-top:0;margin-bottom:1.8em}'
               '.narrative,.cue{font-family:KaiTi,serif}h2{break-after:avoid}')
        (OUT / (doc['name'] + '.html')).write_text('<!doctype html><meta charset="utf-8"><title>'
            + html.escape(doc['name']) + '</title><style>' + css + '</style>' + '\n'.join(parts), encoding='utf-8')
    # Frozen source and candidate are embedded, so evidence is available without
    # access to the old experiment's DB, network, or model credentials.
    write(OUT / 'provenance.json', {'parent_state_sha256': state_digest(state),
          'parent_state_file_sha256': sha(OUT / 'parent-state.json'),
          'source_sha256': hashlib.sha256(''.join(s.get('normalized_text') or s['original_text']
                                                 for s in state['source_spans']).encode()).hexdigest(),
          'source_digest_definition': 'UTF-8 concatenation of normalized_text or original_text, in frozen span order',
          'historical_parent_manifest_sha256': PARENT_MANIFEST_SHA,
          'historical_manifest_note': 'Locator only; portable verification uses the embedded parent-state.json.',
          'model_calls': 0})
    load_parent()  # Confirm no parent evidence changed during export.
    verify_previous()
    print(json.dumps({k: v for k, v in report.items() if k != 'source_dispositions'}, ensure_ascii=False))


if __name__ == '__main__':
    main()

"""Portable stdlib verification, not semantic or Windows pagination approval."""
import hashlib
import importlib.util
import json
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify(root):
    def require(condition, message):
        if not condition:
            raise ValueError(message)

    def read(name):
        return json.loads((root / name).read_text(encoding='utf-8'))

    manifest = read('manifest.json')['files']
    actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()
              and p != root / 'manifest.json' and '__pycache__' not in p.parts}
    require(set(manifest) == actual, 'FILE_SET_CHANGED')
    for name, expected in manifest.items():
        path = root / name
        require(not path.is_symlink() and path.resolve().is_relative_to(root.resolve()), 'UNSAFE_PATH')
        require(digest(path.read_bytes()) == expected, f'HASH_CHANGED:{name}')
    state, plan, projection = read('parent-state.json'), read('plan.json'), read('projection.json')
    bound = digest(json.dumps(state, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode())
    require(bound == plan['parent_sha256'] == projection['parent_sha256'], 'PARENT_BINDING')
    provenance = read('provenance.json')
    require(bound == provenance['parent_state_sha256'], 'PROVENANCE_STATE_BINDING')
    require(digest((root / 'parent-state.json').read_bytes()) == provenance['parent_state_file_sha256'],
            'PARENT_FILE_BINDING')
    spans = {s['id']: s.get('normalized_text') or s['original_text'] for s in state['source_spans']}
    require(len(spans) == 109 and digest(''.join(spans.values()).encode()) == provenance['source_sha256'],
            'FROZEN_SOURCE_BINDING')
    scenes = state['generation_result']['candidate']['screenplay']['scenes']
    require(plan['scene_ids'] == [s['id'] for s in scenes] and len(scenes) == 32, 'SCENE_SCOPE')
    blocks = [b for s in scenes for b in s['blocks']]
    require(len(blocks) == len(plan['decisions']) == len(projection['appendix']) == 239, 'BLOCK_SCOPE')
    body = []
    for block, decision, appendix in zip(blocks, plan['decisions'], projection['appendix'], strict=True):
        require(block['id'] == decision['block_id'] == appendix['block_id'], 'BLOCK_BINDING')
        require(block['text'] == decision['before'] == appendix['original'], 'ORIGINAL_BINDING')
        require(block['source_span_ids'] == appendix['source_span_ids'], 'CITATIONS_CHANGED')
        require(block['scene_id'] == appendix['scene_id'], 'SCENE_BINDING')
        require(decision['reason'] == appendix['reason'] and bool(decision['reason'].strip()), 'REASON_BINDING')
        require(decision['route'] == appendix['route'] and decision['text'] == appendix['text'], 'DISPOSITION')
        require(decision['route'] in {'BODY', 'SUPPORT'}, 'UNRESOLVED_BLOCK')
        if decision['route'] == 'BODY':
            require(isinstance(decision['text'], str) and bool(decision['text'].strip()), 'EMPTY_BODY')
            body.append({'block_id': block['id'], 'kind': block['block_type'],
                         'speaker_id': block.get('speaker_id'), 'text': decision['text']})
        else:
            require(decision['text'] is None and not decision['essential'], 'REMOVED_ESSENTIAL')
        if block['block_type'] == 'DIALOGUE':
            require(decision['route'] == 'BODY' and decision['text'] == block['text'], 'DIALOGUE_CHANGED')
    require(body == projection['body'], 'PROJECTION_CHANGED')
    require(projection['status'] == 'EDITORIAL_REVIEW_REQUIRED' and not projection['unresolved'], 'STATUS')
    require(projection['semantic_certified'] is False and projection['published'] is False, 'OVERCLAIM')
    for cue in plan['cues']:
        block = next(b for b in blocks if b['id'] == cue['after_block_id'])
        require(cue['source_span_id'] in block['source_span_ids']
                and cue['quote'] in spans[cue['source_span_id']], 'CUE_SOURCE')
    names = {c['id']: c['canonical_name'] for c in state['snapshot']['accepted_structure']['characters']}
    names.update(plan['role_labels'])
    dialogues = [(b['speaker_id'], names[b['speaker_id']], b['text']) for b in blocks
                 if b['block_type'] == 'DIALOGUE']
    require(len(dialogues) == 70, 'DIALOGUE_COUNT')
    docs = read('documents.json')
    if __package__:
        from packages.agent.rehearsal_rolebook import render_rolebooks
    else:
        # -I removes the script directory from sys.path. Load only the exact
        # bundled stdlib-only helper, whose bytes were checked above.
        spec = importlib.util.spec_from_file_location('rehearsal_rolebook', root / 'rehearsal_rolebook.py')
        module = importlib.util.module_from_spec(spec)
        previous = sys.dont_write_bytecode
        try:
            sys.dont_write_bytecode = True
            spec.loader.exec_module(module)
        finally:
            sys.dont_write_bytecode = previous
        render_rolebooks = module.render_rolebooks
    expected_roles = render_rolebooks(projection, plan['role_scope'], names, plan['cues'])
    require([d.get('character_id') for d in docs[1:]] == [d['character_id'] for d in expected_roles], 'ROLE_SET')
    require(docs[1:] == expected_roles, 'ROLE_CONTEXT_CHANGED')
    expected_paragraphs = []
    cue_text = {c['after_block_id']: c['text'] for c in plan['cues']}
    for row in body:
        if row['kind'] == 'SCENE_HEADING':
            expected_paragraphs.append({'text': row['text'], 'heading': 'section'})
        elif row['kind'] == 'DIALOGUE':
            expected_paragraphs.extend([{'text': names[row['speaker_id']], 'kind': 'speaker'},
                                        {'text': row['text'], 'kind': 'dialogue'}])
        else:
            expected_paragraphs.extend({'text': t, 'kind': 'narrative'} for t in row['text'].split('\n'))
        if row['block_id'] in cue_text:
            expected_paragraphs.append({'text': cue_text[row['block_id']], 'kind': 'narrative'})
    require(docs[0]['paragraphs'][2:] == expected_paragraphs, 'FULL_DOCUMENT_PROJECTION')
    for index, doc in enumerate(docs):
        paragraphs = doc['paragraphs']
        pairs = []
        for i, p in enumerate(paragraphs):
            if p.get('kind') == 'dialogue':
                require(i > 0 and paragraphs[i - 1].get('kind') == 'speaker', 'MISSING_SPEAKER')
                pairs.append((paragraphs[i - 1]['text'], p['text']))
        require(pairs == [(speaker, text) for cid, speaker, text in dialogues
                          if index == 0 or cid == doc['character_id']], 'DOC_DIALOGUE')
        with zipfile.ZipFile(root / 'word' / (doc['name'] + '.docx')) as archive:
            xml = ET.fromstring(archive.read('word/document.xml'))
        ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        xml_paras = xml.findall('./w:body/w:p', ns)
        require([''.join(t.text or '' for t in p.findall('.//w:t', ns)) for p in xml_paras]
                == [p['text'] + ('：' if p.get('kind') == 'speaker' else '') for p in paragraphs], 'DOCX_TEXT')
        for p, x in zip(paragraphs, xml_paras, strict=True):
            if p.get('kind') == 'speaker':
                require(x.find('./w:pPr/w:keepNext', ns) is not None, 'SPEAKER_KEEP_NEXT')
            if p.get('kind') == 'dialogue':
                spacing = x.find('./w:pPr/w:spacing', ns)
                require(spacing is not None and spacing.get('{' + ns['w'] + '}after') == '360', 'DIALOGUE_GAP')
            font = {'speaker': '黑体', 'dialogue': '宋体', 'narrative': '楷体', 'cue': '楷体'}.get(p.get('kind'))
            if font:
                fonts = x.findall('.//w:rFonts', ns)
                require(bool(fonts) and all(f.get('{' + ns['w'] + '}eastAsia') == font for f in fonts),
                        'PARAGRAPH_FONT')
    report = read('report.json')
    require(report['model_calls'] == 0 and report['spoken_text_owner_order_exact'], 'REPORT')
    require(report['role_context_matches_scope'] is True and report['rolebooks'] == len(expected_roles),
            'ROLE_REPORT')
    for field in ('semantic_certified', 'human_signoff', 'windows_word_verified', 'published'):
        require(report[field] is False, 'REPORT_OVERCLAIM')
    return {'integrity': 'PASS', 'source_paragraphs': len(spans), 'block_mappings': len(blocks),
            'spoken_dialogues': len(dialogues), 'documents': len(docs),
            'semantic_certified': False, 'windows_word_verified': False}


if __name__ == '__main__':
    print(json.dumps(verify(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent), ensure_ascii=False))

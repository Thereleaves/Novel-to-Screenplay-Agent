"""Portable stdlib package checks. Not a semantic or Windows layout certification."""
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify(root):
    def read(name):
        return json.loads((root / name).read_text(encoding='utf-8'))

    manifest = read('manifest.json')
    actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()
              and p.name != 'manifest.json' and '__pycache__' not in p.parts}
    assert actual == set(manifest['files']), 'FILE_SET'
    for name, digest in manifest['files'].items():
        assert sha((root / name).read_bytes()) == digest, f'HASH:{name}'
    state, plan, projection = read('parent-state.json'), read('plan.json'), read('projection.json')
    canonical = json.dumps(state, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    assert plan['parent_sha256'] == projection['parent_sha256'] == sha(canonical), 'PARENT_BINDING'
    assert read('receipt.json')['parent_sha256'] == sha((root / 'parent-state.json').read_bytes())
    scenes = state['generation_result']['candidate']['screenplay']['scenes']
    assert plan['scene_ids'] == [s['id'] for s in scenes]
    blocks = [b for s in scenes for b in s['blocks']]
    assert len(blocks) == len(plan['decisions']) == len(projection['appendix']) == 286
    expected_body = []
    for block, decision, appendix in zip(blocks, plan['decisions'], projection['appendix'], strict=True):
        assert block['id'] == decision['block_id'] == appendix['block_id']
        assert block['text'] == decision['before'] == appendix['original']
        assert decision['route'] == appendix['route'] and decision['text'] == appendix['text']
        assert decision['route'] in {'BODY', 'SUPPORT'}
        if decision['route'] == 'BODY':
            expected_body.append({'block_id': block['id'], 'kind': block['block_type'],
                                  'speaker_id': block.get('speaker_id'), 'text': decision['text']})
        else:
            assert decision['text'] is None and not decision['essential']
        if block['block_type'] == 'DIALOGUE':
            assert decision['route'] == 'BODY' and decision['text'] == block['text']
    assert projection['body'] == expected_body, 'BODY_BINDING'
    assert projection['status'] == 'EDITORIAL_REVIEW_REQUIRED'
    assert projection['semantic_certified'] is False and projection['published'] is False
    spans = {s['id']: s.get('normalized_text') or s['original_text'] for s in state['source_spans']}
    letters = plan['letter_bindings']
    assert len(letters) == len({b['span_id'] for b in letters}) == 15
    for letter in letters:
        assert letter['text'] == spans[letter['span_id']]
        block = next(b for b in blocks if b['id'] == letter['block_id'])
        assert letter['span_id'] in block['source_span_ids']
        assert next(b for b in expected_body if b['block_id'] == letter['block_id'])['text'] == '书信投影：' + letter['text']
    names = {c['id']: c['canonical_name'] for c in state['snapshot']['accepted_structure']['characters']}
    names.update({r['character_id']: r['label'] for r in state['performance_review']['roles']})
    dialogues = [(names[b['speaker_id']], b['text']) for b in blocks if b['block_type'] == 'DIALOGUE']
    documents = read('documents.json')
    assert len(documents) == 6
    assert len(dialogues) == 76
    for index, doc in enumerate(documents):
        paras = doc['paragraphs']
        pairs = [(paras[i - 1]['text'], p['text']) for i, p in enumerate(paras) if p.get('kind') == 'dialogue']
        assert all(i > 0 and paras[i - 1].get('kind') == 'speaker'
                   for i, p in enumerate(paras) if p.get('kind') == 'dialogue')
        name = doc['name'].removeprefix('角色试排稿-')
        assert pairs == (dialogues if index == 0 else [d for d in dialogues if d[0] == name])
        with zipfile.ZipFile(root / 'word' / (doc['name'] + '.docx')) as archive:
            xml = ET.fromstring(archive.read('word/document.xml'))
        ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        text = [''.join(t.text or '' for t in p.findall('.//w:t', ns)) for p in xml.findall('.//w:body/w:p', ns)]
        assert text == [p['text'] + ('：' if p.get('kind') == 'speaker' else '') for p in paras]
    return {'integrity': 'PASS', 'block_mappings': 286, 'spoken_dialogues': 76,
            'letter_source_paragraphs': 15, 'docx': 6, 'semantic_certified': False,
            'windows_word_verified': False}


if __name__ == '__main__':
    print(json.dumps(verify(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent), ensure_ascii=False))

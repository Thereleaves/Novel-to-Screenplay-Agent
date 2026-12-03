"""Read-only final delivery audit. No model calls, export regeneration or publication."""
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

from scripts.review_natural_10k_performance import prepare
from scripts.run_natural_10k_final import DIRECTORY, fingerprint, read, sha

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def paragraph_text(node):
    return ''.join('\n' if child.tag == W + 'br' else child.text or ''
                   for child in node.iter() if child.tag in (W + 't', W + 'br'))


def verify():
    base = DIRECTORY / 'final-performance'
    expected, editorial = prepare()
    state = read(base / 'performance-state.json')
    receipt = read(base / 'export-receipt.json')
    if state != expected or any(receipt.get(k) != v for k, v in editorial.items()):
        raise ValueError('DELIVERY_REVIEW_CHANGED')
    if sha(base / 'performance-state.json') != receipt['state_sha256']:
        raise ValueError('DELIVERY_STATE_CHANGED')
    candidate = state['generation_result']['candidate']
    blocks = [b for scene in candidate['screenplay']['scenes'] for b in scene['blocks']]
    names = {c['id']: c['canonical_name'] for c in state['snapshot']['accepted_structure']['characters']}
    names.update({r['character_id']: r['label'] for r in state['performance_review']['roles']})
    ids = [None, *[b['character_id'] for b in candidate['rolebooks']]]
    documents = [entry for entry in receipt['files'] if entry['name'].endswith('.docx')]
    if len(documents) != len(ids):
        raise ValueError('DELIVERY_DOCUMENT_COUNT')
    checked = []
    with ZipFile(base / '孤独者-万字全文最终候选包-v1.zip') as bundle:
        if bundle.testzip() is not None or len(bundle.namelist()) != len(set(bundle.namelist())):
            raise ValueError('INVALID_BUNDLE')
        if json.loads(bundle.read('完整追溯.json')) != state or json.loads(bundle.read('验收记录.json')) != receipt:
            raise ValueError('BUNDLE_STATE_MISMATCH')
        for entry in receipt['files']:
            name = entry['name']
            if Path(name).name != name:
                raise ValueError('INVALID_DELIVERY_NAME')
            path = base / ('word' if name.endswith('.docx') else '') / name
            if sha(path) != entry['sha256'] or bundle.read(name) != path.read_bytes():
                raise ValueError('DELIVERY_FILE_CHANGED')
        for entry, role_id in zip(documents, ids, strict=True):
            with ZipFile(base / 'word' / entry['name']) as document:
                if document.testzip() is not None:
                    raise ValueError('INVALID_WORD_ARCHIVE')
                paragraphs = list(ET.fromstring(document.read('word/document.xml')).iter(W + 'p'))
            if len(paragraphs) != entry['paragraphs']:
                raise ValueError('WORD_PARAGRAPH_COUNT_CHANGED')
            dialogue, narratives = [], []
            for index, paragraph in enumerate(paragraphs):
                spacing = paragraph.find('./' + W + 'pPr/' + W + 'spacing')
                fonts = paragraph.find('.//' + W + 'rFonts')
                if fonts is not None and fonts.get(W + 'eastAsia') == '楷体':
                    narratives.append(paragraph_text(paragraph))
                if spacing is None or spacing.get(W + 'after') != '360':
                    continue
                previous = paragraphs[index - 1]
                if (previous.find('./' + W + 'pPr/' + W + 'keepNext') is None
                        or paragraph.find('./' + W + 'pPr/' + W + 'keepLines') is None
                        or fonts is None or fonts.get(W + 'eastAsia') != '宋体'):
                    raise ValueError('WORD_DIALOGUE_STYLE_CHANGED')
                dialogue.append((paragraph_text(previous), paragraph_text(paragraph)))
            expected_dialogue = [(names[b['speaker_id']] + '：', b['text']) for b in blocks
                                 if b['block_type'] == 'DIALOGUE' and (role_id is None or b['speaker_id'] == role_id)]
            if dialogue != expected_dialogue or len(dialogue) != entry['dialogue_records']:
                raise ValueError('WORD_DIALOGUE_CHANGED')
            if role_id is None:
                actions = {a['block_id']: a for a in state['performance_review']['actions']}
                expected_narratives = [actions[b['id']]['text'] for b in blocks if b['id'] in actions
                                       and actions[b['id']]['text'] is not None]
                if narratives != expected_narratives:
                    raise ValueError('WORD_REVIEWED_NARRATIVE_CHANGED')
            checked.append({'file': entry['name'], 'dialogues': len(dialogue), 'status': 'PASS'})
    return {'status': 'PASS', 'documents': checked, 'new_model_calls': 0,
            'cumulative_cny': editorial['budget']['accounted_cny'],
            'checkpoint_sha256': editorial['checkpoint_sha256'], 'state_fingerprint': fingerprint(state),
            'bundle_sha256': sha(base / '孤独者-万字全文最终候选包-v1.zip'),
            'human_signoff': False, 'windows_word_acceptance': False}


if __name__ == '__main__':
    print(json.dumps(verify(), ensure_ascii=False, indent=2))

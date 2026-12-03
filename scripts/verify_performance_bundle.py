"""Portable standard-library verification; no server, dependencies or model calls.

Run from an extracted delivery directory: python verify_bundle.py
Hashes prove internal consistency, NOT source authenticity or semantic fidelity.
"""
import hashlib
import json
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return digest(json.dumps(value, ensure_ascii=False, sort_keys=True,
                             separators=(',', ':')).encode())


def semantic_bindings(state, review):
    """Validate review coverage/bindings, not the truth of an AGENT's judgments."""
    require(review['state_sha256'] == canonical(state), 'SEMANTIC_STATE_CHANGED')
    rows = coverage(state)['source_paragraphs']
    decisions = review['paragraph_decisions']
    require([d['source_id'] for d in decisions] == [r['source_id'] for r in rows],
            'SEMANTIC_REVIEW_COVERAGE')
    for decision, row in zip(decisions, rows, strict=True):
        require(decision['source_sha256'] == digest(row['source_text'].encode())
                and decision['final_mapping_sha256'] == canonical(row)
                and isinstance(decision['assessment'], str) and decision['assessment'].strip(),
                'SEMANTIC_REVIEW_BINDING')
    require(review['reviewer'] == 'AGENT' and review['human_signoff'] is False
            and review['windows_word_acceptance'] is False, 'SEMANTIC_REVIEW_SCOPE')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def coverage(state):
    """Recomputable mapping and bounded order audit, never a semantic PASS."""
    spans = {s['id']: s for s in state['source_spans']}
    actions = {a['block_id']: a for a in state['performance_review']['actions']}
    headings = {a['block_id']: a for a in state.get('delivery_heading_reviews', [])}
    blocks = [b for s in state['generation_result']['candidate']['screenplay']['scenes']
              for b in s['blocks']]
    actionable = [b for b in blocks if b['block_type'] not in ('SCENE_HEADING', 'DIALOGUE')]
    require(len(actions) == len(state['performance_review']['actions']) == len(actionable),
            'ACTION_COVERAGE')
    rows = []
    for b in blocks:
        a = actions.get(b['id']) or headings.get(b['id'])
        if a:
            require(a['before'] == b['text'], 'BEFORE_MISMATCH')
        if b in actionable:
            require(a is not None and a['citations'], 'MISSING_REVIEW')
            for c in a['citations']:
                require(c['span_id'] in b['source_span_ids'] and c['quote']
                        and c['quote'] in spans[c['span_id']]['normalized_text'], 'BAD_CITATION')
        for sid in b['source_span_ids']:
            require(sid in spans, 'UNKNOWN_SOURCE')
        rows.append({'block_id': b['id'], 'type': b['block_type'],
                     'source_ids': b['source_span_ids'], 'candidate_text': b['text'],
                     'final_text': a['text'] if a else b['text'],
                     'decision': a.get('note', a.get('reason')) if a else 'UNCHANGED',
                     'line_id': b.get('line_id'), 'speaker_id': b.get('speaker_id')})
    expected = state['snapshot']['accepted_structure']['dialogues']
    attributed = [b for b in blocks if b.get('line_id')]
    require([(b['line_id'], b['speaker_id'], b['text']) for b in attributed]
            == [(d['id'], d['speaker_id'], d['text']) for d in expected], 'DIALOGUE_CHANGED')
    paragraphs = []
    for sid, span in spans.items():
        refs = [r for r in rows if sid in r['source_ids']]
        final = [r['final_text'] for r in refs if r['final_text'] is not None]
        text = span['normalized_text']
        marker = text in {'一', '二', '三', '四', '五'}
        require(refs or marker, 'UNCOVERED_SOURCE_PARAGRAPH')
        paragraphs.append({'source_id': sid, 'paragraph_index': span['paragraph_index'],
                           'source_text': text, 'block_ids': [r['block_id'] for r in refs],
                           'final_texts': final,
                           'status': 'CHAPTER_MARK_NOT_PERFORMED' if marker else
                           'EXACT_SUBSTRING' if text in '\n'.join(final) else
                           'TRANSFORMED_REQUIRES_SEMANTIC_REVIEW'})
    inversions = []
    positioned = [(r, [spans[s]['paragraph_index'] for s in r['source_ids']])
                  for r in rows if r['final_text'] is not None and r['source_ids']]
    for i, (current, indices) in enumerate(positioned):
        for previous, prior in positioned[:i]:
            if max(indices) < min(prior):
                inversions.append([previous['block_id'], current['block_id']])
    return {'status': 'MAPPING_CHECKED_SEMANTIC_REVIEW_REQUIRED',
            'scope': 'Final edition mapping; exact dialogue checked against accepted attribution, not independently inferred from original.',
            'semantic_fidelity_certified': False, 'windows_word_accepted': False,
            'source_paragraphs': paragraphs, 'final_blocks': rows,
            'spoken_count': sum(r['type'] == 'DIALOGUE' for r in rows),
            'attributed_count': len(expected),
            'nonspoken_records': [r for r in rows if r['line_id'] and r['type'] != 'DIALOGUE'],
            'omitted_blocks': [r for r in rows if r['final_text'] is None],
            'order': {'disjoint_paragraph_inversions': inversions,
                      'scope': 'All disjoint source-paragraph intervals; same-paragraph and semantic/causal order NOT certified.'}}


def verify(root):
    root = Path(root).resolve()
    read = lambda name: json.loads((root / name).read_text(encoding='utf-8'))
    manifest = read('manifest.json')
    actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    require(actual == set(manifest['files']) | {'manifest.json'}, 'FILE_SET_MISMATCH')
    for name, sha in manifest['files'].items():
        path = (root / name).resolve()
        require(path.is_relative_to(root), 'UNSAFE_PATH')
        require(digest(path.read_bytes()) == sha, f'HASH_MISMATCH:{name}')
    state = read('完整追溯.json')
    old = read('evidence/v1-state.json')
    receipt = read('evidence/v1-receipt.json')
    for name, sha in receipt['frozen_inputs'].items():
        require(digest((root / 'evidence' / name).read_bytes()) == sha, 'FROZEN_HASH')
    require(digest((root / 'evidence/v1-state.json').read_bytes()) == receipt['state_sha256'], 'V1_STATE_HASH')
    checkpoint = read('evidence/checkpoint.json')
    require(canonical(checkpoint) == receipt['checkpoint_sha256'], 'CHECKPOINT_HASH')
    require(state['generation_result'] == old['generation_result'], 'CANONICAL_CHANGED')
    require(state['source_spans'] == read('evidence/delivery/source-spans.json'), 'SOURCE_CHANGED')
    report = coverage(state)
    require(report == read('最终稿覆盖与顺序报告.json'), 'REPORT_NOT_REPRODUCIBLE')
    semantic = None
    if state.get('delivery_revision', {}).get('edition') == 'v3':
        semantic = read('semantic-review.json')
        semantic_bindings(state, semantic)
        require(digest((root / 'evidence/v2-state.json').read_bytes())
                == state['delivery_revision']['parent_state_sha256'], 'V2_PARENT_HASH')
    docs = read('rendered-documents.json')
    w = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    full = None
    blocks = report['final_blocks']
    for doc in docs:
        with zipfile.ZipFile(root / doc['name']) as archive:
            require(archive.testzip() is None, 'DOCX_CRC')
            xml = ET.fromstring(archive.read('word/document.xml'))
        nodes = list(xml.iter(w + 'p'))
        require(len(nodes) == len(doc['paragraphs']), 'WORD_PARAGRAPH_COUNT')
        for node, item in zip(nodes, doc['paragraphs'], strict=True):
            text = ''.join('\n' if n.tag == w + 'br' else n.text or ''
                           for n in node.iter() if n.tag in (w + 't', w + 'br'))
            require(text == item['text'] + ('：' if item.get('kind') == 'speaker' else ''), 'WORD_TEXT')
        body = doc['paragraphs'][:next(i for i, p in enumerate(doc['paragraphs']) if p.get('appendix'))]
        actual_dialogue = [p['text'] for p in body if p.get('kind') == 'dialogue']
        require(actual_dialogue == [b['final_text'] for b in blocks if b['type'] == 'DIALOGUE'
                                   and (not doc['character_id'] or b['speaker_id'] == doc['character_id'])], 'EXPORTED_DIALOGUE')
        cues = state.get('delivery_dialogue_cues', [])
        expected_cues = []
        for cue in cues:
            targets = [b for b in blocks if b['block_id'] == cue['block_id'] and b['type'] == 'DIALOGUE']
            require(len(targets) == 1 and targets[0]['candidate_text'] == cue['before'], 'CUE_BINDING')
            for citation in cue['citations']:
                require(citation['span_id'] in targets[0]['source_ids'] and citation['quote']
                        and any(s['id'] == citation['span_id'] and citation['quote'] in s['normalized_text']
                                for s in state['source_spans']), 'CUE_SOURCE')
            if not doc['character_id'] or targets[0]['speaker_id'] == doc['character_id']:
                expected_cues.append((cue['block_id'], cue['text']))
        require([(p['delivery_cue_block_id'], p['text']) for p in body if p.get('delivery_cue_block_id')]
                == expected_cues, 'EXPORTED_CUE')
        for i, p in enumerate(body):
            if p.get('delivery_cue_block_id'):
                cue = next(c for c in cues if c['block_id'] == p['delivery_cue_block_id'])
                require(i + 2 < len(body) and body[i + 1].get('kind') == 'speaker'
                        and body[i + 2].get('kind') == 'dialogue'
                        and body[i + 2]['text'] == cue['before'], 'CUE_POSITION')
        if doc['character_id'] is None:
            require(full is None, 'DUPLICATE_MAIN_DOCUMENT')
            full = body
    require(full is not None, 'NO_MAIN_DOCUMENT')
    rendered = [p['text'] for p in full if p.get('kind') in ('scene', 'narrative', 'dialogue')]
    require(rendered == [b['final_text'] for b in blocks if b['final_text'] is not None], 'FINAL_BLOCK_ORDER')
    require(not any('疑有缺文' in p['text'] for p in full), 'ENGINEERING_NOTE_IN_BODY')
    require(not any(p.get('kind') == 'scene' and '我的寓里' in p['text'] for p in full), 'HEADING_PERSON')
    return {'integrity_and_rendered_mapping': 'PASS',
            'semantic_review': 'AGENT_REVIEWED_WITH_LIMITATIONS' if semantic else 'REQUIRED',
            'semantic_fidelity_certified': False, 'human_signoff': False,
            'windows_word_acceptance': 'PENDING', 'new_model_calls': 0}


if __name__ == '__main__':
    print(json.dumps(verify(Path(__file__).resolve().parent), ensure_ascii=False, indent=2))

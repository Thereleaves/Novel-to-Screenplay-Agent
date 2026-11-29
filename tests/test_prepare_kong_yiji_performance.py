"""Offline editing boundaries; private live files are opt-in, never model calls."""
import copy
import hashlib
import os
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import pytest

from packages.agent.chapter_analysis import fingerprint
from packages.infra.llm import DeepSeekProvider
from scripts import prepare_kong_yiji_performance as performance


@pytest.fixture
def small():
    blocks = [
        {'id': 'a', 'scene_id': 's', 'text': '我点头。', 'block_type': 'ACTION', 'source_span_ids': ['p']},
        {'id': 'd', 'scene_id': 's', 'text': '我记得。', 'block_type': 'DIALOGUE', 'source_span_ids': ['p']},
    ]
    composite = {'screenplay': {'scenes': [{'id': 's', 'blocks': blocks}]}}
    spans = [{'id': 'p', 'original_text': '我点头。甲说：“我记得。”'}]
    review = {'kind': 'EXPLICIT_OFFLINE_PERFORMANCE_REVIEW', 'version': 1,
        'composite_fingerprint': fingerprint(composite), 'source_spans_fingerprint': fingerprint(spans),
        'reviewer': 'AGENT', 'reason': '显式决定', 'human_signoff': False, 'published': False, 'model_calls': 0,
        'actions': [{'block_id': 'a', 'scene_id': 's', 'before': '我点头。', 'note': '现场人物称呼',
            'parts': [{'layer': 'A', 'text': '小伙计点头。'}],
            'citations': [{'span_id': 'p', 'quote': '我点头。'}]}]}
    return composite, spans, review


def test_review_validation_is_read_only_and_keeps_dialogue_first_person(small):
    before = copy.deepcopy(small)
    assert list(performance.validate_review(*small)) == ['a']
    assert small == before
    assert small[0]['screenplay']['scenes'][0]['blocks'][1]['text'] == '我记得。'


@pytest.mark.parametrize('damage', ['composite', 'source', 'before', 'scene', 'duplicate', 'missing',
    'dialogue', 'citation', 'foreign_span', 'empty_citation', 'layer', 'empty_text', 'note',
    'human', 'publish', 'calls', 'bool_calls', 'reason'])
def test_reject_unbound_or_unsafe_decisions(small, damage):
    composite, spans, review = small
    action = review['actions'][0]
    if damage == 'composite':
        composite['screenplay']['scenes'][0]['blocks'][1]['text'] = '新台词'
    if damage == 'source':
        spans[0]['original_text'] += '改动'
    if damage == 'before':
        action['before'] = '错误旧值'
    if damage == 'scene':
        action['scene_id'] = 'other'
    if damage == 'duplicate':
        review['actions'].append(copy.deepcopy(action))
    if damage == 'missing':
        review['actions'] = []
    if damage == 'dialogue':
        action['block_id'] = 'd'
    if damage == 'citation':
        action['citations'][0]['quote'] = '我跳了起来。'
    if damage == 'foreign_span':
        action['citations'][0]['span_id'] = 'other'
    if damage == 'empty_citation':
        action['citations'] = []
    if damage == 'layer':
        action['parts'][0]['layer'] = 'DIALOGUE'
    if damage == 'empty_text':
        action['parts'][0]['text'] = ''
    if damage == 'note':
        action['note'] = ''
    if damage == 'human':
        review['human_signoff'] = True
    if damage == 'publish':
        review['published'] = True
    if damage == 'calls':
        review['model_calls'] = 1
    if damage == 'bool_calls':
        review['model_calls'] = False
    if damage == 'reason':
        review['reason'] = ''
    with pytest.raises(ValueError, match='PERFORMANCE_'):
        performance.validate_review(composite, spans, review)


def test_omission_requires_explicit_bound_reason_and_original_retained(small):
    composite, spans, review = small
    review['actions'][0]['parts'] = []
    review['actions'][0]['note'] = '不口播，语义未完整动作化。'
    assert performance.validate_review(composite, spans, review)['a']['parts'] == []
    assert composite['screenplay']['scenes'][0]['blocks'][0]['text'] == '我点头。'


def test_known_sample_choices_cover_all_51_non_dialogue_blocks():
    assert len(performance.EDITS) == 51
    assert performance.EDITS[(3, 8)][1] == performance.EDITS[(3, 12)][1] == []
    assert all(note and all(layer in ('A', 'B', 'N') and text for layer, text in parts)
               for note, parts in performance.EDITS.values())


@pytest.mark.skipif(os.environ.get('KONG_PERFORMANCE_EVIDENCE') != '1', reason='private seven-scene performance opt-in')
def test_actual_saved_composite_review_docs_and_role_only_actions(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('NO_PROVIDER_FOR_PERFORMANCE_COPY')
    monkeypatch.setattr(DeepSeekProvider, '__init__', forbidden)
    package, guarded = performance.package_data()
    c = package['composite']
    assert package['model_calls'] == 0 and not package['chapter_session_written']
    assert not package['human_signoff'] and not package['publication_allowed']
    assert len(package['review']['actions']) == 51
    documents = package['documents']
    original = [b for s in c['screenplay']['scenes'] for b in s['blocks'] if b['block_type'] == 'DIALOGUE']
    own = [p for p in documents[0]['paragraphs'] if p.get('kind') == 'dialogue']
    assert [(p['line_id'], p['speaker_id'], p['text']) for p in own] == [
        (b['line_id'], b['speaker_id'], b['text']) for b in original]
    assert len(own) == 35 and len(documents) == 5
    assert [len(d['own_line_ids']) for d in documents] == [35, 10, 14, 1, 10]
    # The rolebooks partition all spoken line IDs, but retain counterpart lines only as cues.
    assert sorted(line for d in documents[1:] for line in d['own_line_ids']) == sorted(b['line_id'] for b in original)
    clerk = next(d for d in documents if d['character_id'] == 'char:full-kong-yiji:0001')
    assert clerk['scene_numbers'] == [3, 6] and len(clerk['own_line_ids']) == 1
    assert any(p.get('scene_number') == 6 and '放在小伙计手里' in p['text'] for p in clerk['paragraphs'])
    assert any(p.get('context_line_id') for p in clerk['paragraphs'])
    body = documents[0]['paragraphs']
    body = body[:next(i for i, p in enumerate(body) if p.get('appendix'))]
    inner = [d['text'] for d in c['analysis']['dialogues'] if d['speaker_type'] == 'INNER_VOICE']
    assert len(inner) == 2 and all(t not in '\n'.join(p['text'] for p in body) for t in inner)
    assert sum(p['text'] == '温一碗酒。' for p in own) == 2
    assert sum(p['text'] == '孔乙己还欠十九个钱呢！' for p in own) == 2
    assert any('第二年端午' in p['text'] for p in body)
    assert any('有几回' in p['text'] and p.get('layer') == 'N' for p in body)
    assert any('大约孔乙己的确死了' in p['text'] and p.get('layer') == 'N' for p in body)
    assert all(performance.tail.sha(p) == digest for p, digest in guarded.items())


@pytest.mark.skipif(os.environ.get('KONG_PERFORMANCE_SAVED') != '1', reason='saved performance package opt-in')
def test_saved_draft_rebuilds_without_model_calls():
    assert performance.prepare(verify_saved=True)['status'] == 'SAVED_READBACK_PASS'
    packet = performance.tail.read(performance.OUTPUT / 'performance-package.json')
    out = performance.OUTPUT / 'word-v1'
    receipt = performance.tail.read(out / 'receipt.json')
    assert receipt['model_calls'] == 0 and not receipt['windows_word_acceptance']
    assert not receipt['human_signoff'] and not receipt['published']
    assert receipt['package_sha256'] == performance.tail.sha(performance.OUTPUT / 'performance-package.json')
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    with ZipFile(performance.OUTPUT / '孔乙己-全文表演验收材料-v1.zip') as bundle:
        assert bundle.testzip() is None
        assert hashlib.sha256(bundle.read('performance-package.json')).hexdigest() == receipt['package_sha256']
        for record, document in zip(receipt['files'], packet['documents'], strict=True):
            path = out / record['name']
            assert performance.tail.sha(path) == record['sha256']
            assert bundle.read(record['name']) == path.read_bytes()
            with ZipFile(path) as word:
                assert word.testzip() is None
                xml = ET.fromstring(word.read('word/document.xml'))
                paragraphs = xml.findall('w:body/w:p', ns)
                assert len(paragraphs) == len(document['paragraphs'])
                for actual, expected in zip(paragraphs, document['paragraphs'], strict=True):
                    text = ''.join(t.text or '' for t in actual.findall('.//w:t', ns))
                    assert text == expected['text'] + ('：' if expected.get('kind') == 'speaker' else '')
                    if expected.get('kind') == 'speaker':
                        assert actual.find('w:pPr/w:keepNext', ns) is not None
                    if expected.get('kind') == 'dialogue':
                        assert actual.find('w:pPr/w:spacing', ns).get(f'{{{ns["w"]}}}after') == '360'
                        assert actual.find('w:pPr/w:keepNext', ns).get(f'{{{ns["w"]}}}val') == 'false'
                        assert actual.find('w:pPr/w:keepLines', ns) is not None

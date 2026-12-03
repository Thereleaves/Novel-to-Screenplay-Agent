import json
from copy import deepcopy

import pytest

from scripts.prepare_rehearsal_full import PARENT, build, documents


@pytest.fixture
def state():
    if not PARENT.is_file():
        pytest.skip('private frozen acceptance source is not distributed in Git')
    return json.loads(PARENT.read_text())


def test_all_blocks_accounted_without_mutation(state):
    before = deepcopy(state)
    plan, projection = build(state)
    assert state == before
    assert len(plan['decisions']) == len(projection['appendix']) == 286
    assert projection['status'] == 'EDITORIAL_REVIEW_REQUIRED'
    assert not projection['semantic_certified']
    assert len(plan['letter_bindings']) == 15
    assert len({b['span_id'] for b in plan['letter_bindings']}) == 15
    for b in plan['letter_bindings']:
        assert next(r for r in projection['body'] if r['block_id'] == b['block_id'])['text'] == '书信投影：' + b['text']


def test_rolebooks_preserve_dialogue_and_cues(state):
    _, projection = build(state)
    docs = documents(state, projection)
    assert len(docs) == 6
    full = docs[0]['paragraphs']
    assert len([p for p in full if p.get('kind') == 'dialogue']) == 76
    assert sum(len([p for p in d['paragraphs'] if p.get('kind') == 'dialogue']) for d in docs[1:]) == 76
    for doc in docs:
        for i, p in enumerate(doc['paragraphs']):
            if p.get('kind') == 'speaker':
                assert doc['paragraphs'][i + 1]['kind'] == 'dialogue'
    assert any('祖母转引连殳生前的话' in p['text'] for p in full)
    assert not any('疑有缺文' in p['text'] or '【背景说明' in p['text'] for p in full)


def test_unreviewed_extra_block_rejected(state):
    scene = state['generation_result']['candidate']['screenplay']['scenes'][0]
    extra = deepcopy(scene['blocks'][-1])
    extra['id'] = extra['id'].rsplit(':', 1)[0] + ':9999'
    scene['blocks'].append(extra)
    with pytest.raises(KeyError):
        build(state)

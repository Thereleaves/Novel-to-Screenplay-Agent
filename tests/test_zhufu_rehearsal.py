"""Explicit editorial choices must never silently modify the frozen candidate."""
import copy
import json

import pytest

from scripts.prepare_zhufu_rehearsal import PARENT, build, documents, inspect
from scripts.zhufu_rehearsal_choices import CUES, HEADINGS, TEXT


def test_choices_are_explicit_and_closed():
    assert set(HEADINGS) == set(range(1, 33))
    assert len(TEXT) == 137
    assert TEXT['20:1'] is None
    assert TEXT['4:2'] is None
    assert '并不知道' in TEXT['31:1']
    assert '十二千' in TEXT['27:1']
    assert '十二元鹰洋' in TEXT['28:2']
    assert '快够一年' in TEXT['28:2']
    assert set(CUES) == {'23:2', '23:7'}
    assert '没有多加挽留' in TEXT['8:6']
    assert '大约又过两个新年' in HEADINGS[19]


@pytest.fixture
def state():
    if not (PARENT / 'checkpoint.json').is_file():
        pytest.skip('private frozen candidate is not distributed in Git')
    return {'snapshot': json.loads((PARENT / 'snapshot.json').read_text()),
            'generation_result': json.loads((PARENT / 'generation.json').read_text()),
            'source_spans': json.loads((PARENT / 'checkpoint.json').read_text())['payload']['spans']}


def test_complete_projection_preserves_dialogue_and_parent(state):
    original = copy.deepcopy(state)
    plan, projection = build(state)
    docs = documents(state, plan, projection)
    report, literal = inspect(state, plan, projection, docs)
    assert state == original
    assert report['mapped_blocks'] == 239
    assert report['spoken_dialogues'] == 70
    assert report['spoken_text_owner_order_exact']
    assert report['all_source_paragraphs_have_trace']
    assert len(report['source_dispositions']) == 109
    assert not report['semantic_certified']
    assert not report['human_signoff']
    assert not report['windows_word_verified']
    assert literal['status'] == 'REVIEW_REQUIRED'
    assert projection['status'] == 'EDITORIAL_REVIEW_REQUIRED'
    assert sum(p.get('kind') == 'dialogue' for d in docs[1:] for p in d['paragraphs']) == 70
    assert len(plan['cues']) == 2
    assert report['rolebooks'] == 10
    assert report['silent_rolebooks'] == 2
    assert report['role_context_matches_scope']
    for doc in docs:
        for i, p in enumerate(doc['paragraphs']):
            if p.get('kind') == 'speaker':
                assert doc['paragraphs'][i + 1]['kind'] == 'dialogue'
    # No automatic first-person replacement inside spoken words.
    assert any(p['text'].startswith('我真傻') for p in docs[0]['paragraphs'] if p.get('kind') == 'dialogue')


def test_parent_change_rejected(state):
    state['source_spans'][0]['original_text'] += 'tampered'
    with pytest.raises(ValueError, match='UNREVIEWED_PARENT_STATE'):
        build(state)


def test_unknown_choice_rejected(state, monkeypatch):
    monkeypatch.setitem(TEXT, '99:99', 'unreviewed')
    with pytest.raises(ValueError, match='UNACCOUNTED_EDITORIAL_CHOICES'):
        build(state)


def test_stale_cue_rejected(state, monkeypatch):
    monkeypatch.setitem(CUES, '23:2', {**CUES['23:2'], 'quote': 'not in source'})
    with pytest.raises(ValueError, match='CUE_NOT_SOURCE_BOUND'):
        build(state)


def test_tampered_rolebook_fails_audit(state):
    plan, projection = build(state)
    docs = documents(state, plan, projection)
    next(p for p in docs[1]['paragraphs'] if p.get('kind') == 'dialogue')['text'] = 'invented'
    with pytest.raises(ValueError, match='ROLE_DIALOGUE_CHANGED'):
        inspect(state, plan, projection, docs)


def test_rolebook_has_independent_paragraph_objects(state):
    plan, projection = build(state)
    docs = documents(state, plan, projection)
    original = copy.deepcopy(docs[0])
    docs[1]['paragraphs'][-1]['text'] = 'role-only edit'
    assert docs[0] == original


def test_wrong_speaker_label_fails_audit(state):
    plan, projection = build(state)
    docs = documents(state, plan, projection)
    next(p for p in docs[0]['paragraphs'] if p.get('kind') == 'speaker')['text'] = 'wrong person'
    with pytest.raises(ValueError, match='DOCUMENT_DIALOGUE_CHANGED'):
        inspect(state, plan, projection, docs)


def test_missing_role_fails_audit(state):
    plan, projection = build(state)
    docs = documents(state, plan, projection)
    docs.pop()
    with pytest.raises(ValueError, match='ROLE_SET_CHANGED'):
        inspect(state, plan, projection, docs)


def test_silent_actions_and_final_reactions_in_zhufu_rolebook(state):
    plan, projection = build(state)
    docs = documents(state, plan, projection)
    role = next(d for d in docs if d.get('character_id') == 'char:holdout-zhufu:0003')
    text = '\n'.join(p['text'] for p in role['paragraphs'])
    for required in ('祥林嫂脸上显出恐惧。', '六 · 四叔家 · 祭祀',
                     '九 · 四叔家堂屋 · 冬至祭祖', '祥林嫂猛地缩手'):
        assert required in text
    assert not any(d.get('character_id') in ('char:holdout-zhufu:0009', 'char:holdout-zhufu:0010') for d in docs)


def test_missing_reaction_fails_even_when_dialogue_is_unchanged(state):
    plan, projection = build(state)
    docs = documents(state, plan, projection)
    role = next(d for d in docs if d.get('character_id') == 'char:holdout-zhufu:0003')
    role['paragraphs'] = [p for p in role['paragraphs'] if p['text'] != '祥林嫂脸上显出恐惧。']
    with pytest.raises(ValueError, match='ROLE_CONTEXT_CHANGED'):
        inspect(state, plan, projection, docs)

"""Portable synthetic coverage: silent scenes, reactions and ordered context."""
from copy import deepcopy

import pytest

from packages.agent.rehearsal_rolebook import render_rolebooks


@pytest.fixture
def sample():
    rows = [
        ('h1', 'SCENE_HEADING', None, 'First scene', 's1'),
        ('a', 'DIALOGUE', 'alice', 'My last line', 's1'),
        ('b', 'DIALOGUE', 'bob', 'Frightening claim', 's1'),
        ('fear', 'ACTION', None, 'Alice looks frightened.', 's1'),
        ('c', 'DIALOGUE', 'bob', 'More words', 's1'),
        ('h2', 'SCENE_HEADING', None, 'Silent scene', 's2'),
        ('hands', 'ACTION', None, 'Alice withdraws her hands; Clara carries a table.', 's2'),
    ]
    projection = {'body': [{'block_id': bid, 'kind': kind, 'speaker_id': speaker, 'text': text}
                           for bid, kind, speaker, text, _ in rows],
                  'appendix': [{'block_id': bid, 'scene_id': scene, 'source_span_ids': [scene + ':source']}
                               for bid, _, _, _, scene in rows]}
    scope = [{'scene_id': 's1', 'heading_block_id': 'h1', 'block_ids': ['h1', 'a', 'b', 'fear', 'c'],
              'source_span_ids': ['s1:source'], 'character_ids': ['alice', 'bob'], 'reason': 'Direct exchange.'},
             {'scene_id': 's2', 'heading_block_id': 'h2', 'block_ids': ['h2', 'hands'],
              'source_span_ids': ['s2:source'], 'character_ids': ['alice', 'clara'], 'reason': 'Silent action.'}]
    names = {'alice': 'Alice', 'bob': 'Bob', 'clara': 'Clara', 'mentioned_only': 'Someone mentioned'}
    return projection, scope, names, []


def test_silent_scene_and_post_speech_reaction_preserved(sample):
    before = deepcopy(sample)
    docs = render_rolebooks(*sample)
    assert sample == before
    assert [d['character_id'] for d in docs] == ['alice', 'bob', 'clara']
    alice = docs[0]
    text = [p['text'] for p in alice['paragraphs']]
    assert alice['scene_ids'] == ['s1', 's2']
    assert text.index('对手台词（Bob）：Frightening claim') < text.index('Alice looks frightened.')
    assert text.index('Alice looks frightened.') < text.index('对手台词（Bob）：More words')
    assert 'Alice withdraws her hands; Clara carries a table.' in text
    assert [p['text'] for p in alice['paragraphs'] if p.get('kind') == 'dialogue'] == ['My last line']
    assert not any(p.get('kind') == 'dialogue' for p in docs[2]['paragraphs'])


def test_role_documents_do_not_share_mutable_paragraphs(sample):
    docs = render_rolebooks(*sample)
    before = deepcopy(docs[1:])
    docs[0]['paragraphs'][-1]['text'] = 'changed'
    assert docs[1:] == before


def test_scope_cannot_omit_speaker(sample):
    sample[1][0]['character_ids'] = ['alice']
    with pytest.raises(ValueError, match='ROLE_SCOPE_OMITS_SPEAKER'):
        render_rolebooks(*sample)


@pytest.mark.parametrize('field,value', [
    ('heading_block_id', 'h2'), ('block_ids', ['h1', 'a']), ('source_span_ids', ['wrong']),
    ('character_ids', ['alice', 'unknown']), ('character_ids', ['alice', 'bob', 'bob']),
    ('scene_id', 's2'), ('reason', ''),
])
def test_stale_or_invalid_scope_rejected(sample, field, value):
    sample[1][0][field] = value
    with pytest.raises(ValueError, match='ROLE_SCOPE_BINDING_CHANGED'):
        render_rolebooks(*sample)


def test_missing_silent_scene_scope_rejected(sample):
    sample[1].pop()
    with pytest.raises(ValueError, match='ROLE_SCOPE_INCOMPLETE'):
        render_rolebooks(*sample)

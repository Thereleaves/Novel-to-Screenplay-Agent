import copy

import pytest

from scripts.verify_performance_bundle import canonical, coverage, digest, semantic_bindings


@pytest.fixture
def state():
    return {'source_spans': [
        {'id': 's1', 'paragraph_index': 1, 'normalized_text': '他走进来。'},
        {'id': 's2', 'paragraph_index': 2, 'normalized_text': '你好。'}],
        'performance_review': {'actions': [{'block_id': 'b1', 'before': '他走进来。',
            'text': '【动作】甲走进来。', 'note': '明确人物称呼',
            'citations': [{'span_id': 's1', 'quote': '他走进来。'}]}]},
        'generation_result': {'candidate': {'screenplay': {'scenes': [{'blocks': [
            {'id': 'b1', 'block_type': 'ACTION', 'text': '他走进来。', 'source_span_ids': ['s1']},
            {'id': 'b2', 'block_type': 'DIALOGUE', 'text': '你好。', 'source_span_ids': ['s2'],
             'speaker_id': 'c1', 'line_id': 'd1'}]}]}}},
        'snapshot': {'accepted_structure': {'dialogues': [
            {'id': 'd1', 'speaker_id': 'c1', 'text': '你好。'}]}}}


def test_mapping_does_not_certify_paraphrase(state):
    report = coverage(state)
    assert report['semantic_fidelity_certified'] is False
    assert report['source_paragraphs'][0]['status'] == 'TRANSFORMED_REQUIRES_SEMANTIC_REVIEW'
    assert report['source_paragraphs'][1]['status'] == 'EXACT_SUBSTRING'
    assert report['spoken_count'] == 1


def test_citation_outside_source_rejected(state):
    state['performance_review']['actions'][0]['citations'][0]['quote'] = '新增事实'
    with pytest.raises(ValueError, match='BAD_CITATION'):
        coverage(state)


def test_dialogue_speaker_change_rejected(state):
    state['snapshot']['accepted_structure']['dialogues'][0]['speaker_id'] = 'c2'
    with pytest.raises(ValueError, match='DIALOGUE_CHANGED'):
        coverage(state)


def test_dropped_source_paragraph_rejected(state):
    state['source_spans'].append({'id': 's3', 'paragraph_index': 3, 'normalized_text': '不能漏掉。'})
    with pytest.raises(ValueError, match='UNCOVERED_SOURCE_PARAGRAPH'):
        coverage(state)


def test_reordering_reported(state):
    blocks = state['generation_result']['candidate']['screenplay']['scenes'][0]['blocks']
    blocks.reverse()
    assert coverage(state)['order']['disjoint_paragraph_inversions'] == [['b2', 'b1']]


def test_omission_is_explicit_not_exact_coverage(state):
    state['performance_review']['actions'][0]['text'] = None
    report = coverage(state)
    assert len(report['omitted_blocks']) == 1
    assert report['source_paragraphs'][0]['status'] == 'TRANSFORMED_REQUIRES_SEMANTIC_REVIEW'


def test_duplicate_review_rejected(state):
    state['performance_review']['actions'] *= 2
    with pytest.raises(ValueError, match='ACTION_COVERAGE'):
        coverage(state)


def test_canonical_digest_is_not_file_byte_digest():
    assert canonical({'b': 2, 'a': 1}) == canonical({'a': 1, 'b': 2})
    assert canonical({'a': 1}) != digest(b'{"a": 1}')


def test_report_is_deterministic(state):
    assert coverage(state) == coverage(copy.deepcopy(state))


def review_for(state):
    return {'state_sha256': canonical(state), 'reviewer': 'AGENT', 'human_signoff': False,
            'windows_word_acceptance': False, 'paragraph_decisions': [
                {'source_id': row['source_id'], 'source_sha256': digest(row['source_text'].encode()),
                 'final_mapping_sha256': canonical(row), 'assessment': 'Test binding, not a semantic assertion.'}
                for row in coverage(state)['source_paragraphs']]}


def test_semantic_review_binds_final_state(state):
    review = review_for(state)
    semantic_bindings(state, review)
    state['performance_review']['actions'][0]['text'] = '别的动作'
    with pytest.raises(ValueError, match='SEMANTIC_STATE_CHANGED'):
        semantic_bindings(state, review)


def test_semantic_review_cannot_skip_paragraph(state):
    review = review_for(state)
    review['paragraph_decisions'].pop()
    with pytest.raises(ValueError, match='SEMANTIC_REVIEW_COVERAGE'):
        semantic_bindings(state, review)


def test_semantic_review_cannot_claim_human_signoff(state):
    review = review_for(state)
    review['human_signoff'] = True
    with pytest.raises(ValueError, match='SEMANTIC_REVIEW_SCOPE'):
        semantic_bindings(state, review)


def test_recorded_reading_covers_all_152_paragraphs_once():
    from scripts.review_natural_10k_semantics import ASSESSMENTS
    assert [index for start, end, _ in ASSESSMENTS for index in range(start, end + 1)] == list(range(152))

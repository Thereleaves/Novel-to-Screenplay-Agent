import pytest

from packages.agent.structure_duplicate_review import digest, review_identical_characters
from packages.agent.structure_normalization import RawStoryStructure


def sample():
    row = {'mention': '甲', 'confidence': 0.6, 'evidence_span_ids': ['p1']}
    return RawStoryStructure.model_validate({'characters': [row, row], 'scenes': []})


def review(raw, **kwargs):
    return review_identical_characters(raw, expected_sha256=digest(raw.model_dump(mode='json')),
                                      reviewer='AGENT', reason='逐字段完全相同', **kwargs)


def test_identical_only_preserves_input_and_confidence():
    raw = sample()
    before = raw.model_dump(mode='json')
    result, receipt = review(raw)
    assert raw.model_dump(mode='json') == before
    assert len(result.characters) == 1 and result.characters[0].confidence == 0.6
    assert receipt['removed'] == [{'removed_index': 1, 'retained_original_index': 0}]
    assert not receipt['semantic_fidelity_certified']
    assert result.scenes == raw.scenes and result.unresolved == raw.unresolved


@pytest.mark.parametrize('field,value', [('mention', ' 甲'), ('aliases', ['乙']),
    ('role_type', '父亲'), ('traits', ['勇敢']), ('confidence', 0.9),
    ('evidence_span_ids', ['p2'])])
def test_conflicting_same_name_is_never_merged(field, value):
    raw = sample()
    setattr(raw.characters[1], field, value)
    with pytest.raises(ValueError, match='NONIDENTICAL_DUPLICATE'):
        review(raw)


def test_stale_and_missing_explicit_review_rejected():
    raw = sample()
    with pytest.raises(ValueError, match='RAW_STRUCTURE_CHANGED'):
        review_identical_characters(raw, expected_sha256='stale', reviewer='AGENT', reason='x')
    with pytest.raises(ValueError, match='EXPLICIT_REVIEW_REQUIRED'):
        review_identical_characters(raw, expected_sha256=digest(raw.model_dump(mode='json')),
                                    reviewer='AGENT', reason=' ')
    raw.characters.pop()
    with pytest.raises(ValueError, match='NO_IDENTICAL_DUPLICATE'):
        review(raw)

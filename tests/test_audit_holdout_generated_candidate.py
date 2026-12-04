"""Distinguish dialogue wording, evidence equality, coverage and semantic approval."""
from types import SimpleNamespace

import pytest

from scripts.audit_holdout_generated_candidate import inspect
from tests.test_narrative_coverage_audit import example


def sample():
    spans, story, result = example()
    story['scenes'] = [{'id': 'scene:test'}]
    result['candidate']['screenplay']['scenes'][0]['source_scene_id'] = 'scene:test'
    result['candidate']['validation'] = {'issues': []}
    packet = {'unannotated_scene_ids': [], 'scenes': [{'items': []}]}
    run = SimpleNamespace(_accepted=SimpleNamespace(model_dump=lambda **kwargs: story),
        _spans=[SimpleNamespace(model_dump=lambda value=s, **kwargs: value) for s in spans],
        generation_result=lambda: result, narrative_output_review=lambda: packet)
    return run, story, result


def test_literal_pass_is_not_semantic_acceptance():
    run, _, _ = sample()
    summary, literal, _ = inspect(run)
    assert summary['status'] == 'CANDIDATE_CONTENT_REVIEW_REQUIRED'
    assert summary['spoken_text_owner_order_exact'] and summary['spoken_source_references_exact']
    assert literal['status'] == 'PASS_LITERAL_COVERAGE_ONLY'
    assert not summary['semantic_approval'] and not summary['human_signoff']


def test_narrower_citation_is_reported_separately_from_wording():
    run, story, _ = sample()
    story['dialogues'][0]['source_span_ids'] = ['s1', 's2']
    summary, literal, _ = inspect(run)
    assert summary['spoken_text_owner_order_exact']
    assert not summary['spoken_source_references_exact']
    assert summary['spoken_reference_differences'] == [{'line_id': 'l1',
        'expected_source_span_ids': ['s1', 's2'], 'actual_source_span_ids': ['s1']}]
    assert not literal['dialogue_events_exact']


@pytest.mark.parametrize('damage', ['speaker', 'text', 'missing'])
def test_content_failures_are_preserved_as_findings(damage):
    run, _, result = sample()
    blocks = result['candidate']['screenplay']['scenes'][0]['blocks']
    if damage == 'speaker': blocks[1]['speaker_id'] = 'wrong'
    if damage == 'text': blocks[1]['text'] = 'changed'
    if damage == 'missing': blocks[:] = blocks[:3]
    summary, _, _ = inspect(run)
    assert summary['status'] == 'CANDIDATE_CONTENT_FINDINGS_REQUIRE_REPAIR'
    assert not summary['spoken_text_owner_order_exact']


def test_partial_candidate_is_never_presented_as_full():
    run, _, result = sample()
    result['outcome'] = 'FAILED'
    with pytest.raises(ValueError, match='COMPLETE_GENERATED_CANDIDATE_REQUIRED'):
        inspect(run)

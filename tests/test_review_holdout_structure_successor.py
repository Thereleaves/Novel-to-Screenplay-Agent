from copy import deepcopy

import pytest

from packages.agent.scene_partition_review import parse_partition_decision, partition_scene
from packages.domain import SourceSpan
from scripts import review_holdout_structure_successor as runner
from tests.agent.test_scene_partition_review import inputs


def test_restatement_helper_is_source_bound_and_preserves_input():
    snapshot, spans, _ = inputs()
    before = deepcopy(snapshot)
    decision = parse_partition_decision({'scene_index': 0, 'revision_kind': 'RESTATE_SINGLE_SCENE',
        'reviewer': 'AGENT', 'reason': '保留跨月概述，不推定为同一时段。',
        'parts': [runner.part(spans, location=None, cast=['林青'], summary='跨月概述', reason='原文跨月') ]})
    updated, _ = partition_scene(snapshot, source_spans=spans, decision=decision,
                                expected_fingerprint=snapshot.fingerprint())
    assert snapshot == before
    assert updated.normalized().structure.scenes[0].source_span_ids == [s.id for s in spans]
    assert updated.raw.scenes[0].time_of_day == 'UNKNOWN'


def overview_inputs():
    text = '第二天我访友；第三天仍如此。这是鲁镇年终的大典，年年如此。天色愈阴暗了，下午我回到书房。'
    snapshot, _, _ = inputs()
    span = SourceSpan(id='src:d:0:0', document_id='d', chapter_index=0, paragraph_index=0,
                      original_text=text, normalized_text=text)
    snapshot.source_spans = [span]
    snapshot.raw.scenes[0].end_span_id = span.id
    snapshot.raw.scenes[0].evidence_span_ids = [span.id]
    for char in snapshot.raw.characters:
        char.evidence_span_ids = [span.id]
    return snapshot.normalized().structure.scenes[0], span


def test_overview_annotations_cover_source_exactly_without_granting_approval():
    scene, span = overview_inputs()
    before = deepcopy(span)
    result = runner.overview_review(scene, span)
    fragments = result['review']['paragraphs'][0]['fragments']
    assert ''.join(f['quote'] for f in fragments) == span.normalized_text
    assert [f['layer'] for f in fragments] == ['BACKGROUND'] * 3 + ['CURRENT_EVENT']
    assert [f['time_anchor']['quote'] for f in fragments] == ['第二天', '第三天', '年终', '下午']
    assert result['semantic_verification'] == 'EXPLICIT_REVIEWER_JUDGMENT'
    assert span == before


@pytest.mark.parametrize('replacement', ['第三天', '某天', '当天'])
def test_overview_plan_rejects_changed_source_markers(replacement):
    scene, span = overview_inputs()
    span.normalized_text = span.normalized_text.replace('第二天', replacement)
    with pytest.raises(ValueError):
        runner.overview_review(scene, span)


async def test_changed_parent_is_rejected_before_any_checkpoint_or_output(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, 'PARENT', tmp_path)
    monkeypatch.setattr(runner, 'DEST', tmp_path / 'output')
    monkeypatch.setattr(runner, 'sha', lambda path: 'changed')
    with pytest.raises(ValueError, match='PARENT_EVIDENCE_CHANGED'):
        await runner.prepare(save=True)
    assert list(tmp_path.iterdir()) == []

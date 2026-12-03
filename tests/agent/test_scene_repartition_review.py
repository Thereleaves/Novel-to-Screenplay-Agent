"""Adjacent ranges are explicit; merging a heading must not lift a review gate."""
from copy import deepcopy

import pytest

from packages.agent.scene_partition_review import (
    SceneRepartitionDecision,
    parse_partition_decision,
    partition_scene,
    replay_scene_partition,
)
from packages.agent.structure_normalization import RawScene, RawUnresolved
from tests.agent.test_scene_partition_review import inputs, resolve


def adjacent():
    snapshot, spans, old = inputs()
    # One mixed scene followed by a low-confidence heading, plus an unselected scene.
    spans[2].normalized_text = spans[2].original_text = "二"
    fourth = spans[1].model_copy(deep=True, update={"id": "src:d:0:3", "paragraph_index": 3})
    spans.append(fourth)
    snapshot.source_spans = deepcopy(spans)
    snapshot.raw.characters = snapshot.raw.characters[:1]
    snapshot.raw.scenes[0].end_span_id = spans[1].id
    snapshot.raw.scenes[0].evidence_span_ids = [s.id for s in spans[:2]]
    snapshot.raw.scenes[0].cast_mentions = ["林青"]
    snapshot.raw.scenes.extend([
        RawScene(start_span_id=spans[2].id, end_span_id=spans[2].id, summary="二",
                 cast_mentions=[], confidence=0.6, evidence_span_ids=[spans[2].id]),
        RawScene(start_span_id=fourth.id, end_span_id=fourth.id, summary="下一场",
                 cast_mentions=["林青"], confidence=0.9, evidence_span_ids=[fourth.id]),
    ])
    data = old.model_dump(mode="json")
    data["end_scene_index"] = 1
    data["parts"] = []
    for first, last in [(0, 0), (1, 2)]:
        citation = {"span_id": spans[first].id, "quote": spans[first].normalized_text}
        data["parts"].append({"start_span_id": spans[first].id, "end_span_id": spans[last].id,
            "summary": spans[first].normalized_text, "location": "客厅", "citations": [citation],
            "cast": [{"name": "林青", "citations": [citation], "reason": "原文在场"}],
            "boundary_reason": "拆开混场并将无事件的标题保留在前一区间来源中。"})
    return snapshot, spans, SceneRepartitionDecision.model_validate(data)


def confirmation(spans, part_index=1):
    return {"part_index": part_index, "citations": [{"span_id": spans[1].id, "quote": spans[1].normalized_text}],
            "reason": "已核对第二个新区间的来源边界；标题不是独立事件，不提高模型置信度。"}


def test_repartition_splits_mixed_scene_merges_heading_without_confidence_laundering():
    snapshot, spans, decision = adjacent()
    before = deepcopy(snapshot)
    after, receipt = resolve(snapshot, spans, decision)
    assert snapshot == before and receipt["version"] == 2
    assert after.raw.characters == snapshot.raw.characters and after.source_spans == spans
    assert after.raw.scenes[-1] == snapshot.raw.scenes[-1]
    assert [s.confidence for s in after.raw.scenes] == [0.8, 0.6, 0.9]
    assert all(s.time_of_day == "UNKNOWN" and s.beats == [] for s in after.raw.scenes[:2])
    assert after.normalized().pending_review_ids == ["scene:p:0002"]
    assert [sid for s in after.normalized().structure.scenes for sid in s.source_span_ids] == [s.id for s in spans]
    assert replay_scene_partition(snapshot, source_spans=spans, receipt=receipt) == after


def test_pure_merge_of_two_scenes_keeps_heading_and_unselected_scene():
    snapshot, spans, decision = adjacent()
    decision.parts[0].end_span_id = spans[2].id
    decision.parts = decision.parts[:1]
    after, receipt = resolve(snapshot, spans, decision)
    assert len(after.raw.scenes) == 2 and after.raw.scenes[0].confidence == 0.6
    assert after.normalized().structure.scenes[0].source_span_ids == [s.id for s in spans[:3]]
    assert after.raw.scenes[1] == snapshot.raw.scenes[-1]
    assert replay_scene_partition(snapshot, source_spans=spans, receipt=receipt) == after


def test_scene_confirmation_is_explicit_receipted_and_does_not_increase_confidence():
    snapshot, spans, decision = adjacent()
    data = decision.model_dump(mode="json")
    data["scene_confirmations"] = [confirmation(spans)]
    after, receipt = resolve(snapshot, spans, parse_partition_decision(data))
    assert after.normalized().pending_review_ids == []
    assert after.raw.scenes[1].confidence == 0.6
    assert after.confirmed_review_ids == ["scene:p:0002"]
    assert receipt["decision"]["reviewer"] == "AGENT"
    assert replay_scene_partition(snapshot, source_spans=spans, receipt=receipt) == after
    with pytest.raises(ValueError, match="UNCONFIRMED_SNAPSHOT"):
        resolve(after, spans, decision)


@pytest.mark.parametrize("change", ["empty", "bool", "same", "reverse_range", "outside", "gap",
    "overlap", "reverse_parts", "omit_heading", "consume_unselected", "foreign", "quote", "missing_start",
    "fake_location", "fake_cast", "confidence", "duplicate_confirmation", "foreign_confirmation",
    "confirmation_quote", "confirmation_not_pending", "confirmation_outside", "cast_outside",
    "unresolved_confirmation"])
def test_invalid_adjacent_decisions_are_atomic(change):
    snapshot, spans, decision = adjacent()
    data = decision.model_dump(mode="json")
    if change == "empty":
        data["parts"] = []
    elif change == "bool":
        data["end_scene_index"] = True
    elif change == "same":
        data["end_scene_index"] = 0
    elif change == "reverse_range":
        data["scene_index"], data["end_scene_index"] = 1, 0
    elif change == "outside":
        data["end_scene_index"] = 9
    elif change == "gap":
        data["parts"][1]["start_span_id"] = spans[2].id
    elif change == "overlap":
        data["parts"][0]["end_span_id"] = spans[1].id
    elif change == "reverse_parts":
        data["parts"].reverse()
    elif change == "omit_heading":
        data["parts"][1]["end_span_id"] = spans[1].id
    elif change == "consume_unselected":
        data["parts"][1]["end_span_id"] = spans[3].id
    elif change == "foreign":
        data["parts"][1]["end_span_id"] = "src:foreign:0:0"
    elif change == "quote":
        data["parts"][1]["citations"][0]["quote"] = "编造"
    elif change == "missing_start":
        data["parts"][1]["citations"] = [{"span_id": spans[2].id, "quote": "二"}]
    elif change == "fake_location":
        data["parts"][1]["location"] = "机场"
    elif change == "fake_cast":
        data["parts"][1]["cast"][0]["name"] = "不存在"
    elif change == "confidence":
        data["parts"][1]["confidence"] = 1.0
    elif change == "cast_outside":
        data["parts"][1]["cast"][0]["citations"] = [{"span_id": spans[3].id, "quote": spans[3].normalized_text}]
    else:
        item = confirmation(spans)
        data["scene_confirmations"] = [item]
        if change == "duplicate_confirmation":
            data["scene_confirmations"] *= 2
        elif change == "foreign_confirmation":
            item["citations"][0] = {"span_id": spans[0].id, "quote": spans[0].normalized_text}
        elif change == "confirmation_quote":
            item["citations"][0]["quote"] = "编造"
        elif change == "confirmation_not_pending":
            item["part_index"] = 0
        elif change == "confirmation_outside":
            item["part_index"] = 2  # Existing, but unselected, scene is not a new part.
        else:
            snapshot.raw.unresolved = [RawUnresolved(kind="ENTITY_UNSURE", mention="叔父",
                candidates=[], span_ids=[spans[0].id], reason="身份未明确")]
    before = deepcopy(snapshot)
    with pytest.raises(ValueError):
        resolve(snapshot, spans, parse_partition_decision(data))
    assert snapshot == before


@pytest.mark.parametrize("boundary", ["internal", "external"])
def test_repartition_cannot_cut_quotes_at_internal_or_external_boundary(boundary):
    snapshot, spans, decision = adjacent()
    left, right = (0, 1) if boundary == "internal" else (2, 3)
    spans[left].normalized_text += "：“没说完"
    spans[right].normalized_text += "。”"
    snapshot.source_spans = deepcopy(spans)
    with pytest.raises(ValueError, match="CUTS_QUOTATION"):
        resolve(snapshot, spans, decision)


@pytest.mark.parametrize("field,value", [("version", 1), ("version", True), ("version", 2.0),
    ("after_fingerprint", "tampered"), ("semantic_verification", "AUTO_APPROVED"), ("before", {})])
def test_range_receipt_cannot_be_downgraded_or_tampered(field, value):
    snapshot, spans, decision = adjacent()
    _, receipt = resolve(snapshot, spans, decision)
    receipt[field] = value
    with pytest.raises(ValueError):
        replay_scene_partition(snapshot, source_spans=spans, receipt=receipt)


def test_legacy_decision_and_http_normalization_have_no_new_default_fields():
    from apps.api.chapter_experiment import Command

    snapshot, spans, decision = inputs()
    encoded = decision.model_dump(mode="json")
    command = Command(request_id="legacy", source_sha256="a" * 64, expected_revision=1,
                      action="review_scene_partition", arguments={"decision": encoded})
    assert command.arguments == {"decision": encoded}
    after, receipt = resolve(snapshot, spans, decision)
    assert receipt["version"] == 1
    assert receipt["decision"] == {k: v for k, v in encoded.items() if k != "character_confirmations"}
    assert replay_scene_partition(snapshot, source_spans=spans, receipt=receipt) == after
    with pytest.raises(ValueError):
        parse_partition_decision({**encoded, "scene_confirmations": []})


def test_stale_source_changed_and_invalid_construct_are_rejected():
    snapshot, spans, decision = adjacent()
    with pytest.raises(ValueError, match="STALE"):
        partition_scene(snapshot, source_spans=spans, decision=decision, expected_fingerprint="stale")
    with pytest.raises(ValueError, match="SOURCE_MISMATCH"):
        resolve(snapshot, spans[:-1], decision)
    with pytest.raises(ValueError):
        resolve(snapshot, spans, decision.model_copy(update={"end_scene_index": True}))
    with pytest.raises(ValueError):
        parse_partition_decision(None)

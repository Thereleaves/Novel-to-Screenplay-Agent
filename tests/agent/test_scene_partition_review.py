import hashlib
import json
import os
from copy import deepcopy
from pathlib import Path

import pytest

from packages.agent.scene_partition_review import (
    ScenePartitionDecision,
    parse_partition_decision,
    partition_scene,
    replay_scene_partition,
)
from packages.agent.structure_review import StructureReviewSnapshot
from packages.domain import SourceSpan


def inputs():
    texts = ["林青在客厅说起远方的叔父。", "林青随后关上客厅的窗。", "三个月后，林青在书房与苏晚见面。"]
    spans = [SourceSpan(id=f"src:d:0:{i}", document_id="d", chapter_index=0, paragraph_index=i,
                        original_text=t, normalized_text=t) for i, t in enumerate(texts)]
    snapshot = StructureReviewSnapshot.model_validate({
        "project_id": "p", "chapter_id": "chapter:p:0001", "source_spans": spans,
        "raw": {"characters": [{"mention": name, "confidence": 0.9,
                                "evidence_span_ids": [spans[i].id]}
                               for name, i in [("林青", 0), ("苏晚", 2), ("叔父", 0)]],
                "scenes": [{"start_span_id": spans[0].id, "end_span_id": spans[2].id,
                            "summary": "多次交谈", "location": "客厅", "time_of_day": "DAY",
                            "beats": ["误合并的事件"], "cast_mentions": ["林青", "苏晚", "叔父"],
                            "confidence": 0.8, "evidence_span_ids": [s.id for s in spans]}]}})
    parts = []
    for start, end, location, cast in [(0, 1, "客厅", ["林青"]), (2, 2, "书房", ["林青", "苏晚"])]:
        citation = {"span_id": spans[start].id, "quote": texts[start]}
        parts.append({"start_span_id": spans[start].id, "end_span_id": spans[end].id,
                      "summary": texts[start], "location": location, "boundary_reason": "原文时空依据",
                      "citations": [citation], "cast": [{"name": name, "citations": [citation],
                                                         "reason": "原文明确在场"} for name in cast]})
    decision = ScenePartitionDecision.model_validate({"scene_index": 0, "parts": parts,
                  "reviewer": "AGENT", "reason": "原文明确间隔三个月并改变地点。"})
    return snapshot, spans, decision


def resolve(snapshot, spans, decision):
    return partition_scene(snapshot, source_spans=spans, decision=decision,
                           expected_fingerprint=snapshot.fingerprint())


def restatement():
    snapshot, spans, decision = inputs()
    raw = decision.model_dump(mode='json')
    raw['revision_kind'] = 'RESTATE_SINGLE_SCENE'
    raw['parts'] = [raw['parts'][0]]
    raw['parts'][0]['end_span_id'] = spans[-1].id
    raw['parts'][0]['location'] = None
    return snapshot, spans, raw


def test_single_scene_restatement_preserves_coverage_and_binds_review_reason():
    snapshot, spans, raw = restatement()
    before = deepcopy(snapshot)
    after, receipt = resolve(snapshot, spans, parse_partition_decision(raw))
    assert snapshot == before
    assert len(after.raw.scenes) == 1
    assert after.raw.scenes[0].time_of_day == 'UNKNOWN'
    assert after.raw.scenes[0].confidence == snapshot.raw.scenes[0].confidence
    assert after.normalized().structure.scenes[0].source_span_ids == [s.id for s in spans]
    assert receipt['version'] == 6
    assert replay_scene_partition(snapshot, source_spans=spans, receipt=receipt) == after
    receipt['decision']['reason'] += 'changed'
    with pytest.raises(ValueError, match='PARTITION_RECEIPT_MISMATCH'):
        replay_scene_partition(snapshot, source_spans=spans, receipt=receipt)


@pytest.mark.parametrize('change', ['omit', 'split', 'location', 'kind', 'range', 'legacy'])
def test_single_scene_restatement_rejects_invalid_or_implicit_revision(change):
    snapshot, spans, raw = restatement()
    before = deepcopy(snapshot)
    if change == 'omit':
        raw['parts'][0]['end_span_id'] = spans[0].id
    elif change == 'split':
        raw['parts'].append(deepcopy(raw['parts'][0]))
    elif change == 'location':
        raw['parts'][0]['location'] = '不存在的地点'
    elif change == 'kind':
        raw['revision_kind'] = 'AUTO_APPROVE'
    elif change == 'range':
        raw['end_scene_index'] = 1
    elif change == 'legacy':
        raw.pop('revision_kind')
    with pytest.raises(ValueError):
        resolve(snapshot, spans, parse_partition_decision(raw))
    assert snapshot == before


@pytest.mark.parametrize('invalid', [None, 'duplicate', 'quote', 'foreign', 'not_pending'])
def test_explicit_low_confidence_identity_is_not_cast_confirmation(invalid):
    snapshot, spans, decision = inputs()
    snapshot.raw.characters[2].confidence = 0.5
    raw = decision.model_dump(mode='json')
    confirmation = {'character_id': 'char:p:0003',
        'citations': [{'span_id': spans[0].id, 'quote': spans[0].normalized_text}],
        'reason': '叔父为被提及人物，不在现场'}
    raw['character_confirmations'] = [confirmation]
    if invalid == 'duplicate':
        raw['character_confirmations'].append(deepcopy(confirmation))
    elif invalid == 'quote':
        confirmation['citations'][0]['quote'] = '编造'
    elif invalid == 'foreign':
        confirmation['citations'][0]['span_id'] = 'src:other:0:0'
    elif invalid == 'not_pending':
        confirmation['character_id'] = 'char:p:0001'
    parsed = ScenePartitionDecision.model_validate(raw)
    if invalid:
        with pytest.raises(ValueError):
            resolve(snapshot, spans, parsed)
    else:
        after, receipt = resolve(snapshot, spans, parsed)
        assert after.normalized().pending_review_ids == []
        assert all('叔父' not in s.cast_mentions for s in after.raw.scenes)
        assert after.raw.characters[2].confidence == 0.5
        assert replay_scene_partition(snapshot, source_spans=spans, receipt=receipt) == after


def test_partition_preserves_source_characters_and_replays_without_mutation():
    snapshot, spans, decision = inputs()
    before = deepcopy(snapshot)
    updated, receipt = resolve(snapshot, spans, decision)
    assert snapshot == before
    assert updated.raw.characters == snapshot.raw.characters
    assert updated.source_spans == spans and updated.version == 2
    assert [s.cast_mentions for s in updated.raw.scenes] == [["林青"], ["林青", "苏晚"]]
    assert all(s.time_of_day == "UNKNOWN" and s.confidence == 0.8 and s.beats == []
               for s in updated.raw.scenes)
    assert [sid for s in updated.normalized().structure.scenes for sid in s.source_span_ids] == [s.id for s in spans]
    assert replay_scene_partition(snapshot, source_spans=spans, receipt=receipt) == updated


@pytest.mark.parametrize("change", ["gap", "overlap", "reverse", "omit_end", "foreign", "scene",
                                    "quote", "cross_quote", "boundary", "cast", "duplicate_cast",
                                    "cast_quote", "duplicate_citation", "location", "reason", "extra"])
def test_invalid_decision_is_atomic(change):
    snapshot, spans, decision = inputs()
    before = deepcopy(snapshot)
    raw = decision.model_dump(mode="json")
    if change == "gap":
        raw["parts"][0]["end_span_id"] = spans[0].id
    elif change == "overlap":
        raw["parts"][0]["end_span_id"] = spans[2].id
    elif change == "reverse":
        raw["parts"].reverse()
    elif change == "omit_end":
        raw["parts"][1]["start_span_id"] = spans[1].id
        raw["parts"][1]["end_span_id"] = spans[1].id
    elif change == "foreign":
        raw["parts"][1]["end_span_id"] = "src:d:0:99"
    elif change == "scene":
        raw["scene_index"] = 3
    elif change == "quote":
        raw["parts"][0]["citations"][0]["quote"] = "编造"
    elif change == "cross_quote":
        raw["parts"][0]["citations"] = raw["parts"][1]["citations"]
    elif change == "boundary":
        raw["parts"][0]["citations"] = [{"span_id": spans[1].id, "quote": spans[1].normalized_text}]
    elif change == "cast":
        raw["parts"][0]["cast"][0]["name"] = "不存在的人物"
    elif change == "duplicate_cast":
        raw["parts"][0]["cast"] *= 2
    elif change == "cast_quote":
        raw["parts"][0]["cast"][0]["citations"][0]["quote"] = "客厅"
    elif change == "duplicate_citation":
        raw["parts"][0]["citations"] *= 2
    elif change == "location":
        raw["parts"][0]["location"] = "机场"
    elif change == "reason":
        raw["reason"] = " "
    else:
        raw["parts"][0]["confidence"] = 1.0
    with pytest.raises(ValueError):
        resolve(snapshot, spans, ScenePartitionDecision.model_validate(raw))
    assert snapshot == before


@pytest.mark.parametrize("field", ["before", "after_fingerprint", "semantic_verification", "version", "extra"])
def test_receipt_tampering(field):
    snapshot, spans, decision = inputs()
    _, receipt = resolve(snapshot, spans, decision)
    receipt[field] = "tampered"
    with pytest.raises(ValueError):
        replay_scene_partition(snapshot, source_spans=spans, receipt=receipt)


def test_stale_and_source_mutation_rejected():
    snapshot, spans, decision = inputs()
    with pytest.raises(ValueError, match="STALE"):
        partition_scene(snapshot, source_spans=spans, decision=decision, expected_fingerprint="stale")
    changed = deepcopy(spans)
    changed[0].normalized_text += "变化"
    with pytest.raises(ValueError, match="SOURCE_MISMATCH"):
        resolve(snapshot, changed, decision)


def test_cross_paragraph_quotation_cannot_be_cut():
    snapshot, spans, decision = inputs()
    spans[1].normalized_text = "林青说：“还没有说完"
    spans[2].normalized_text = "三个月后，林青在书房与苏晚见面。”"
    snapshot.source_spans = deepcopy(spans)
    with pytest.raises(ValueError, match="CUTS_QUOTATION"):
        resolve(snapshot, spans, decision)


def test_other_issues_and_low_confidence_preserved():
    snapshot, spans, decision = inputs()
    snapshot.raw.scenes[0].confidence = 0.2
    from packages.agent.structure_normalization import RawUnresolved
    snapshot.raw.unresolved = [RawUnresolved(kind="ENTITY_UNSURE", mention="叔父", candidates=[],
                               span_ids=[spans[0].id], reason="身份待核")]
    updated, _ = resolve(snapshot, spans, decision)
    assert updated.raw.unresolved == snapshot.raw.unresolved
    assert all(s.confidence == 0.2 for s in updated.raw.scenes)
    assert updated.normalized().pending_review_ids


def test_antecedent_requires_earlier_source_and_separate_local_evidence():
    snapshot, spans, decision = inputs()
    spans[2].normalized_text = "三个月后，他在书房与苏晚见面。"
    snapshot.source_spans = deepcopy(spans)
    data = decision.model_dump(mode="json")
    part = data["parts"][1]
    part["citations"][0]["quote"] = spans[2].normalized_text
    for cast in part["cast"]:
        cast["citations"][0]["quote"] = spans[2].normalized_text
    antecedent = {"span_id": spans[0].id, "quote": spans[0].normalized_text}
    part["cast"][0]["antecedent_citations"] = [antecedent]
    updated, receipt = resolve(snapshot, spans, ScenePartitionDecision.model_validate(data))
    assert updated.raw.scenes[1].evidence_span_ids == [spans[2].id]
    assert replay_scene_partition(snapshot, source_spans=spans, receipt=receipt) == updated
    part["cast"][0]["antecedent_citations"] = [part["citations"][0]]
    with pytest.raises(ValueError, match="INVALID_PARTITION_CITATION"):
        resolve(snapshot, spans, ScenePartitionDecision.model_validate(data))


@pytest.mark.skipif(os.environ.get("NATURAL_10K_EVIDENCE") != "1", reason="private real evidence opt-in")
def test_saved_candidate_minimum_boundary_revision_readonly():
    from packages.agent.entity_separation_review import (
        EntitySeparationDecision,
        replay_entity_separation,
        separate_entity,
    )

    path = Path("data/real_acceptance/natural-10k-guduzhe-live-20261126/result-step-1-analyze.json")
    content = path.read_bytes()
    assert hashlib.sha256(content).hexdigest() == "16722df252185d0606d8a644d4b47ae191a96fc1052ac1b3e15eaaf0f318ac39"
    snapshot = StructureReviewSnapshot.model_validate(
        json.loads(content)["snapshot"]["candidate"]["structure_review_snapshot"])
    by_index = {s.paragraph_index: s for s in snapshot.source_spans}

    def cite(index):
        span = by_index[index]
        return {"span_id": span.id, "quote": span.normalized_text}

    decision = ScenePartitionDecision.model_validate({
        "scene_index": 1, "reviewer": "AGENT",
        "reason": "至少拆开36段明确发生于三个月后、叙述者寓所的事件；排除仅被谈及的房东和堂兄。前半区间仍待进一步复核。",
        "parts": [
            {"start_span_id": by_index[18].id, "end_span_id": by_index[35].id,
             "summary": "客厅交谈及背景概述，内部事件层次仍待复核。", "location": "客厅",
             "boundary_reason": "保留原区间起点；不声称内部为单次连续事件。",
             "citations": [cite(18), cite(19)],
             "cast": [{"name": name, "citations": [cite(i)], "reason": "本区间原文描写参与交谈或进入客厅。"}
                      for name, i in [("我", 19), ("魏连殳", 19), ("大良", 22), ("二良", 22)]]},
            {"start_span_id": by_index[36].id, "end_span_id": by_index[52].id,
             "summary": "三个月后，叙述者与连殳在叙述者寓所交谈，谈及堂兄父子。",
             "location": "我的寓里", "boundary_reason": "36段明确三月间隔并转换到叙述者寓所。",
             "citations": [cite(36)],
             "cast": [{"name": "我", "citations": [cite(36)], "reason": "第一人称叙述者在自己的寓所交谈。"},
                      {"name": "魏连殳", "citations": [cite(36), cite(40)], "antecedent_citations": [cite(19)],
                       "reason": "19段连殳为前文谈话对象；36–40段描述对方首次到叙述者寓所交谈。"}]}]})
    updated, receipt = resolve(snapshot, snapshot.source_spans, decision)
    assert len(updated.raw.scenes) == 4
    assert updated.raw.scenes[0] == snapshot.raw.scenes[0]
    assert updated.raw.scenes[-1] == snapshot.raw.scenes[-1]
    assert updated.raw.scenes[2].cast_mentions == ["我", "魏连殳"]
    assert updated.raw.unresolved == snapshot.raw.unresolved  # Grandmothers still unresolved.
    assert updated.normalized().pending_review_ids
    assert replay_scene_partition(snapshot, source_spans=snapshot.source_spans, receipt=receipt) == updated
    split_decision = EntitySeparationDecision.model_validate({
        "review_id": "structure-issue:natural-guduzhe:0", "character_index": 2,
        "identities": [{"name": name, "citations": [cite(i)]}
                       for name, i in [("连殳的祖母", 4), ("大良们的祖母", 57)]],
        "retired_aliases": ["祖母"], "reason": "亲属关系不同，明确拆分。",
        "scene_casts": [{"scene_index": 0, "names": ["连殳的祖母"]},
                        {"scene_index": 2, "names": ["大良们的祖母"]}]})
    split, split_receipt = separate_entity(snapshot, source_spans=snapshot.source_spans,
        decision=split_decision, expected_fingerprint=snapshot.fingerprint())
    partitioned, partition_receipt = resolve(split, split.source_spans, decision)
    restored_split = replay_entity_separation(snapshot, source_spans=snapshot.source_spans,
                                               receipt=split_receipt)
    assert replay_scene_partition(restored_split, source_spans=snapshot.source_spans,
                                  receipt=partition_receipt) == partitioned
    with pytest.raises(ValueError, match="RECEIPT_MISMATCH"):
        replay_scene_partition(snapshot, source_spans=snapshot.source_spans, receipt=partition_receipt)
    assert path.read_bytes() == content

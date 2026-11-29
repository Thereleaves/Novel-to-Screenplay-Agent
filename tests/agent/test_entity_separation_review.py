import hashlib
import json
import os
from copy import deepcopy
from pathlib import Path

import pytest

from packages.agent.entity_separation_review import (
    EntitySeparationDecision,
    replay_entity_separation,
    separate_entity,
)
from packages.agent.structure_review import StructureReviewSnapshot
from packages.domain import SourceSpan


def inputs():
    spans = [SourceSpan(id=f"src:d:0:{i}", document_id="d", chapter_index=0,
                        paragraph_index=i, original_text=t, normalized_text=t)
             for i, t in enumerate(["连殳的祖母去世了。", "大良们的祖母在窗前说话。"])]
    snapshot = StructureReviewSnapshot.model_validate({
        "project_id": "p", "chapter_id": "chapter:p:0001", "source_spans": spans,
        "raw": {
            "characters": [{"mention": "连殳的祖母", "aliases": ["祖母", "大良们的祖母"],
                            "confidence": 0.8, "traits": ["混合特征"],
                            "evidence_span_ids": [s.id for s in spans]}],
            "scenes": [{"start_span_id": s.id, "end_span_id": s.id, "summary": "事件",
                        "cast_mentions": ["祖母"], "confidence": 0.9,
                        "evidence_span_ids": [s.id]} for s in spans],
            "unresolved": [{"kind": "ENTITY_UNSURE", "mention": "祖母", "candidates": [],
                            "span_ids": [s.id for s in spans], "reason": "不同家庭"}]}})
    decision = EntitySeparationDecision.model_validate({
        "review_id": "structure-issue:p:0", "character_index": 0,
        "identities": [{"name": name, "citations": [{"span_id": s.id, "quote": s.normalized_text}]}
                       for name, s in zip(["连殳的祖母", "大良们的祖母"], spans)],
        "retired_aliases": ["祖母"],
        "scene_casts": [{"scene_index": i, "names": [name]}
                        for i, name in enumerate(["连殳的祖母", "大良们的祖母"])],
        "reason": "原文明确区分家庭关系，不能视为同一人。"})
    return snapshot, spans, decision


def resolve(snapshot, spans, decision):
    return separate_entity(snapshot, source_spans=spans, decision=decision,
                           expected_fingerprint=snapshot.fingerprint())


def test_split_and_detached_replay_preserve_source_and_other_content():
    snapshot, spans, decision = inputs()
    original = deepcopy(snapshot)
    updated, receipt = resolve(snapshot, spans, decision)
    assert snapshot == original
    assert updated.source_spans == spans
    assert updated.version == 2
    assert updated.raw.unresolved == []
    assert [c.mention for c in updated.raw.characters] == [i.name for i in decision.identities]
    assert all(c.confidence == 0.8 and not c.traits for c in updated.raw.characters)
    assert updated.raw.scenes[0].summary == snapshot.raw.scenes[0].summary
    assert updated.raw.scenes[1].cast_mentions == ["大良们的祖母"]
    assert replay_entity_separation(snapshot, source_spans=spans, receipt=receipt) == updated
    receipt["before"]["version"] = 99
    assert snapshot == original
    with pytest.raises(ValueError, match="RECEIPT_MISMATCH"):
        replay_entity_separation(snapshot, source_spans=spans, receipt=receipt)


@pytest.mark.parametrize("change", ["invent", "overlap", "omit_alias", "missing_cast", "duplicate_cast",
                                    "wrong_scene", "quote", "future", "duplicate_citation",
                                    "issue", "character", "no_name", "blank"])
def test_invalid_decision_never_mutates(change):
    snapshot, spans, decision = inputs()
    before = snapshot.model_dump_json()
    data = decision.model_dump(mode="json")
    if change == "invent":
        data["identities"][1]["name"] = "房东"
    elif change == "overlap":
        data["identities"][0]["aliases"] = ["大良们的祖母"]
    elif change == "omit_alias":
        data["retired_aliases"] = []
    elif change == "missing_cast":
        data["scene_casts"].pop()
    elif change == "duplicate_cast":
        data["scene_casts"][1] = data["scene_casts"][0]
    elif change == "wrong_scene":
        data["scene_casts"][0]["names"] = ["大良们的祖母"]
    elif change == "quote":
        data["identities"][0]["citations"][0]["quote"] = "编造"
    elif change == "future":
        data["identities"][0]["citations"][0]["span_id"] = "src:d:0:99"
    elif change == "duplicate_citation":
        data["identities"][0]["citations"] *= 2
    elif change == "issue":
        data["review_id"] = "structure-issue:p:99"
    elif change == "character":
        data["character_index"] = 1
    elif change == "no_name":
        data["identities"][0]["citations"][0]["quote"] = "去世了"
    else:
        data["reason"] = " "
    with pytest.raises(ValueError):
        resolve(snapshot, spans, EntitySeparationDecision.model_validate(data))
    assert snapshot.model_dump_json() == before


def test_sibling_issue_and_low_confidence_not_cleared():
    snapshot, spans, decision = inputs()
    snapshot.raw.unresolved.append(snapshot.raw.unresolved[0].model_copy(deep=True))
    snapshot.raw.scenes[0].confidence = 0.1
    updated, _ = resolve(snapshot, spans, decision)
    assert len(updated.raw.unresolved) == 1
    assert updated.normalized().pending_review_ids


def test_caller_owned_source_and_stale_snapshot_are_checked():
    snapshot, spans, decision = inputs()
    binding = snapshot.fingerprint()
    snapshot.version += 1
    with pytest.raises(ValueError, match="STALE"):
        separate_entity(snapshot, source_spans=spans, decision=decision, expected_fingerprint=binding)
    altered = deepcopy(spans)
    altered[0].normalized_text += "改动"
    with pytest.raises(ValueError, match="SOURCE_MISMATCH"):
        resolve(snapshot, altered, decision)


@pytest.mark.parametrize("field", ["decision", "version", "after_fingerprint", "semantic_verification", "extra"])
def test_receipt_tampering(field):
    snapshot, spans, decision = inputs()
    _, receipt = resolve(snapshot, spans, decision)
    receipt[field] = "tampered"
    with pytest.raises(ValueError):
        replay_entity_separation(snapshot, source_spans=spans, receipt=receipt)


@pytest.mark.skipif(os.environ.get("NATURAL_10K_EVIDENCE") != "1", reason="private real evidence opt-in")
def test_saved_real_candidate_readonly_split_and_replay():
    path = Path("data/real_acceptance/natural-10k-guduzhe-live-20261126/result-step-1-analyze.json")
    content = path.read_bytes()
    assert hashlib.sha256(content).hexdigest() == "16722df252185d0606d8a644d4b47ae191a96fc1052ac1b3e15eaaf0f318ac39"
    snapshot = StructureReviewSnapshot.model_validate(
        json.loads(content)["snapshot"]["candidate"]["structure_review_snapshot"])
    source = {s.paragraph_index: s for s in snapshot.source_spans}
    decision = EntitySeparationDecision.model_validate({
        "review_id": "structure-issue:natural-guduzhe:0", "character_index": 2,
        "identities": [{"name": name, "citations": [{"span_id": source[i].id,
                         "quote": source[i].normalized_text}]}
                       for name, i in [("连殳的祖母", 4), ("大良们的祖母", 57)]],
        "retired_aliases": ["祖母"],
        "scene_casts": [{"scene_index": 0, "names": ["连殳的祖母"]},
                        {"scene_index": 2, "names": ["大良们的祖母"]}],
        "reason": "两处原文分别指向连殳的亲属与大良们的亲属；撤销不区分身份的祖母别名。"})
    updated, receipt = resolve(snapshot, snapshot.source_spans, decision)
    assert len(updated.raw.characters) == len(snapshot.raw.characters) + 1
    assert updated.raw.scenes[1] == snapshot.raw.scenes[1]
    assert replay_entity_separation(snapshot, source_spans=snapshot.source_spans,
                                    receipt=receipt) == updated
    assert path.read_bytes() == content

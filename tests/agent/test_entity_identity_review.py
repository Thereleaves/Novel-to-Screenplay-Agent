from copy import deepcopy

import pytest

from packages.agent.entity_identity_review import (
    EntityIdentityDecision,
    identity_context_fingerprint,
    replay_entity_identity,
    resolve_entity_identity,
)
from packages.agent.structure_review import StructureReviewSnapshot, confirm_structure_item
from packages.domain import SourceSpan, StoryStructure


def inputs():
    spans = [SourceSpan(id=f"src:d:{i}:0", document_id="d", chapter_index=i,
                        paragraph_index=0, original_text=text, normalized_text=text)
             for i, text in enumerate(["陈岳就是老陈。", "老陈来了。", "陈岳就是老陈。"])]
    snapshot = StructureReviewSnapshot.model_validate({
        "project_id": "p", "chapter_id": "chapter:p:0002", "source_spans": [spans[1]],
        "raw": {"characters": [{"mention": "老陈", "aliases": ["陈岳"], "confidence": 0.95,
                                "evidence_span_ids": [spans[1].id]}],
                "scenes": [{"start_span_id": spans[1].id, "end_span_id": spans[1].id,
                            "summary": "到来", "cast_mentions": ["老陈"], "confidence": 0.95,
                            "evidence_span_ids": [spans[1].id]}],
                "unresolved": [{"kind": "ENTITY_UNSURE", "mention": "老陈", "candidates": [],
                                "span_ids": [spans[1].id], "reason": "身份待复核"}]} })
    accepted = StoryStructure.model_validate({
        "characters": [{"id": "char:p:0001", "canonical_name": "陈岳"}],
        "scenes": [{"id": "scene:p:0001", "chapter_id": "chapter:p:0001", "summary": "介绍", "confidence": 0.95,
                    "source_span_ids": [spans[0].id], "cast_ids": ["char:p:0001"]}]})
    decision = EntityIdentityDecision.model_validate({
        "review_id": "structure-issue:p:0", "local_character_id": "char:p:0001",
        "target_character_id": "char:p:0001", "reason": "前章明确等同，此处复用已确认人物。",
        "citations": [{"span_id": spans[0].id, "quote": "陈岳就是老陈。"}]})
    return snapshot, accepted, spans, decision


def resolve(snapshot, accepted, spans, decision, **kwargs):
    options = {"expected_context_fingerprint": identity_context_fingerprint(
        snapshot, accepted=accepted, source_spans=spans)}
    options.update(kwargs)
    return resolve_entity_identity(snapshot, accepted=accepted, source_spans=spans,
                                   decision=decision, **options)


def test_explicit_review_preserves_raw_candidate_and_replays():
    snapshot, accepted, spans, decision = inputs()
    before = snapshot.model_dump_json()
    updated, receipt = resolve(snapshot, accepted, spans, decision)
    assert snapshot.model_dump_json() == before
    assert updated.raw.characters == snapshot.raw.characters
    assert updated.raw.scenes == snapshot.raw.scenes
    assert updated.version == 2
    assert updated.normalized().pending_review_ids == []
    assert receipt["before"] == snapshot.model_dump(mode="json")
    assert replay_entity_identity(snapshot, accepted=accepted, source_spans=spans,
                                  receipt=receipt) == updated
    with pytest.raises(ValueError, match="STALE"):
        replay_entity_identity(updated, accepted=accepted, source_spans=spans, receipt=receipt)


@pytest.mark.parametrize("change", ["future", "quote", "missing", "duplicate", "target",
                                    "local", "issue", "blank_reason", "name_absent"])
def test_invalid_decisions_fail_without_mutation(change):
    snapshot, accepted, spans, decision = inputs()
    data = decision.model_dump(mode="json")
    if change == "future":
        data["citations"][0]["span_id"] = spans[2].id
    elif change == "quote":
        data["citations"][0]["quote"] = "陈岳不是老陈。"
    elif change == "missing":
        data["citations"] = []
    elif change == "duplicate":
        data["citations"] *= 2
    elif change == "target":
        data["target_character_id"] = "char:p:0002"
    elif change == "local":
        data["local_character_id"] = "char:p:0002"
    elif change == "issue":
        data["review_id"] = "structure-issue:p:1"
    elif change == "blank_reason":
        data["reason"] = "  "
    else:
        data["citations"][0]["quote"] = "陈岳"
    before = snapshot.model_dump_json()
    with pytest.raises(ValueError):
        resolve(snapshot, accepted, spans, EntityIdentityDecision.model_validate(data))
    assert snapshot.model_dump_json() == before


def test_sibling_entity_and_low_confidence_remain_blocking():
    snapshot, accepted, spans, decision = inputs()
    snapshot.raw.unresolved.append(snapshot.raw.unresolved[0].model_copy(deep=True))
    snapshot.raw.scenes[0].confidence = 0.2
    updated, _ = resolve(snapshot, accepted, spans, decision)
    assert len(updated.raw.unresolved) == 1
    core = updated.normalized()
    assert core.unresolved and core.pending_review_ids
    with pytest.raises(ValueError, match="resolve alias/entity"):
        confirm_structure_item(updated, expected_fingerprint=updated.fingerprint(),
                               review_id=core.pending_review_ids[0])


@pytest.mark.parametrize("change", ["source", "registry", "candidate"])
def test_context_binding_covers_source_registry_and_candidate(change):
    snapshot, accepted, spans, decision = inputs()
    binding = identity_context_fingerprint(snapshot, accepted=accepted, source_spans=spans)
    if change == "source":
        spans[0].normalized_text += "新内容"
    elif change == "registry":
        accepted.characters[0].aliases.append("陈先生")
    else:
        snapshot.version += 1
    with pytest.raises(ValueError, match="STALE_ENTITY_CONTEXT"):
        resolve(snapshot, accepted, spans, decision, expected_context_fingerprint=binding)


@pytest.mark.parametrize("field", ["before", "after_fingerprint", "semantic_verification", "version"])
def test_receipt_tampering_rejected(field):
    snapshot, accepted, spans, decision = inputs()
    _, receipt = resolve(snapshot, accepted, spans, decision)
    receipt[field] = "tampered"
    with pytest.raises(ValueError, match="RECEIPT_MISMATCH"):
        replay_entity_identity(snapshot, accepted=accepted, source_spans=spans, receipt=receipt)


@pytest.mark.parametrize("change", ["duplicate", "foreign", "future_accepted", "unaccepted"])
def test_source_scope_cannot_be_widened(change):
    snapshot, accepted, spans, decision = inputs()
    if change == "duplicate":
        spans.append(spans[0].model_copy())
    elif change == "foreign":
        accepted.characters[0].id = "char:other:0001"
    elif change == "future_accepted":
        accepted.scenes[0].source_span_ids = [spans[2].id]
    else:
        accepted.scenes.clear()
    with pytest.raises(ValueError):
        resolve(snapshot, accepted, spans, decision)


def test_receipt_is_detached_and_does_not_modify_inputs():
    snapshot, accepted, spans, decision = inputs()
    original = deepcopy((snapshot, accepted, spans, decision))
    _, receipt = resolve(snapshot, accepted, spans, decision)
    receipt["before"]["raw"]["characters"][0]["mention"] = "修改"
    receipt["decision"]["reason"] = "修改"
    assert (snapshot, accepted, spans, decision) == original

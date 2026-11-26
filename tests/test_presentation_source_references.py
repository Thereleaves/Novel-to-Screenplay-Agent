import json
import os
from copy import deepcopy

import pytest

from scripts import presentation_source_references as refs


@pytest.fixture
def row():
    source = {"scene": {"id": "scene", "source_span_ids": ["s1", "s2", "s3"]},
              "source_spans": [{"id": "s1", "normalized_text": "甲转述先前安排。"},
                               {"id": "s2", "normalized_text": "先别封。"},
                               {"id": "s3", "normalized_text": "先别封。"}],
              "original_dialogues": [
                  {"id": "line1", "scene_id": "scene", "speaker_id": "甲", "text": "先别封。", "source_span_ids": ["s2"]},
                  {"id": "line2", "scene_id": "scene", "speaker_id": "甲", "text": "先别封。", "source_span_ids": ["s3"]}]}
    payload = {"source": source, "adaptation_rules": "保留原说话事件，不强制叙述为台词"}
    return {"source_payload": payload, "source_payload_sha256": refs.digest(payload)}


def raw_for(row):
    return {"input_sha256": refs.digest(refs.source_payload(row)), "requirements": [
        {"check": check, "requirement": "UNCERTAIN", "presentation_scope": "UNCERTAIN", "basis": "UNCERTAIN",
         "claim": "合成测试意见，非模型判断", "reason": "不推定受托或重复成立", "presentation_reason": "待复核原文",
         "evidence_ids": ["E0001"], "speech_event_ids": []}
        for check in ("delegated_message", "narrative_repetition")]}


def test_program_offsets_and_distinct_events_without_input_mutation(row):
    before = deepcopy(row)
    payload = refs.source_payload(row)
    for evidence in payload["evidence_bank"]:
        assert evidence["start"] == 0 and evidence["end"] == len(evidence["text"])
    assert payload["evidence_bank"][1]["text"] == payload["evidence_bank"][2]["text"]
    assert payload["evidence_bank"][1]["id"] != payload["evidence_bank"][2]["id"]
    assert [e["id"] for e in payload["original_speech_events"]] == ["D0001", "D0002"]
    result = refs.assess(raw_for(row), row)
    assert result["requires_review"] and not result["semantic_support_certified"]
    assert not result["automatic_rewrite_allowed"] and not result["published"]
    assert before == row


def test_source_messages_have_schema_no_model_offsets_or_candidate(row):
    row["candidate_payload"] = {"text": "候选专用秘密"}
    messages = refs.messages(row)
    assert "候选专用秘密" not in json.dumps(messages, ensure_ascii=False)
    data = json.loads(messages[1]["content"])
    fields = data["response_schema"]["$defs"]["Requirement"]["properties"]
    assert "evidence_ids" in fields and not {"start", "end", "quote", "evidence"} & set(fields)
    assert data["input_sha256"] == refs.digest(data["input"])


@pytest.mark.parametrize("change,error", [
    ({"evidence_ids": ["E9999"]}, "INVALID_EVIDENCE_REFERENCES"),
    ({"evidence_ids": ["E0001", "E0001"]}, "INVALID_EVIDENCE_REFERENCES"),
    ({"speech_event_ids": ["D9999"]}, "INVALID_SPEECH_REFERENCES"),
    ({"speech_event_ids": ["D0001", "D0001"]}, "INVALID_SPEECH_REFERENCES"),
    ({"speech_event_ids": ["D0001"]}, "SPEECH_EVIDENCE_MISMATCH"),
    ({"presentation_scope": "EITHER_ALLOWED"}, "NONREQUIRED_MODALITY_MUST_BE_UNCERTAIN"),
])
def test_bad_references_and_unrelated_speech_rejected(row, change, error):
    raw = raw_for(row)
    raw["requirements"][0].update(change)
    with pytest.raises(ValueError, match=error):
        refs.assess(raw, row)


def test_narration_must_not_become_automatic_dialogue_requirement(row):
    raw = raw_for(row)
    raw["requirements"][0].update(requirement="REQUIRED", presentation_scope="DIALOGUE_REQUIRED",
                                  basis="NARRATIVE_INFORMATION")
    before = deepcopy(raw)
    result = refs.assess(raw, row)
    assert "DIALOGUE_REQUIREMENT_WITHOUT_BOUND_SPEECH_EVENT" in result["presentation_reviews"][0]["flags"]
    assert result["raw_response"] == before and raw == before
    assert result["requires_review"] and not result["automatic_rewrite_allowed"]


def test_bound_speech_still_not_semantic_certification(row):
    raw = raw_for(row)
    raw["requirements"][0].update(requirement="REQUIRED", presentation_scope="DIALOGUE_REQUIRED",
                                  basis="EXISTING_SPEECH_EVENT", evidence_ids=["E0002"], speech_event_ids=["D0001"])
    result = refs.assess(raw, row)
    assert result["presentation_reviews"][0]["flags"] == []
    assert result["requires_review"] and not result["semantic_support_certified"]


def test_repeated_speech_requires_two_distinct_bound_events(row):
    raw = raw_for(row)
    item = raw["requirements"][1]
    item.update(requirement="REQUIRED", presentation_scope="DIALOGUE_REQUIRED", basis="EXISTING_SPEECH_EVENT",
                evidence_ids=["E0002"], speech_event_ids=["D0001"])
    report = refs.assess(raw, row)
    assert "REPEATED_SPEECH_REQUIRES_DISTINCT_EVENTS" in report["presentation_reviews"][1]["flags"]
    item.update(evidence_ids=["E0002", "E0003"], speech_event_ids=["D0001", "D0002"])
    report = refs.assess(raw, row)
    assert report["presentation_reviews"][1]["flags"] == []
    assert not report["semantic_support_certified"]  # Even two events do not prove the model's interpretation.


@pytest.mark.parametrize("field,value", [("evidence", []), ("start", 0), ("end", 79), ("quote", "手写引用")])
def test_no_legacy_offset_or_quote_fields(row, field, value):
    raw = raw_for(row)
    raw["requirements"][0][field] = value
    with pytest.raises(ValueError):
        refs.assess(raw, row)


def test_changed_payload_stale_response_and_duplicate_check(row):
    raw = raw_for(row)
    row["source_payload"]["source"]["source_spans"][0]["normalized_text"] += "改变"
    with pytest.raises(ValueError, match="PREPARED_SOURCE_CHANGED"):
        refs.assess(raw, row)
    row["source_payload_sha256"] = refs.digest(row["source_payload"])
    with pytest.raises(ValueError, match="SOURCE_INPUT_BINDING_MISMATCH"):
        refs.assess(raw, row)
    raw = raw_for(row)
    raw["requirements"][1]["check"] = raw["requirements"][0]["check"]
    with pytest.raises(ValueError, match="UNIQUE_CHECKS_REQUIRED"):
        refs.assess(raw, row)


@pytest.mark.parametrize("change,error", [
    (lambda s: s["source_spans"].append(s["source_spans"][0]), "UNIQUE_ORDERED_SOURCE_SPANS_REQUIRED"),
    (lambda s: s["original_dialogues"][0].update(scene_id="other"), "SPEECH_EVENT_WRONG_SCENE"),
    (lambda s: s["original_dialogues"][0].update(source_span_ids=["unknown"]), "SPEECH_EVENT_UNBOUND"),
    (lambda s: s["original_dialogues"].append(s["original_dialogues"][0]), "DUPLICATE_SPEECH_EVENT"),
])
def test_invalid_source_structure(row, change, error):
    change(row["source_payload"]["source"])
    row["source_payload_sha256"] = refs.digest(row["source_payload"])
    with pytest.raises(ValueError, match=error):
        refs.source_payload(row)


def test_real_failed_source_stays_rejected_new_bank_has_exact_position():
    if os.environ.get("LIVE_BROWSER_EVIDENCE") != "1":
        pytest.skip("Requires private frozen failure; zero paid calls")
    from scripts import run_presentation_diagnostic as old

    before = {p.name: old.sha(p) for p in old.OUTPUT.iterdir()}
    manifest = old.read(old.OUTPUT / "manifest.json")
    row = old.select(manifest["inputs"], manifest["scene_id"])
    failed = old.read(old.OUTPUT / "raw-source.json")["response"]
    with pytest.raises(ValueError, match="SOURCE_QUOTE_OFFSETS_INVALID"):
        old.protocol.validated_source(failed, row["source_payload"])
    with pytest.raises(ValueError):
        refs.assess(failed, row)  # No migration of the invalid response into a new accepted result.
    bank = refs.source_payload(row)
    relay = next(e for e in bank["evidence_bank"] if e["source_span_id"].endswith(":0:8"))
    assert relay["end"] == 78
    assert not any(relay["id"] in d["evidence_ids"] for d in bank["original_speech_events"])
    synthetic = raw_for(row)
    synthetic["requirements"][0].update(requirement="REQUIRED", presentation_scope="DIALOGUE_REQUIRED",
                                       basis="NARRATIVE_INFORMATION", evidence_ids=[relay["id"]])
    result = refs.assess(synthetic, row)
    assert "DIALOGUE_REQUIREMENT_WITHOUT_BOUND_SPEECH_EVENT" in result["presentation_reviews"][0]["flags"]
    assert before == {p.name: old.sha(p) for p in old.OUTPUT.iterdir()}

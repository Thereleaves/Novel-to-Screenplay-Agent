import json
import os
from copy import deepcopy

import pytest

from scripts import presentation_scope_protocol as protocol
from scripts.prepare_presentation_scope import scene_inputs


def responses(row):
    """Synthetic UNCERTAIN receipts, not model observations or semantic evidence."""
    span = row["source_payload"]["source"]["source_spans"][0]
    quote = {"source_span_id": span["id"], "start": 0,
             "end": len(span["normalized_text"]), "quote": span["normalized_text"]}
    source = {"input_sha256": row["source_payload_sha256"], "requirements": [
        {"check": check, "requirement": "UNCERTAIN", "presentation_scope": "UNCERTAIN",
         "claim": "合成回执，不是模型判断", "reason": "仅用于验证结构和引文", "evidence": [quote]}
        for check in sorted(protocol.CHECKS)]}
    candidate = {"input_sha256": row["candidate_payload_sha256"], "coverage": [
        {"evidence": {"block_id": b["block_id"], "block_type": b["block_type"],
                      "start": 0, "end": len(b["text"]), "quote": b["text"]},
         "checked_for": sorted(protocol.CHECKS)} for b in row["candidate_payload"]["blocks"]],
        "observations": [{"check": check, "observation": "UNCERTAIN",
                          "claim": "合成回执，不是模型判断", "reason": "未进行语义判定", "evidence": []}
                         for check in sorted(protocol.CHECKS)]}
    return source, candidate


@pytest.fixture
def row():
    source = {"scene": {"id": "s", "source_span_ids": ["p1"]},
              "source_spans": [{"id": "p1", "normalized_text": "原文🔑私有信息。"}],
              "original_dialogues": []}
    blocks = [{"id": f"b{i}", "scene_id": "c", "source_span_ids": ["p1"],
               "block_type": kind, "speaker_id": speaker, "text": text}
              for i, (kind, speaker, text) in enumerate([
                  ("SCENE_HEADING", None, "内景"), ("ACTION", None, "甲转述安排。"),
                  ("DIALOGUE", "甲", "先别封。"), ("DIALOGUE", "甲", "先别封。")])]
    return scene_inputs(source, {"id": "c", "source_scene_id": "s", "blocks": blocks}, "保留事实")


def test_schemas_isolation_and_readonly_result(row):
    source, candidate = responses(row)
    before = deepcopy((row, source, candidate))
    report = protocol.build_report(row, source, candidate)
    assert report["mechanical_block_coverage_complete"]
    for key in ("semantic_coverage_certified", "actual_model_attention_certified",
                "source_obligations_exhaustive", "automatic_rewrite_allowed", "automatic_publication_allowed"):
        assert report[key] is False
    message = json.loads(protocol.messages(row, "candidate")[1]["content"])
    assert "原文🔑私有信息" not in json.dumps(message, ensure_ascii=False)
    assert "source_span_ids" not in json.dumps(message) and "local_binding" not in json.dumps(message)
    assert message["input"] == row["candidate_payload"]
    assert message["response_schema"]["additionalProperties"] is False
    assert "甲转述安排" not in protocol.messages(row, "source")[1]["content"]
    assert (row, source, candidate) == before


@pytest.mark.parametrize("mutate,code", [
    (lambda s: s.update(input_sha256="wrong"), "SOURCE_INPUT_BINDING_MISMATCH"),
    (lambda s: s["requirements"][0]["evidence"][0].update(source_span_id="other"), "SOURCE_REFERENCE_UNKNOWN"),
    (lambda s: s["requirements"][0]["evidence"][0].update(quote="原文被修改"), "SOURCE_QUOTE_TEXT_MISMATCH"),
    (lambda s: s["requirements"][0]["evidence"][0].update(end=100), "SOURCE_QUOTE_OFFSETS_INVALID"),
    (lambda s: s["requirements"][0].update(presentation_scope="ACTION_REQUIRED"), "NONREQUIRED_MODALITY"),
    (lambda s: s["requirements"][0]["evidence"].append(s["requirements"][0]["evidence"][0]), "DUPLICATE_QUOTE"),
    (lambda s: s["requirements"][1].update(check=s["requirements"][0]["check"]), "UNIQUE_CHECKS_REQUIRED"),
])
def test_invalid_source_rejected(row, mutate, code):
    source, candidate = responses(row)
    mutate(source)
    with pytest.raises(ValueError, match=code):
        protocol.build_report(row, source, candidate)


@pytest.mark.parametrize("mutate,code", [
    (lambda c: c.update(input_sha256="wrong"), "CANDIDATE_INPUT_BINDING_MISMATCH"),
    (lambda c: c["coverage"].pop(1), "FULL_ORDERED_BLOCK_RECEIPTS_REQUIRED"),
    (lambda c: c["coverage"].reverse(), "FULL_ORDERED_BLOCK_RECEIPTS_REQUIRED"),
    (lambda c: c["coverage"].append(c["coverage"][0]), "FULL_ORDERED_BLOCK_RECEIPTS_REQUIRED"),
    (lambda c: c["coverage"][1]["evidence"].update(block_type="DIALOGUE"), "QUOTE_CHANNEL_MISMATCH"),
    (lambda c: c["coverage"][1]["evidence"].update(end=1, quote="甲"), "WHOLE_BLOCK_RECEIPT_REQUIRED"),
    (lambda c: c["coverage"][0].update(checked_for=["delegated_message"] * 2), "BOTH_CHECKS_RECEIPT_REQUIRED"),
    (lambda c: c["observations"][0].update(observation="OBSERVED"), "OBSERVED_EVIDENCE_REQUIRED"),
    (lambda c: c["observations"][0].update(evidence=[c["coverage"][0]["evidence"]] * 2), "DUPLICATE_QUOTE"),
])
def test_invalid_candidate_rejected(row, mutate, code):
    source, candidate = responses(row)
    mutate(candidate)
    with pytest.raises(ValueError, match=code):
        protocol.build_report(row, source, candidate)


@pytest.mark.parametrize("field,value", [("start", True), ("start", -1), ("end", "3"),
                                         ("quote", ""), ("extra", "unexpected")])
def test_strict_source_quote_types(row, field, value):
    source, candidate = responses(row)
    source["requirements"][0]["evidence"][0][field] = value
    with pytest.raises(ValueError):
        protocol.build_report(row, source, candidate)


def test_same_text_cannot_substitute_other_repeated_event(row):
    source, candidate = responses(row)
    candidate["coverage"][3] = deepcopy(candidate["coverage"][2])
    with pytest.raises(ValueError, match="FULL_ORDERED_BLOCK_RECEIPTS_REQUIRED"):
        protocol.build_report(row, source, candidate)


def test_saved_manifest_rebuilt_not_just_rehashed(row, monkeypatch):
    manifest = {"scenes": [row | {"scene_id": "c"}], "binding": {"revision": 8}, "manifest_sha256": "fixed"}
    monkeypatch.setattr(protocol, "prepare", lambda session, revision: deepcopy(manifest))
    raw = responses(row)
    report = protocol.verify_saved_responses(None, 8, manifest, "c", *raw)
    assert report["binding"]["revision"] == 8
    changed = deepcopy(manifest)
    changed["binding"]["revision"] = 9
    changed["manifest_sha256"] = protocol.digest(changed)
    with pytest.raises(ValueError, match="SAVED_SCOPE_BINDING_MISMATCH"):
        protocol.verify_saved_responses(None, 8, changed, "c", *raw)
    with pytest.raises(ValueError, match="UNIQUE_SAVED_SCENE_REQUIRED"):
        protocol.verify_saved_responses(None, 8, manifest, "wrong", *raw)


def test_no_dialogue_and_payload_drift(row):
    row["candidate_payload"]["blocks"] = row["candidate_payload"]["blocks"][:2]
    source, candidate = responses(row)
    with pytest.raises(ValueError, match="PREPARED_PAYLOAD_HASH_MISMATCH"):
        protocol.build_report(row, source, candidate)
    row["candidate_payload_sha256"] = protocol.digest(row["candidate_payload"])
    source, candidate = responses(row)
    assert protocol.build_report(row, source, candidate)["mechanical_block_coverage_complete"]


def test_real_saved_candidate_with_explicitly_synthetic_responses():
    if os.environ.get("LIVE_BROWSER_EVIDENCE") != "1":
        pytest.skip("Requires private frozen candidate; no model calls")
    from scripts.export_fresh_diagnostic_scope import DIRECTORY, EVIDENCE, read, sha
    from scripts.prepare_presentation_scope import ChapterCheckpointStore

    paths = [DIRECTORY / "chapters.sqlite", *EVIDENCE.iterdir()]
    before = {str(p): sha(p) for p in paths}
    binding = read(EVIDENCE / "manifest.json")["inputs"]["binding"]
    session, revision = ChapterCheckpointStore(paths[0], read_only=True).load(
        project_id=binding["project_id"], run_id=binding["run_id"], expected_source_sha256=binding["source_sha256"])
    manifest = protocol.prepare(session, revision)
    for row in manifest["scenes"]:
        report = protocol.verify_saved_responses(session, revision, manifest, row["scene_id"], *responses(row))
        assert report["mechanical_block_coverage_complete"] and not report["semantic_coverage_certified"]
    assert len(manifest["scenes"]) == 4
    assert before == {str(p): sha(p) for p in paths}

import json
from copy import deepcopy

import pytest

from scripts import presentation_reference_protocol as protocol
from tests.test_presentation_source_references import raw_for

pytest_plugins = ["tests.test_chapter_obligation_binding"]


def responses(row):
    candidate = {"input_sha256": protocol.digest(row["candidate_payload"]), "coverage": [
        {"block_id": b["block_id"], "block_type": b["block_type"], "text": b["text"],
         "checked_for": ["delegated_message", "narrative_repetition"]}
        for b in row["candidate_payload"]["blocks"]],
        "observations": [{"check": check, "observation": "UNCERTAIN", "claim": "合成回执，不是模型意见",
                          "reason": "只验证结构，不判断内容", "evidence_block_ids": []}
                         for check in ("delegated_message", "narrative_repetition")]}
    return raw_for(row), candidate


@pytest.fixture
def row(saved):
    _, session, revision, _, _ = saved
    return protocol.prepare(session, revision)["scenes"][0]


def test_exact_receipts_and_isolation(row):
    before = deepcopy(row)
    source, candidate = responses(row)
    report = protocol.build_report(row, source, candidate)
    assert report["mechanical_block_coverage_complete"] and report["requires_review"]
    assert report["decision"] == "KEEP_ORIGINAL"
    assert not report["semantic_coverage_certified"] and not report["automatic_publication_allowed"]
    request = json.loads(protocol.messages(row, "candidate")[1]["content"])
    assert request["input"] == row["candidate_payload"]
    assert "source_payload" not in request and "evidence_bank" not in request["input"]
    assert "start" not in request["response_schema"]["$defs"]["Receipt"]["properties"]
    assert row == before


@pytest.mark.parametrize("mutate,error", [
    (lambda c: c.update(input_sha256="wrong"), "CANDIDATE_INPUT_BINDING_MISMATCH"),
    (lambda c: c["coverage"].pop(), "FULL_ORDERED_BLOCK_RECEIPTS_REQUIRED"),
    (lambda c: c["coverage"].reverse(), "FULL_ORDERED_BLOCK_RECEIPTS_REQUIRED"),
    (lambda c: c["coverage"][0].update(text="改写正文"), "RECEIPT_TEXT_MISMATCH"),
    (lambda c: c["coverage"][0].update(block_type="DIALOGUE"), "RECEIPT_TYPE_MISMATCH"),
    (lambda c: c["coverage"][0].update(checked_for=["delegated_message"] * 2), "BOTH_CHECKS_REQUIRED"),
    (lambda c: c["observations"][0].update(observation="OBSERVED"), "OBSERVED_EVIDENCE_REQUIRED"),
    (lambda c: c["observations"][0].update(evidence_block_ids=["unknown"]), "INVALID_CANDIDATE_REFERENCES"),
    (lambda c: c["observations"][0].update(evidence_block_ids=["B0001", "B0001"]), "INVALID_CANDIDATE_REFERENCES"),
])
def test_bad_receipts_fail_closed(row, mutate, error):
    source, candidate = responses(row)
    mutate(candidate)
    with pytest.raises(ValueError, match=error):
        protocol.build_report(row, source, candidate)


def test_no_model_offsets_and_no_legacy_schema_migration(row):
    source, candidate = responses(row)
    candidate["coverage"][0]["end"] = 79
    with pytest.raises(ValueError):
        protocol.build_report(row, source, candidate)


def test_source_presentation_flags_survive_report(row):
    source, candidate = responses(row)
    source["requirements"][0].update(requirement="REQUIRED", presentation_scope="DIALOGUE_REQUIRED",
                                     basis="NARRATIVE_INFORMATION")
    report = protocol.build_report(row, source, candidate)
    assert "DIALOGUE_REQUIREMENT_WITHOUT_BOUND_SPEECH_EVENT" in report["source"]["presentation_reviews"][0]["flags"]
    assert report["requires_review"] and not report["automatic_rewrite_allowed"]


def test_saved_replay_checks_revision_and_resolves_exact_block(saved):
    _, session, revision, _, _ = saved
    manifest = protocol.prepare(session, revision)
    row = manifest["scenes"][0]
    source, candidate = responses(row)
    candidate["observations"][0].update(observation="OBSERVED", evidence_block_ids=["B0001"])
    report = protocol.verify_saved_responses(session, revision, manifest, row["scene_id"], source, candidate)
    assert report["candidate_evidence"][0]["blocks"][0] == row["candidate_payload"]["blocks"][0]
    assert not report["semantic_coverage_certified"]  # A title reference is not semantic proof.
    with pytest.raises(ValueError, match="SAVED_SCOPE_BINDING_MISMATCH"):
        protocol.verify_saved_responses(session, revision + 1, manifest, row["scene_id"], source, candidate)

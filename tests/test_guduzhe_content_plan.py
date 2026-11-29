"""Review-plan provenance checks, not model-quality or semantic acceptance tests."""
import hashlib
import json
import os
from pathlib import Path

import pytest

PLAN = Path("notes/reviews/A_GUDUZHE_UNIT0_CONTENT_PLAN_2026-11-26.json")


def test_review_inventory_covers_unit_once_and_is_not_executable():
    plan = json.loads(PLAN.read_text())
    assert plan["status"] == "BLOCKED_CONTENT_PLAN_NOT_EXECUTABLE"
    assert plan["scope"] == "analysis_unit_0_only"
    assert plan["acceptance_allowed"] is False
    assert plan["groups_are_not_final_scenes"] is True
    assert plan["new_model_calls"] == 0
    assert [i for group in plan["groups"] for i in range(group["start"], group["end"] + 1)] == list(range(81))
    assert plan["paragraph_count"] == 81
    for group in plan["groups"]:
        assert group["remaining"] and group["finding"] and group["citations"]
        assert all(group["start"] <= c["paragraph"] <= group["end"] and c["quote"].strip()
                   for c in group["citations"])


@pytest.mark.skipif(os.environ.get("NATURAL_10K_EVIDENCE") != "1", reason="private evidence opt-in")
def test_review_citations_match_frozen_saved_response():
    plan = json.loads(PLAN.read_text())
    directory = Path("data/real_acceptance/natural-10k-guduzhe-live-20261126")
    content = (directory / "result-step-1-analyze.json").read_bytes()
    assert hashlib.sha256(content).hexdigest() == plan["result_sha256"]
    snapshot = json.loads(content)["snapshot"]
    assert snapshot["source_sha256"] == plan["runtime_source_sha256"]
    source_file = Path("data/real_acceptance/natural-10k-guduzhe-preflight-20261126/source.txt")
    assert hashlib.sha256(source_file.read_bytes()).hexdigest() == plan["source_file_sha256"]
    spans = snapshot["candidate"]["structure_review_snapshot"]["source_spans"]
    assert [s["id"] for s in spans] == [plan["span_prefix"] + str(i) for i in range(plan["paragraph_count"])]
    for group in plan["groups"]:
        for citation in group["citations"]:
            assert citation["quote"] in spans[citation["paragraph"]]["normalized_text"]
    assert (directory / "STOP.json").is_file()

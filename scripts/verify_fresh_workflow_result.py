"""Read-only verification of one frozen fresh-story trial, not semantic approval.

The one-off alias attribution decision is explicitly scoped to this source and
candidate. It does not change the automated content auditor or production rules.
--record creates the public evidence index once; it never rewrites private data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from copy import deepcopy

from packages.agent.chapter_obligation_binding import verify_obligation_inputs
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_fresh_workflow_content import check
from scripts.run_last_ferry import write
from scripts.serve_fresh_workflow import (
    OUTPUT,
    PROJECT,
    ROOT,
    RUN,
    relay_successor_manifest,
    validate_existing,
)

DIRECTORY = OUTPUT.with_name(OUTPUT.name + "-relay-fix")
REPORT = ROOT / "notes/reviews/A_FRESH_WORKFLOW_RESULT_2026-11-25.json"
INPUTS = ROOT / "data/real_acceptance/fresh-workflow-obligations-20261125/inputs.json"
CAPTURE = "browser-export-b1bfb05b-6522-4daf-8153-b2c9336cd637.json"
SPAN = "src:chapter_experiment_txt_5ee86f53:1:18"
IDENTITY_SPAN = "src:chapter_experiment_txt_5ee86f53:0:9"
SPEAKER = "char:fresh-archive:0003"
LINE = "line:scene:fresh-archive:0003:0001"
BLOCK = "block:screenplay-scene:fresh-archive:0003:0004"
GUARD = "packages/agent/indirect_relay.py"
RECORDED_GUARD = "edb4f5de4c56c18819a2ccac78f5a9318d7188ec732519e4aba91224a8762b09"
CURRENT_GUARD = "6670b6e28c197e5b394d06509d18f17567404689b49b1fc760b5525a5e214cdb"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text("utf-8"))


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def historical_plan(current, recorded):
    """Read-only replay permits exactly one explicitly recorded post-trial fix.

    The paid server still rejects *any* implementation drift on resume. This
    verifier neither edits the frozen plan nor unlocks that server for new calls.
    """
    expected = deepcopy(current)
    require(expected["implementation"].get(GUARD) == CURRENT_GUARD
            and recorded["implementation"].get(GUARD) == RECORDED_GUARD, "GUARD_PROVENANCE_CHANGED")
    expected["implementation"][GUARD] = RECORDED_GUARD
    require(expected == recorded, "OTHER_FROZEN_TRIAL_FIELDS_CHANGED")
    return recorded


def review_alias_attribution(state):
    """Check the evidence for A/Codex's one-off, non-human engineering decision."""
    spans = {s["id"]: s["normalized_text"] for s in state["source_spans"]}
    require(spans.get(SPAN) == "老梁说：“先别封。”", "PURE_ALIAS_CUE_CHANGED")
    require("江岚平时叫他老梁，沈禾也清楚老梁就是梁松。" in spans.get(IDENTITY_SPAN, ""),
            "EXPLICIT_IDENTITY_REQUIRED")
    story = state["snapshot"]["accepted_structure"]
    matches = [c for c in story["characters"]
               if "老梁" in [c["canonical_name"], *c["aliases"]]]
    require(len(matches) == 1 and matches[0]["id"] == SPEAKER
            and matches[0]["canonical_name"] == "梁松", "UNIQUE_REGISTERED_ALIAS_REQUIRED")
    lines = [d for d in story["dialogues"] if SPAN in d["source_span_ids"]]
    require(len(lines) == 1, "ONE_SOURCE_DIALOGUE_REQUIRED")
    line = lines[0]
    require(line["id"] == LINE and line["speaker_id"] == SPEAKER
            and line["speaker_type"] == "CHARACTER" and line["text"] == "先别封。"
            and line["source_span_ids"] == [SPAN], "SOURCE_DIALOGUE_CHANGED")
    blocks = [b for s in state["generation_result"]["candidate"]["screenplay"]["scenes"]
              for b in s["blocks"] if b["block_type"] != "SCENE_HEADING" and SPAN in b["source_span_ids"]]
    require(len(blocks) == 1, "ONE_BOUND_DIALOGUE_BLOCK_REQUIRED")
    block = blocks[0]
    require(block["id"] == BLOCK and block["line_id"] == LINE and block["speaker_id"] == SPEAKER
            and block["block_type"] == "DIALOGUE" and block["text"] == "先别封。"
            and block["source_span_ids"] == [SPAN] and block["transformation_type"] == "QUOTE",
            "CANDIDATE_DIALOGUE_CHANGED")
    return {"source_span_id": SPAN, "source_text": spans[SPAN], "identity_source_span_id": IDENTITY_SPAN,
            "identity_source_text": spans[IDENTITY_SPAN], "speaker_id": SPEAKER,
            "line_id": LINE, "block_id": BLOCK, "omitted": "老梁说：",
            "decision": "NONBLOCKING_PURE_REGISTERED_ALIAS_ATTRIBUTION",
            "basis": "The exact utterance, source event and registered speaker remain. Only a pure speaker cue is omitted; no recipient, action, condition or negation is removed.",
            "limits": "One-off A/Codex source-bound engineering review; not a general automatic exception, human signoff or full semantic certification."}


def verify():
    plan = historical_plan(relay_successor_manifest(), read(DIRECTORY / "plan.json"))
    budget = validate_existing(DIRECTORY, plan).status()
    require(budget["accounted_cny"] == 5.108636 and budget["new_attempts"] == budget["settled_attempts"] == 177,
            "FROZEN_BUDGET_CHANGED")
    require(not (DIRECTORY / "STOP.json").exists(), "STOPPED_TRIAL")
    store = ChapterCheckpointStore(DIRECTORY / "chapters.sqlite", read_only=True)
    session, revision = store.load(project_id=PROJECT, run_id=RUN,
        expected_source_sha256=plan["import_source_sha256"])
    captured = read(DIRECTORY / CAPTURE)
    state = captured["state"]
    require(revision == state["revision"] == 8 and state["snapshot"] == session.snapshot()
            and state["generation_result"] == session.generation_result()
            and state["source_spans"] == session.checkpoint()["payload"]["spans"], "SAVED_STATE_CHANGED")
    require(not captured["errors"] and captured["health"]["budget"] == budget, "BROWSER_OR_BUDGET_CHANGED")
    audit = read(DIRECTORY / "content-audit-revision-8.json")
    require(check(DIRECTORY) == audit and audit["status"] == "REVIEW_REQUIRED"
            and audit["unresolved_span_ids"] == [SPAN], "RAW_CONTENT_AUDIT_CHANGED")
    literal = audit["literal"]
    require(audit["literal_event_order_passed"] and literal["dialogue_events_exact"]
            and literal["source_order_nondecreasing"] and not literal["unresolved_body_blocks"]
            and not literal["stray_dialogues"] and literal["model_validation_passed"], "CONTENT_CHECK_FAILED")
    review = review_alias_attribution(state)
    restarts = [read(p) for p in sorted(DIRECTORY.glob("restart-*.json"))]
    require(sorted(r["revision"] for r in restarts) == [3, 8], "RESTART_EVIDENCE_REQUIRED")
    require(all(r["saved_state_identical"] and r["new_model_calls"] == 0
                and r["before_epoch"] != r["after_epoch"] for r in restarts), "RESTART_MISMATCH")
    receipt = read(DIRECTORY / "export-receipt.json")
    require(receipt["revision"] == 8 and receipt["published"] is False
            and receipt["scenes"] == 4 and receipt["rolebooks"] == 3, "EXPORT_SCOPE_CHANGED")
    expected_files = ["candidate.json", "screenplay.docx", *[f"rolebook-{i}.docx" for i in range(1, 4)]]
    require([r["file"] for r in receipt["files"]] == expected_files, "EXPORT_INVENTORY_CHANGED")
    for item in receipt["files"]:
        require(sha(DIRECTORY / "exports" / item["file"]) == item["sha256"], "EXPORT_BYTES_CHANGED")
    candidate = read(DIRECTORY / "exports/candidate.json")
    require(candidate["published"] is False and candidate["candidate"] == state["generation_result"]["candidate"],
            "EXPORTED_CANDIDATE_CHANGED")
    for filename in expected_files[1:]:
        with zipfile.ZipFile(DIRECTORY / "exports" / filename) as archive:
            require(archive.testzip() is None and "未正式发布" in archive.read("word/document.xml").decode(),
                    "INVALID_DOCX")
    inputs = verify_obligation_inputs(session, revision, read(INPUTS))
    evidence = [p for p in DIRECTORY.iterdir() if p.suffix == ".json"]
    evidence += [DIRECTORY / n for n in ("currency.sqlite", "chapters.sqlite")]
    evidence += [DIRECTORY / "exports" / n for n in expected_files]
    return {"date": "2026-11-25", "status": "PASS_FRESH_BROWSER_WORKFLOW_WITH_EXPLICIT_SOURCE_REVIEW",
        "base_commit": "2e662f66a8261c5cf4a0d711afb2a87fdf4ee46c", "merged_pr": 58,
        "branch": "codex/a-fresh-workflow-20261125", "evidence_directory": str(DIRECTORY.relative_to(ROOT)),
        "scope": "One authored 2129-character, three-chapter story, normal browser TXT import through fresh real analysis, explicit reviews, generation, process restarts and actual downloads. No previous analysis reused; no literary-quality generalization.",
        "failure_and_fix": {"predecessor": "notes/reviews/A_FRESH_WORKFLOW_RELAY_FAILURE_2026-11-25.json",
            "failure": "Narrated earlier instructions were incorrectly extracted as a new direct utterance by an absent character.",
            "fix": "dialogue_attribute@v0.1.3 distinguishes unquoted prior relay; a narrow source-based normalizer rejects captured misclassification regardless of confidence or relabelling. Quotes, thoughts and ambiguous forms abstain.",
            "old_failure_preserved": True, "production_autodrop_or_speaker_reassignment": False},
        "post_trial_change": {"file": GUARD, "recorded_sha256": RECORDED_GUARD,
            "current_sha256": CURRENT_GUARD,
            "reason": "Narrowed past-relay markers to an earlier arrangement/instruction; a bare time setting such as 上午甲转告丙 no longer incorrectly rejects unquoted speech.",
            "validation": "Offline counterexamples and captured real failure replay; saved successful candidate revalidated with current guard. No new live generation claimed for this subsequent change.",
            "paid_calls": 0, "frozen_plan_or_responses_edited": False,
            "paid_server_resume": "Still rejects changed implementation. Only this read-only verifier recognizes the exact recorded/current guard hashes; other plan or implementation changes fail closed."},
        "workflow": {"chapters": 3, "scenes": 4, "dialogues": 15, "rolebooks": 3,
            "restart_receipts": restarts, "browser_page_errors": [], "downloads": receipt,
            "actual_analysis_http_calls": 7, "actual_generation_http_calls": 4,
            "json_equals_saved_candidate": True, "docx_xml_all_corresponding_text_checked_by_browser_driver": True},
        "content": {"raw_automated_verdict": audit["status"], "paragraph_counts": literal["paragraph_counts"],
            "canonical_attribution_decisions": audit["attribution_decisions"], "explicit_alias_review": review,
            "dialogue_events_exact": True, "literal_event_anchors": 10, "literal_order_edges": 9,
            "source_order_nondecreasing": True, "raw_candidate_exports_and_audit_unchanged": True,
            "validation_warnings_preserved": ["SOURCE_ORDER_PARTIAL", "SOURCE_ORDER_SCOPE_LIMITED"]},
        "budget": {**budget, "active_ledger": str((DIRECTORY / "currency.sqlite").relative_to(ROOT)),
            "remaining_cny": 4.891364, "paid_calls_this_trial": 11, "paid_calls_including_failed_predecessor": 13,
            "new_accounted_cny_this_trial": 0.181204, "new_accounted_cny_including_failed_predecessor": 0.207328},
        "same_candidate_diagnostic_inputs": {**inputs, "path": str(INPUTS.relative_to(ROOT)), "sha256": sha(INPUTS)},
        "published": False, "human_signoff": False, "semantic_approval": False,
        "windows_word_layout_verified": False,
        "verification_implementation_sha256": {name: sha(ROOT / name) for name in (
            "scripts/check_fresh_workflow_content.py", "scripts/verify_fresh_workflow_result.py")},
        "frozen_sha256": {str(p.relative_to(DIRECTORY)): sha(p) for p in sorted(evidence)},
        "next": "Run a separately frozen currency-budgeted diagnostic on this exact saved candidate, then inspect whether any independent revision is justified. Input preparation is not a diagnostic or quality-improvement result."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    result = verify()
    if args.record:
        write(REPORT, result)
    elif REPORT.exists():
        require(read(REPORT) == result, "PUBLIC_INDEX_CHANGED")
    print(json.dumps({"status": result["status"], "model_calls": 0, "private_writes": False,
                      "public_index_written": args.record, "accounted_cny": result["budget"]["accounted_cny"]}))


if __name__ == "__main__":
    main()

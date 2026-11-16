"""Offline source-bound engineering review; separate generation input, no model calls.

The analyzed checkpoint is immutable. This is not a production review API or an
automatic semantic validator. A single erroneous beat is replaced by an exact
source paragraph and the change is bound to both structure and source hashes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from packages.agent.chapter_analysis import fingerprint
from packages.agent.multi_scene_plan import build_multi_scene_plan
from packages.agent.state import AgentState
from packages.domain import StoryStructure
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_borrowed_identity import PROJECT, ROOT, RUN, inputs
from scripts.run_last_ferry import write

PRIOR_REPORT = ROOT / "notes/reviews/A_BORROWED_REVIEWED_CONTINUATION_2026-11-16.json"
OUTPUT = ROOT / "data/real_acceptance/borrowed-generation-preflight-20261116"
FIXTURE = ROOT / "notes/fixtures/original/borrowed_generation_acceptance_20261116.json"
OLD_BEAT = "老陈倒掉接满的盆水，合上登记册装入纸套交还许宁"


def review_beat(story, spans, *, expected_fingerprint, scene_id, beat_index, before, span_id, quote, reason):
    """Narrow exact-source replacement; no editing cast, dialogue, scene bounds or metadata."""
    story = StoryStructure.model_validate(story.model_dump(mode="json"))
    binding = fingerprint({"structure": story.model_dump(mode="json"), "spans": spans})
    if binding != expected_fingerprint:
        raise ValueError("STALE_BEAT_REVIEW")
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("BEAT_REVIEW_REASON_REQUIRED")
    scene = next((s for s in story.scenes if s.id == scene_id), None)
    if (scene is None or type(beat_index) is not int or not 0 <= beat_index < len(scene.beats)
            or scene.beats[beat_index] != before):
        raise ValueError("BEAT_TARGET_MISMATCH")
    source = {s["id"]: s for s in spans}
    if (len(source) != len(spans) or span_id not in scene.source_span_ids or span_id not in source
            or not quote or quote != source[span_id]["normalized_text"]):
        raise ValueError("EXACT_SCENE_SOURCE_REQUIRED")
    scene.beats[beat_index] = quote
    receipt = {"kind": "EXPLICIT_ENGINEERING_BEAT_REVIEW", "before_fingerprint": binding,
               "scene_id": scene_id, "beat_index": beat_index, "before": before,
               "span_id": span_id, "replacement": quote, "reason": reason,
               "after_structure_sha256": fingerprint(story.model_dump(mode="json")),
               "human_signoff": False, "semantic_certification": False}
    return story, receipt


def validate_fixture(fixture, spans, story):
    """Validate that frozen review evidence exists; not automated semantic approval."""
    reviewed_ids = [row["scene_id"] for row in fixture["metadata_reviews"]]
    if len(set(reviewed_ids)) != len(reviewed_ids) or set(reviewed_ids) != {s.id for s in story.scenes}:
        raise ValueError("INCOMPLETE_METADATA_REVIEW")
    for row in fixture["metadata_reviews"]:
        scene = next((s for s in story.scenes if s.id == row["scene_id"]), None)
        if (scene is None or scene.location != row["location"] or scene.time_of_day.value != row["time"]
                or scene.source_span_ids != [s["id"] for s in spans[row["first"]:row["last"] + 1]]):
            raise ValueError("METADATA_REVIEW_TARGET_CHANGED")
        for citation in row["citations"]:
            if citation["quote"] not in spans[citation["paragraph"]]["normalized_text"]:
                raise ValueError("METADATA_QUOTE_CHANGED")
    if len(fixture["metadata_reviews"]) != len(story.scenes):
        raise ValueError("INCOMPLETE_METADATA_REVIEW")
    positions = {}
    for event in fixture["events"]:
        text = spans[event["paragraph"]]["normalized_text"]
        if event["id"] in positions or not event["literal"] or text.count(event["literal"]) != 1:
            raise ValueError("EVENT_SOURCE_MISMATCH")
        positions[event["id"]] = (event["paragraph"], text.index(event["literal"]))
    for left, right in fixture["event_order"]:
        if positions[left] >= positions[right]:
            raise ValueError("EVENT_ORDER_MISMATCH")
    if [sid for scene in story.scenes for sid in scene.source_span_ids] != [s["id"] for s in spans]:
        raise ValueError("SOURCE_COVERAGE_CHANGED")


def replay_beat(story, spans, receipt):
    reviewed, expected = review_beat(story, spans,
        expected_fingerprint=receipt["before_fingerprint"], scene_id=receipt["scene_id"],
        beat_index=receipt["beat_index"], before=receipt["before"], span_id=receipt["span_id"],
        quote=receipt["replacement"], reason=receipt["reason"])
    if receipt != expected:
        raise ValueError("BEAT_RECEIPT_MISMATCH")
    return reviewed


def prepare():
    previous = json.loads(PRIOR_REPORT.read_text("utf-8"))
    prior = ROOT / previous["evidence_directory"]
    for name, digest in previous["frozen_sha256"].items():
        if hashlib.sha256((prior / name).read_bytes()).hexdigest() != digest:
            raise ValueError("PREDECESSOR_CHANGED")
    fresh, _ = inputs()
    session, revision = ChapterCheckpointStore(prior / "chapters.sqlite", read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=fresh.snapshot()["source_sha256"])
    original = session.snapshot()
    if original["status"] != "COMPLETE_ANALYSIS" or revision != 6:
        raise ValueError("COMPLETE_ANALYSIS_REQUIRED")
    spans = fresh.checkpoint()["payload"]["spans"]
    story = StoryStructure.model_validate(original["accepted_structure"])
    fixture = json.loads(FIXTURE.read_text("utf-8"))
    validate_fixture(fixture, spans, story)
    args = {"expected_fingerprint": fingerprint({"structure": story.model_dump(mode="json"), "spans": spans}),
            "scene_id": f"scene:{PROJECT}:0004", "beat_index": 8, "before": OLD_BEAT,
            "span_id": spans[44]["id"], "quote": spans[44]["normalized_text"],
            "reason": "模型要点把倒水放在收册之前，与原文顺序相反；用该段原文完整替换，保留先收册交给许宁、后倒水的顺序。"}
    reviewed, receipt = review_beat(story, spans, **args)
    replayed, replay_receipt = review_beat(story, spans, **args)
    if replayed != reviewed or replay_receipt != receipt:
        raise ValueError("BEAT_RECEIPT_REPLAY_MISMATCH")
    artifact = f"experimental-structure:{PROJECT}:reviewed-{receipt['after_structure_sha256']}"
    state = AgentState.model_validate({**fresh.checkpoint()["payload"]["state"],
                                      "phase": "ADAPT", "structure_artifact_id": artifact})
    plan = build_multi_scene_plan(reviewed, fresh._spans, state=state, structure_artifact_id=artifact)
    if plan.status != "READY":
        raise ValueError("GENERATION_PLAN_NOT_READY")
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    write(OUTPUT / "original-structure.json", story.model_dump(mode="json"))
    write(OUTPUT / "review-receipt.json", receipt)
    write(OUTPUT / "inputs.json", {"spans": spans, "structure": reviewed.model_dump(mode="json"),
          "state": state.model_dump(mode="json"), "structure_artifact_id": artifact, "fixture": fixture})
    persisted = json.loads((OUTPUT / "inputs.json").read_text("utf-8"))
    restored = replay_beat(StoryStructure.model_validate_json((OUTPUT / "original-structure.json").read_text()),
                          persisted["spans"], json.loads((OUTPUT / "review-receipt.json").read_text("utf-8")))
    if restored.model_dump(mode="json") != persisted["structure"]:
        raise ValueError("PERSISTED_REVIEW_MISMATCH")
    if session.snapshot() != original or any(hashlib.sha256((prior / name).read_bytes()).hexdigest() != digest
                                            for name, digest in previous["frozen_sha256"].items()):
        raise ValueError("ORIGINAL_CHANGED")
    report = {"status": "READY_REVIEWED_GENERATION_INPUT_NOT_GENERATED", "model_calls": 0,
              "new_cost_cny": 0, "source_checkpoint_changed": False,
              "structure_review": "Separate explicit A engineering revision; not original end-to-end model output",
              "finding": "P1 scene 4 beat 8 reverses book handoff and water disposal",
              "modified_fields": ["scenes[3].beats[8]"], "metadata_reviews": len(fixture["metadata_reviews"]),
              "events": len(fixture["events"]), "order_edges": len(fixture["event_order"]),
              "generation_plan": "READY", "generation_artifact": artifact,
              "prior_report": str(PRIOR_REPORT.relative_to(ROOT)), "prior_hashes": previous["frozen_sha256"],
              "fixture_sha256": hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
              "implementation_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "human_signoff": False, "semantic_certification": False,
              "limits": "Metadata is explicit source/continuity engineering judgment. Literal anchors cannot exclude all contradictions or certify natural adaptation quality."}
    write(OUTPUT / "result.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    if parser.parse_args().execute:
        prepare()
    else:
        print("DRY_RUN_NO_WRITES_NO_CALLS")

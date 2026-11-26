"""Offline fixed-story checks; never send the review oracle to a provider."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.audit_narrative_coverage import audit
from scripts.check_fresh_workflow_fixture import ORACLE
from scripts.run_last_ferry import write
from scripts.serve_fresh_workflow import OUTPUT, PROJECT, RUN, import_source_sha256


def check(directory):
    session, revision = ChapterCheckpointStore(directory / "chapters.sqlite", read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=import_source_sha256())
    snapshot = session.snapshot()
    spans = session.checkpoint()["payload"]["spans"]
    oracle = json.loads(ORACLE.read_text("utf-8"))
    current = snapshot["candidate"]
    story = current["story_structure"] if current else snapshot["accepted_structure"]
    if story is None:
        raise ValueError("DIALOGUE_ANALYSIS_REQUIRED")
    by_span = {s["id"]: s for s in spans}
    chapters = {by_span[sid]["chapter_index"] for scene in story["scenes"] for sid in scene["source_span_ids"]}
    names = {c["id"]: c["canonical_name"] for c in story["characters"]}
    alias = {oracle["identity"]["alias"]: oracle["identity"]["canonical_name"]}
    expected = []
    for row in oracle["dialogues"]:
        if row["chapter"] not in chapters:
            continue
        match = [s["id"] for s in spans if s["chapter_index"] == row["chapter"]
                 and s["normalized_text"] == row["cue"] + "“" + row["text"] + "”"]
        expected.append((row["speaker"], "CHARACTER", row["text"], match))
    actual = [(alias.get(names.get(d["speaker_id"]), names.get(d["speaker_id"])),
               d["speaker_type"], d["text"], d["source_span_ids"]) for d in story["dialogues"]]
    if actual != expected or len({d["id"] for d in story["dialogues"]}) != len(expected):
        raise ValueError("DIALOGUE_SOURCE_ORACLE_MISMATCH")
    locations = {0: "接收室", 1: "整理室", 2: "车棚"}
    for scene in story["scenes"]:
        chapter = by_span[scene["source_span_ids"][0]]["chapter_index"]
        location_matches = locations[chapter] in (scene["location"] or "")
        # A separately split, dialogue-free corridor transition is explicitly
        # present in chapter 1's last paragraph; chapter != scene count.
        if (chapter == 0 and len(scene["source_span_ids"]) == 1
                and "沿室内走廊前往整理室" in by_span[scene["source_span_ids"][0]]["normalized_text"]
                and scene["location"] in {"室内走廊", "走廊"}):
            location_matches = True
        if (not location_matches
                or scene["time_of_day"] != oracle["settings"][chapter]["time"]):
            raise ValueError("SCENE_SETTING_MISMATCH")
    result = {"status": "PASS_ANALYSIS_ORACLE_ONLY", "revision": revision,
              "checked_chapters": sorted(chapters), "dialogues": len(actual),
              "published": False, "human_signoff": False, "semantic_approval": False,
              "scope": "Fixed literal dialogue events, source/speaker binding and setting tokens only; not a semantic score"}
    generated = session.generation_result()
    if not generated:
        return result
    headings = [next(s["id"] for s in spans if s["chapter_index"] == chapter)
                for chapter in range(oracle["chapters"])]
    literal = audit(spans, story, generated, excluded_span_ids=headings)
    candidate = generated.get("candidate")
    if not candidate:
        return {**result, "status": "NO_COMPLETE_CANDIDATE", "literal": literal}
    blocks = [b for s in candidate["screenplay"]["scenes"] for b in s["blocks"] if b["block_type"] != "SCENE_HEADING"]
    text = "\n".join(b["text"] for b in blocks)
    positions = {e["id"]: text.find(e["literal"]) for e in oracle["events"]}
    event_pass = all(text.count(e["literal"]) == 1 for e in oracle["events"]) and all(
        positions[a] < positions[b] for a, b in oracle["event_order"])
    decisions, unresolved = [], []
    for row in literal["paragraphs"]:
        if row["status"] == "EXACT":
            continue
        sid = row["source_span_id"]
        lines = [d for d in story["dialogues"] if d["source_span_ids"] == [sid]]
        body = [b for b in blocks if sid in b["source_span_ids"]]
        matched = False
        if len(lines) == len(body) == 1:
            line, block = lines[0], body[0]
            name = names.get(line["speaker_id"])
            for verb in ("说", "回答"):
                cue = (name or "") + verb + "："
                if (name and list(names.values()).count(name) == 1
                        and by_span[sid]["normalized_text"] == cue + "“" + line["text"] + "”"
                        and block["block_type"] == "DIALOGUE" and block.get("line_id") == line["id"]
                        and block.get("speaker_id") == line["speaker_id"] and block["text"] == line["text"]
                        and block["source_span_ids"] == [sid]):
                    decisions.append({"source_span_id": sid, "omitted": cue,
                                      "decision": "PURE_CANONICAL_SPEAKER_ATTRIBUTION_ONLY"})
                    matched = True
        if not matched:
            unresolved.append(sid)
    passed = (event_pass and literal["dialogue_events_exact"] and literal["source_order_nondecreasing"]
              and not literal["unresolved_body_blocks"] and not literal["stray_dialogues"]
              and literal["model_validation_passed"] is True and not unresolved)
    return {**result, "status": "PASS_WITH_EXPLICIT_ATTRIBUTION_REVIEW" if passed else "REVIEW_REQUIRED",
            "literal": literal, "literal_event_order_passed": event_pass,
            "attribution_decisions": decisions, "unresolved_span_ids": unresolved,
            "scenes": len(candidate["screenplay"]["scenes"]), "rolebooks": len(candidate["rolebooks"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=OUTPUT.with_name(OUTPUT.name + "-relay-fix"))
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    result = check(args.directory)
    if args.save:
        write(args.directory / f"content-audit-revision-{result['revision']}.json", result)
    print(json.dumps(result, ensure_ascii=False, indent=2))

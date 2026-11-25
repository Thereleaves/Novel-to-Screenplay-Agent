"""Offline literal/attribution audit of the paid browser run; no model client."""
import argparse
import json
import sqlite3

from packages.agent.chapter_analysis import fingerprint
from packages.domain import StoryStructure
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.audit_narrative_coverage import audit
from scripts.review_pure_attribution import review
from scripts.run_last_ferry import write
from scripts.serve_budgeted_browser import OUTPUT, PROJECT, ROOT, RUN, preflight


def check(output=OUTPUT):
    original, _, _, _, expected = preflight()
    path = output / "chapters.sqlite"
    session, revision = ChapterCheckpointStore(path, read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=original.snapshot()["source_sha256"])
    if session.snapshot()["accepted_structure"] != expected:
        raise ValueError("REVIEWED_STRUCTURE_CHANGED")
    result = session.generation_result()
    if not result or result["outcome"] != "READY_CANDIDATE" or not result["candidate"]:
        raise ValueError("COMPLETE_CANDIDATE_REQUIRED")
    prepared = json.loads((ROOT / "data/real_acceptance/borrowed-generation-preflight-20261116/inputs.json").read_text())
    if session.checkpoint()["payload"]["spans"] != prepared["spans"]:
        raise ValueError("SOURCE_CHANGED")
    story = StoryStructure.model_validate(expected)
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        rows = db.execute("SELECT scene,payload,digest FROM chapter_scene_checkpoints "
                          "WHERE project=? AND run=? ORDER BY position", (PROJECT, RUN)).fetchall()
    if len(rows) != len(story.scenes):
        raise ValueError("SCENE_COUNT_CHANGED")
    prefix, covered, reviews = [], set(), []
    for scene, (scene_id, raw, digest) in zip(story.scenes, rows, strict=True):
        candidate = json.loads(raw)
        if scene.id != scene_id or fingerprint(candidate) != digest:
            raise ValueError("SCENE_BINDING_CHANGED")
        prefix.extend(candidate["screenplay"]["scenes"])
        covered.update(scene.source_span_ids)
        reviews.append(review(prepared, scene, candidate, prefix, covered))
    if prefix != result["candidate"]["screenplay"]["scenes"]:
        raise ValueError("FINAL_SCENES_CHANGED")
    literal = audit(prepared["spans"], expected, result, excluded_span_ids=[
        prepared["spans"][i]["id"] for i in prepared["fixture"]["excluded_heading_indices"]])
    return {"status": "PASS_WITH_EXPLICIT_ATTRIBUTION_REVIEW" if all(
        r["status"] == "PASS_WITH_EXPLICIT_ATTRIBUTION_REVIEW" for r in reviews) else "REVIEW_REQUIRED",
        "revision": revision, "literal": literal, "scene_reviews": reviews,
        "scenes": len(story.scenes), "rolebooks": len(result["candidate"]["rolebooks"]),
        "published": False, "human_signoff": False, "semantic_approval": False,
        "scope": "Previously seen story; exact text, attribution and frozen literal event checks only"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true", help="Create a new audit receipt; never overwrite")
    versions = parser.add_mutually_exclusive_group()
    versions.add_argument("--v014", action="store_true", help="Inspect the separate v0.1.14 browser evidence")
    versions.add_argument("--v015", action="store_true", help="Inspect the separate v0.1.15 browser evidence")
    args = parser.parse_args()
    output = OUTPUT
    if args.v014:
        from scripts.serve_v014_browser import OUTPUT as output
        from scripts.serve_v014_browser import prepare
        prepare(check_runtime=False)
    elif args.v015:
        from scripts.serve_v015_browser import OUTPUT as output
        from scripts.serve_v015_browser import prepare
        prepare(check_runtime=False)
    result = check(output)
    if args.save:
        write(output / "content-audit.json", result)
    print(json.dumps({"status": result["status"], "scenes": result["scenes"],
        "rolebooks": result["rolebooks"], "dialogues_exact": result["literal"]["dialogue_events_exact"],
        "paragraph_counts": result["literal"]["paragraph_counts"],
        "reviewed_attribution_omissions": sum(len(r["decisions"]) for r in result["scene_reviews"]),
        "unresolved": [s for r in result["scene_reviews"] for s in r["unresolved_span_ids"]]}))

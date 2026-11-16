"""Read-only cross-stage provenance check; never invent a continuous runtime."""
import asyncio
import json

from packages.domain import StoryStructure
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_borrowed_identity import PROJECT, ROOT, RUN, inputs
from scripts.prepare_borrowed_generation import replay_beat
from scripts.serve_replay_readback import frozen_files
from scripts.serve_reviewed_candidate import load_view


def validate_bridge(snapshot, spans, original, receipt, prepared, generated):
    if snapshot["status"] != "COMPLETE_ANALYSIS" or snapshot["publication_allowed"] is not False:
        raise ValueError("UNPUBLISHED_COMPLETE_ANALYSIS_REQUIRED")
    if snapshot["accepted_structure"] != original:
        raise ValueError("ANALYSIS_STRUCTURE_CHANGED")
    if prepared["spans"] != spans:
        raise ValueError("PREPARED_SOURCE_CHANGED")
    reviewed = replay_beat(StoryStructure.model_validate(original), spans, receipt)
    if reviewed.model_dump(mode="json") != prepared["structure"]:
        raise ValueError("UNREVIEWED_STRUCTURE_CHANGE")
    if prepared != generated:
        raise ValueError("GENERATION_INPUT_CHANGED")
    expected = f"experimental-structure:{PROJECT}:reviewed-{receipt['after_structure_sha256']}"
    if (prepared["structure_artifact_id"] != expected
            or prepared["state"]["structure_artifact_id"] != expected):
        raise ValueError("REVIEWED_ARTIFACT_BINDING_CHANGED")


async def main():
    reports = {}
    for key, name in {
        "analysis": "A_BORROWED_REVIEWED_CONTINUATION_2026-11-16.json",
        "review": "A_BORROWED_GENERATION_PREFLIGHT_2026-11-16.json",
        "generation": "A_BORROWED_V013_GENERATION_RESULT_2026-11-16.json",
    }.items():
        path = ROOT / "notes/reviews" / name
        report = json.loads(path.read_text("utf-8"))
        directory, files = frozen_files(ROOT, report)
        reports[key] = (path, report, directory, files)
    fresh, _ = inputs()
    source = fresh.snapshot()["source_sha256"]
    session, revision = ChapterCheckpointStore(reports["analysis"][2] / "chapters.sqlite", read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=source)
    snapshot = session.snapshot()
    spans = session.checkpoint()["payload"]["spans"]
    if (snapshot != reports["analysis"][3]["final-snapshot.json"]
            or spans != fresh.checkpoint()["payload"]["spans"]):
        raise ValueError("ANALYSIS_READBACK_CHANGED")
    review = reports["review"][3]
    validate_bridge(snapshot, spans, review["original-structure.json"], review["review-receipt.json"],
                    review["inputs.json"], reports["generation"][3]["inputs.json"])
    view = await load_view(reports["generation"][0])
    if (view["source_spans"] != spans or view["snapshot"]["source_sha256"] != source
            or view["snapshot"]["accepted_structure"] != review["inputs.json"]["structure"]):
        raise ValueError("READBACK_BINDING_CHANGED")
    for _, report, _, _ in reports.values():
        frozen_files(ROOT, report)
    result = {"status": "PASS_SEGMENTED_REAL_EVIDENCE_CHAIN", "model_calls": 0,
        "continuous_browser_run": False, "published": False, "human_signoff": False,
        "checkpoint_revision": revision, "source_sha256": source,
        "source_spans": len(spans), "scenes": len(view["generation_result"]["candidate"]["screenplay"]["scenes"]),
        "rolebooks": len(view["generation_result"]["candidate"]["rolebooks"]),
        "identity_reviews": len(snapshot["entity_identity_reviews"]),
        "reviewed_field": "scenes[3].beats[8]", "generation_inputs_identical_to_reviewed_inputs": True,
        "scope": "Real analysis checkpoint -> explicit beat review -> saved real generation -> validated read-only view. Separate stages, not a single browser run."}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())

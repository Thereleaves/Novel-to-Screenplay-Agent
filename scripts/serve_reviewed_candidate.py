"""Read a frozen reviewed continuation without inventing a published run or parent ID.

This envelope uses explicit continuation provenance, not a fabricated parent run.
Run with --execute to expose an authenticated loopback-only read-only API.
"""
import argparse
import asyncio
import os
from pathlib import Path

from pydantic import TypeAdapter

from packages.agent.chapter_analysis import fingerprint
from packages.agent.multi_scene_execution import MultiSceneResult, execute_multi_scene
from packages.agent.single_scene_execution import SingleSceneCandidate
from packages.agent.state import AgentState
from packages.domain import SourceSpan, StoryStructure
from scripts.review_pure_attribution import review
from scripts.serve_replay_readback import ROOT, create_app, file_hash, frozen_files, read_json

STATUS = "PASS_AFTER_EXPLICIT_ATTRIBUTION_REVIEW"


class NoModel:
    async def generate_json(self, **kwargs):
        raise AssertionError("MODEL_CALL_FORBIDDEN_ON_READBACK")


async def load_view(report_path: Path, *, root: Path = ROOT) -> dict:
    report = read_json(report_path)
    if (report["status"] != STATUS or any(report[k] is not False for k in
            ("published", "human_signoff", "semantic_approval"))):
        raise ValueError("UNPUBLISHED_REVIEWED_CANDIDATE_REQUIRED")
    _, files = frozen_files(root, report)
    inputs, plan, receipt = (files[n] for n in ("inputs.json", "plan.json", "receipt.json"))
    result = TypeAdapter(MultiSceneResult).validate_python(files["result.json"])
    if (receipt["status"] != STATUS or receipt["published"] is not False
            or receipt["human_signoff"] is not False or receipt["zero_call_restore"] is not True
            or plan["published"] is not False or result.outcome != "READY_CANDIDATE"
            or result.candidate is None or result.error_code is not None):
        raise ValueError("COMPLETE_PRIVATE_CANDIDATE_REQUIRED")
    _, prior = frozen_files(root, {"evidence_directory": report["first_scene_trial"],
                                  "frozen_sha256": plan["prior_hashes"]})
    if prior["inputs.json"] != inputs or prior["scene-01.json"] != files["scene-01.json"]:
        raise ValueError("RESUMED_PREFIX_CHANGED")
    story = StoryStructure.model_validate(inputs["structure"])
    spans = [SourceSpan.model_validate(s) for s in inputs["spans"]]
    state = AgentState.model_validate(inputs["state"])
    count = len(result.plan.scenes)
    if count < 1 or receipt["saved_scenes"] != count or len(story.scenes) != count:
        raise ValueError("INCOMPLETE_SCENE_SET")
    saved = tuple(SingleSceneCandidate.model_validate(files[f"scene-{n:02d}.json"])
                  for n in range(1, count + 1))
    prefix, covered, reviews = [], set(), []
    for n, (scene, candidate) in enumerate(zip(story.scenes, saved, strict=True), 1):
        if candidate.scene_id != scene.id:
            raise ValueError("SCENE_ORDER_MISMATCH")
        raw = candidate.model_dump(mode="json")
        prefix.extend(raw["screenplay"]["scenes"])
        covered.update(scene.source_span_ids)
        checked = review(inputs, scene, raw, prefix, covered)
        if (checked != files[f"review-{n:02d}.json"]
                or checked["status"] != "PASS_WITH_EXPLICIT_ATTRIBUTION_REVIEW"):
            raise ValueError("SUPPLEMENTAL_REVIEW_CHANGED")
        reviews.append(checked)
    rebuilt = await execute_multi_scene(NoModel(), story, spans, state=state,
        structure_artifact_id=inputs["structure_artifact_id"], target_format="short_drama",
        resume_candidates=saved)
    if (rebuilt.logical_calls != 0 or rebuilt.outcome != "READY_CANDIDATE"
            or rebuilt.candidate != result.candidate or rebuilt.plan != result.plan
            or rebuilt.verified_scene_ids != result.verified_scene_ids):
        raise ValueError("CANDIDATE_REVALIDATION_FAILED")
    # Recheck frozen bytes after validation, including the original budget ledger.
    frozen_files(root, report)
    source = {"kind": "REVIEWED_CONTINUATION_FILE", "read_only": True, "model_calls": 0,
              "checkpoint_persisted": False, "human_signoff": False, "semantic_approval": False,
              "run_id": state.run_id, "response_count": count,
              "report_sha256": file_hash(report_path),
              "result_sha256": report["frozen_sha256"]["result.json"],
              "inputs_sha256": report["frozen_sha256"]["inputs.json"], "reviews": reviews}
    chapters = len({s.chapter_index for s in spans})
    return {"kind": "REVIEWED_CONTINUATION_FILE", "revision": 1,
            "continuation_source": source,
            "snapshot": {"project_id": state.project_id, "run_id": state.run_id,
                         "source_sha256": fingerprint({"spans": [s.model_dump() for s in spans]}),
                         "status": "SAVED_CONTINUATION", "chapter_count": chapters,
                         "accepted_chapters": chapters, "error": None, "candidate": None,
                         "publication_allowed": False, "generation_outcome": "READY_CANDIDATE",
                         "accepted_structure": story.model_dump(mode="json")},
            "run_id": state.run_id, "project_id": state.project_id,
            "read_only": True, "model_calls": 0, "published": False,
            "checkpoint_persisted": False, "human_signoff": False, "semantic_approval": False,
            "report_sha256": file_hash(report_path),
            "result_sha256": report["frozen_sha256"]["result.json"],
            "generation_result": files["result.json"], "reviews": reviews,
            "source_spans": inputs["spans"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    view = asyncio.run(load_view(args.report))
    if not args.execute:
        print("VALIDATED_NO_MODEL_NO_PUBLICATION", view["run_id"])
        return
    import uvicorn
    # Explicit continuation provenance preserves the original run identity.
    uvicorn.run(create_app(view, os.environ.get("CHAPTER_EXPERIMENT_TOKEN", ""),
                          endpoint="/experimental/chapters/generation-view"),
                host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()

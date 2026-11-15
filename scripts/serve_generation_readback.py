"""Read frozen online generation files; no model, database writes or publication.

This is not offline response replay and does not fabricate a chapter checkpoint.
The supported envelope has exactly one captured response per verified scene (no
QUOTE repair). Other run formats fail closed rather than guessing provenance.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import TypeAdapter

from packages.agent.chapter_analysis import fingerprint
from packages.agent.multi_scene_execution import MultiSceneResult, execute_multi_scene
from packages.agent.screenplay_normalization import (
    RawScreenplayScene,
    normalize_duplicate_evidence,
    normalize_screenplay_scene,
)
from packages.agent.single_scene_execution import SingleSceneCandidate
from packages.agent.state import AgentState
from packages.domain import SourceSpan, StoryStructure
from scripts.serve_replay_readback import (
    ROOT,
    create_app,
    digest,
    file_hash,
    frozen_files,
    read_json,
)

STATUS = "PASSED_FIXED_STORY_GENERATION_ENGINEERING_REVIEW_NOT_HUMAN_SIGNOFF"


def bound_report(root: Path, relative: str, expected: str) -> dict:
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()) or file_hash(path) != expected:
        raise ValueError("GENERATION_PARENT_REPORT_CHANGED")
    report = read_json(path)
    directory = (root / report["evidence_directory"]).resolve()
    if directory.parent != (root / "data/real_acceptance").resolve():
        raise ValueError("ISOLATED_PARENT_EVIDENCE_REQUIRED")
    # Parent reports can also freeze nested browser exports. Confine every path
    # to that one evidence directory; do not relax the flat candidate envelope.
    for name, expected_hash in report["frozen_sha256"].items():
        child = (directory / name).resolve()
        if Path(name).is_absolute() or not child.is_relative_to(directory):
            raise ValueError("INVALID_PARENT_FROZEN_PATH")
        if file_hash(child) != expected_hash:
            raise ValueError("GENERATION_PARENT_EVIDENCE_CHANGED")
    return report


async def load_view(report_path: Path, *, root: Path = ROOT) -> dict:
    report_bytes = report_path.read_bytes()
    report = json.loads(report_bytes)
    if (report["status"] != STATUS or report["published"] is not False
            or report["human_signoff"] is not False):
        raise ValueError("UNPUBLISHED_ONLINE_GENERATION_REQUIRED")
    directory, files = frozen_files(root, report)
    inputs, plan, receipt = (files[n] for n in ("inputs.json", "plan.json", "receipt.json"))
    result = TypeAdapter(MultiSceneResult).validate_python(files["result.json"])
    if (plan["version"] != "accepted-chapter-generation-v1" or "mode" in plan
            or plan["directory"] != str(directory.relative_to(root)) or plan["published"] is not False
            or digest(inputs) != plan["input_sha256"] or digest(plan) != receipt["plan_sha256"]
            or result.outcome != "READY_CANDIDATE" or result.candidate is None
            or receipt["status"] != "READY_CANDIDATE_NEEDS_CONTENT_REVIEW"
            or receipt["published"] is not False or receipt["complete_candidate_saved"] is not True
            or receipt["readback_verified"] is not True or result.error_code is not None
            or receipt["result_sha256"] != report["frozen_sha256"]["result.json"]):
        raise ValueError("GENERATION_BINDING_INVALID")
    parents = [r for r in report["prior_evidence_checked"] if r["sha256"] == plan["prior_result_sha256"]]
    if len(parents) != 1:
        raise ValueError("GENERATION_PARENT_REQUIRED")
    bound_report(root, parents[0]["report"], plan["prior_result_sha256"])
    gate = bound_report(root, report["gate_result"], plan["gate_report_sha256"])
    _, gate_files = frozen_files(root, gate)
    if (gate["status"] != "PASSED_FIXED_SCENE_ENGINEERING_REVIEW_NOT_HUMAN_SIGNOFF"
            or gate_files["plan.json"]["prompt_version"] != plan["prompt_version"]):
        raise ValueError("GENERATION_GATE_INVALID")
    count = len(result.plan.scenes)
    calls = receipt["provider_calls"]
    if (count < 1 or result.logical_calls != count or receipt["logical_calls"] != count
            or receipt["private_verified_prefix"] != count
            or len(result.verified_scene_ids) != count
            or json.loads(json.dumps(asdict(result.plan))) != plan["execution_plan"]
            or len(calls) < count or any(c["stage"] != "ADAPT_SCENE" for c in calls)
            or not any(c["ok"] is True for c in calls)
            or any(c["prompt_version"] != plan["prompt_version"] for c in calls)
            or receipt["budget"]["reserved_requests"] != len(calls)
            or not count <= len(calls) <= plan["limits"]["max_requests"]):
        raise ValueError("COMPLETE_ONLINE_GENERATION_REQUIRED")
    if {n for n in files if n.startswith("structured-generate-")} != {
            f"structured-generate-{n:03d}.json" for n in range(1, count + 1)}:
        raise ValueError("ONE_RESPONSE_PER_SCENE_REQUIRED")
    state = AgentState.model_validate(inputs["state"])
    if (state.run_id != f"run:{state.project_id}:{directory.name}"
            or state.run_id == inputs["old_run_id"]):
        raise ValueError("GENERATION_RUN_BINDING_INVALID")
    story = StoryStructure.model_validate(inputs["structure"])
    spans = [SourceSpan.model_validate(s) for s in inputs["spans"]]
    saved = tuple(SingleSceneCandidate.model_validate(files[f"verified-scene-{n:03d}.json"])
                  for n in range(1, count + 1))
    scenes = {s.id: s for s in story.scenes}
    # Bind each canonical saved scene to its actual captured model response too.
    for n, (item, candidate) in enumerate(zip(result.plan.scenes, saved, strict=True), 1):
        captured = files[f"structured-generate-{n:03d}.json"]
        if (captured["status"] != "UNNORMALIZED_MODEL_OUTPUT" or captured["published"] is not False
                or captured["stage"] != "ADAPT_SCENE" or captured["prompt_version"] != plan["prompt_version"]):
            raise ValueError("GENERATION_RESPONSE_BINDING_INVALID")
        raw, _ = normalize_duplicate_evidence(RawScreenplayScene.model_validate(captured["response"]))
        scoped = StoryStructure(characters=story.characters, scenes=[scenes[item.scene_id]],
            dialogues=[line for line in story.dialogues if line.scene_id == item.scene_id])
        normalized = normalize_screenplay_scene(raw, scene=scenes[item.scene_id], structure=scoped,
            source_spans=[s for s in spans if s.id in item.source_span_ids],
            project_id=state.project_id, target_format=inputs["target_format"])
        if normalized != candidate.screenplay.scenes[0]:
            raise ValueError("GENERATION_RESPONSE_CANONICAL_MISMATCH")

    class NoModel:
        async def generate_json(self, **kwargs):
            raise AssertionError("MODEL_CALL_FORBIDDEN_ON_READBACK")

    rebuilt = await execute_multi_scene(NoModel(), story, spans, state=state,
        structure_artifact_id=state.structure_artifact_id, target_format=inputs["target_format"],
        resume_candidates=saved)
    if (rebuilt.logical_calls != 0 or rebuilt.outcome != "READY_CANDIDATE"
            or rebuilt.candidate != result.candidate or rebuilt.plan != result.plan
            or rebuilt.verified_scene_ids != result.verified_scene_ids):
        raise ValueError("GENERATION_CANDIDATE_REVALIDATION_FAILED")
    chapters = len({s.chapter_index for s in spans})
    return {"revision": 1, "generation_source": {
        "kind": "ONLINE_GENERATION_FILE", "read_only": True, "model_calls": 0,
        "checkpoint_persisted": False, "human_signoff": False, "generation_outcome": "READY_CANDIDATE",
        "generation_run_id": state.run_id, "parent_run_id": inputs["old_run_id"],
        "original_http_requests": len(calls), "response_count": count,
        "report_sha256": hashlib.sha256(report_bytes).hexdigest(),
        "result_sha256": report["frozen_sha256"]["result.json"],
        "inputs_sha256": report["frozen_sha256"]["inputs.json"]},
        "snapshot": {"project_id": state.project_id, "run_id": state.run_id,
            "source_sha256": fingerprint({"spans": [s.model_dump() for s in spans]}),
            "status": "SAVED_GENERATION", "chapter_count": chapters, "accepted_chapters": chapters,
            "error": None, "candidate": None, "publication_allowed": False,
            "generation_outcome": "READY_CANDIDATE", "accepted_structure": story.model_dump(mode="json")},
        "generation_result": files["result.json"], "source_spans": inputs["spans"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    view = asyncio.run(load_view(args.report))
    if not args.execute:
        print(json.dumps({"status": "VALIDATED_NO_SERVER_NO_MODEL_NO_WRITES",
            "project_id": view["snapshot"]["project_id"], "run_id": view["snapshot"]["run_id"],
            "generation_source": view["generation_source"]}, ensure_ascii=False))
        return 0
    import uvicorn
    uvicorn.run(create_app(view, os.environ.get("CHAPTER_EXPERIMENT_TOKEN", ""),
                endpoint="/experimental/chapters/generation-view"),
                host="127.0.0.1", port=args.port, access_log=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

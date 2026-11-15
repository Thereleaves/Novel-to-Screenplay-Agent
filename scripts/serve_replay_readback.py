"""Read a frozen offline replay without a database, writes or model client.

This is a separate reading view, not a fabricated successful checkpoint. Startup
revalidates every frozen file and rebuilds the complete candidate from its saved
canonical scenes. No model key, online Provider, retry or publication route exists.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import secrets
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import TypeAdapter

from packages.agent.chapter_analysis import fingerprint
from packages.agent.multi_scene_execution import MultiSceneResult, execute_multi_scene
from packages.agent.single_scene_execution import SingleSceneCandidate
from packages.agent.state import AgentState
from packages.domain import SourceSpan, StoryStructure

ROOT = Path(__file__).resolve().parents[1]


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text("utf-8"))


def frozen_files(root: Path, report: dict) -> tuple[Path, dict]:
    directory = (root / report["evidence_directory"]).resolve()
    if directory.parent != (root / "data/real_acceptance").resolve():
        raise ValueError("ISOLATED_REPLAY_EVIDENCE_REQUIRED")
    values = {}
    for name, expected in report["frozen_sha256"].items():
        path = directory / name
        if path.resolve().parent != directory or Path(name).name != name:
            raise ValueError("INVALID_FROZEN_PATH")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("FROZEN_REPLAY_EVIDENCE_CHANGED")
        if path.suffix == ".json":
            values[name] = json.loads(raw)
    return directory, values


async def load_view(report_path: Path, *, root: Path = ROOT) -> dict:
    report_bytes = report_path.read_bytes()
    report = json.loads(report_bytes)
    if (report["status"] != "PASSED_FIXED_FIXTURE_OFFLINE_ENGINEERING_REVIEW_NOT_ONLINE_OR_HUMAN_SIGNOFF"
            or report["published"] is not False or report["human_signoff"] is not False):
        raise ValueError("UNPUBLISHED_OFFLINE_REPLAY_REQUIRED")
    directory, files = frozen_files(root, report)
    inputs, plan, receipt, summary = (files[n] for n in (
        "inputs.json", "plan.json", "receipt.json", "replay-summary.json"))
    result = TypeAdapter(MultiSceneResult).validate_python(files["result.json"])
    if (plan["mode"] != "OFFLINE_REPLAY_REAL_RESPONSES" or plan["max_http_requests"] != 0
            or plan["published"] is not False or digest(inputs) != plan["input_sha256"]
            or digest(plan) != receipt["plan_sha256"] or result.outcome != "READY_CANDIDATE"
            or result.candidate is None or receipt["published"] is not False
            or not receipt["complete_candidate_saved"] or not receipt["readback_verified"]
            or receipt["result_sha256"] != report["frozen_sha256"]["result.json"]
            or summary["mode"] != plan["mode"] or summary["model_calls"] != 0
            or summary["published"] is not False
            or summary["generation_receipt_sha256"] != report["frozen_sha256"]["receipt.json"]):
        raise ValueError("REPLAY_BINDING_INVALID")
    parent_refs = [r for r in report["prior_evidence_checked"]
                   if r["sha256"] == plan["source_report_sha256"]]
    if len(parent_refs) != 1:
        raise ValueError("REPLAY_PARENT_REQUIRED")
    parent_path = (root / parent_refs[0]["report"]).resolve()
    if not parent_path.is_relative_to(root.resolve()) or file_hash(parent_path) != plan["source_report_sha256"]:
        raise ValueError("REPLAY_PARENT_CHANGED")
    parent = read_json(parent_path)
    parent_dir, parent_files = frozen_files(root, parent)
    if (parent["status"] != "FAILED_ONLINE_GENERATION_NO_COMPLETE_CANDIDATE"
            or parent_dir != (root / plan["source_evidence_directory"]).resolve()
            or parent_files["result.json"]["candidate"] is not None
            or parent_files["result.json"]["outcome"] != "FAILED"):
        raise ValueError("ORIGINAL_ONLINE_FAILURE_REQUIRED")
    parent_inputs = parent_files["inputs.json"]
    expected_inputs = json.loads(json.dumps(parent_inputs))
    expected_inputs["state"]["run_id"] = inputs["state"]["run_id"]
    if (inputs != expected_inputs or inputs["state"]["run_id"] == parent_inputs["state"]["run_id"]
            or inputs["state"]["run_id"] != f"run:{inputs['state']['project_id']}:{directory.name}"):
        raise ValueError("REPLAY_CONTEXT_CHANGED")
    count = len(result.plan.scenes)
    if count == 0 or summary["replayed_responses"] != count or receipt["private_verified_prefix"] != count:
        raise ValueError("COMPLETE_REPLAY_REQUIRED")
    responses = [files[f"structured-generate-{n:03d}.json"] for n in range(1, count + 1)]
    if digest(responses) != plan["captured_responses_sha256"] or any(
            r != parent_files[f"structured-generate-{n:03d}.json"] for n, r in enumerate(responses, 1)):
        raise ValueError("REPLAY_RAW_RESPONSES_CHANGED")
    saved = tuple(SingleSceneCandidate.model_validate(files[f"verified-scene-{n:03d}.json"])
                  for n in range(1, count + 1))

    class NoModel:
        async def generate_json(self, **kwargs):
            raise AssertionError("MODEL_CALL_FORBIDDEN_ON_READBACK")

    state = AgentState.model_validate(inputs["state"])
    story = StoryStructure.model_validate(inputs["structure"])
    spans = [SourceSpan.model_validate(s) for s in inputs["spans"]]
    rebuilt = await execute_multi_scene(NoModel(), story, spans, state=state,
        structure_artifact_id=state.structure_artifact_id, target_format=inputs["target_format"],
        resume_candidates=saved)
    if (rebuilt.logical_calls != 0 or rebuilt.outcome != "READY_CANDIDATE"
            or rebuilt.candidate != result.candidate or rebuilt.plan != result.plan
            or rebuilt.verified_scene_ids != result.verified_scene_ids):
        raise ValueError("REPLAY_CANDIDATE_REVALIDATION_FAILED")
    chapters = len({s.chapter_index for s in spans})
    return {"revision": 1, "replay_source": {
        "kind": "OFFLINE_REAL_RESPONSE_REPLAY", "read_only": True, "model_calls": 0,
        "checkpoint_persisted": False, "human_signoff": False,
        "original_online_outcome": "FAILED", "original_run_id": parent_inputs["state"]["run_id"],
        "report_sha256": hashlib.sha256(report_bytes).hexdigest(),
        "result_sha256": report["frozen_sha256"]["result.json"],
        "inputs_sha256": report["frozen_sha256"]["inputs.json"], "response_count": count},
        "snapshot": {"project_id": state.project_id, "run_id": state.run_id,
            "source_sha256": fingerprint({"spans": [s.model_dump() for s in spans]}),
            "status": "OFFLINE_REPLAY", "chapter_count": chapters, "accepted_chapters": chapters,
            "error": None, "candidate": None, "publication_allowed": False,
            "generation_outcome": "READY_CANDIDATE", "accepted_structure": story.model_dump(mode="json")},
        "generation_result": files["result.json"], "source_spans": inputs["spans"]}


def create_app(view: dict, token: str, *, endpoint: str = "/experimental/chapters/replay-view") -> FastAPI:
    if endpoint not in {"/experimental/chapters/replay-view", "/experimental/chapters/generation-view"}:
        raise ValueError("UNKNOWN_READ_ONLY_ENDPOINT")
    if len(token) < 32 or not all(32 <= ord(c) <= 126 for c in token):
        raise ValueError("EXPLICIT_STRONG_TOKEN_REQUIRED")
    # Serialize once: requests cannot mutate the startup-validated in-memory view.
    frozen = json.dumps(view, ensure_ascii=False)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def readonly(request, call_next):
        if request.method not in {"GET", "HEAD"}:
            return JSONResponse({"detail": "REPLAY_READ_ONLY"}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    def authenticate(x_chapter_token: str | None = Header(default=None)):
        if not x_chapter_token or not secrets.compare_digest(x_chapter_token.encode(), token.encode()):
            raise HTTPException(401, detail="REPLAY_AUTH_REQUIRED")

    @app.get(endpoint, dependencies=[Depends(authenticate)])
    def read():
        return json.loads(frozen)

    return app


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
            "replay_source": view["replay_source"]}, ensure_ascii=False))
        return 0
    import uvicorn
    uvicorn.run(create_app(view, os.environ.get("CHAPTER_EXPERIMENT_TOKEN", "")),
                host="127.0.0.1", port=args.port, access_log=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

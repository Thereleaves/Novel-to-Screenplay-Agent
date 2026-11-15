"""Score exactly one saved scene with a fresh two-request allowance; never rewrite.

Default is offline inspection. Output directories cannot be reused, and execution
does not automatically retry failed experiments or score the remaining scenes.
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

from packages.agent.chapter_quality import candidate_quality_inputs, read_candidate_quality
from packages.agent.dialogue_quality import PROMPT_VERSION, assess_dialogue, serialized
from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
from packages.storage.chapter_checkpoints import ChapterCheckpointStore

ROOT = Path(__file__).resolve().parents[1]


def prepare(store, *, project_id, run_id, source_sha256, scene_id):
    session, revision = store.load(project_id=project_id, run_id=run_id,
                                  expected_source_sha256=source_sha256)
    candidate, requests = candidate_quality_inputs(session)
    selected = [request for request in requests if request.scene_id == scene_id]
    if len(selected) != 1:
        raise ValueError("ONE_SAVED_SCENE_REQUIRED")
    binding = {"project_id": project_id, "run_id": run_id, "source_sha256": source_sha256,
               "revision": revision, "candidate_sha256": hashlib.sha256(serialized(candidate).encode()).hexdigest()}
    return session, binding, selected[0]


async def score(provider, session, binding, request, rubric, record):
    class Recorder:
        async def generate_json(self, **kwargs):
            raw = await provider.generate_json(**kwargs)
            record["structured_responses"].append(raw.model_dump(mode="json"))
            return raw

    report = await assess_dialogue(Recorder(), request, rubric=rubric)
    bundle = {**binding, "reports": [report.model_dump()]}
    verified = await read_candidate_quality(session, binding["revision"], bundle, rubric=rubric)
    record["readback_status"] = verified["status"]
    record["unassessed_scene_ids"] = verified["unassessed_scene_ids"]
    return bundle


async def execute(args):
    store = ChapterCheckpointStore(args.database, read_only=True)
    kwargs = {key: getattr(args, key) for key in ("project_id", "run_id", "source_sha256", "scene_id")}
    session, binding, request = prepare(store, **kwargs)
    version = getattr(args, "rubric_version", "0.1")
    if version not in {"0.1", "0.2"}:
        raise ValueError("UNSUPPORTED_RUBRIC_VERSION")
    rubric = json.loads((ROOT / f"notes/fixtures/dialogue_quality_rubric_v{version}.json").read_text(encoding="utf-8"))
    if not args.execute:
        return {"status": "DRY_RUN", "binding": binding, "scene_id": request.scene_id,
                "lines": len(request.lines), "input_chars": len(serialized(request.model_dump())),
                "max_requests": 2, "max_output_tokens": 4096, "model_calls": 0}
    directory = args.workdir
    if directory is None or directory.resolve().parent != (ROOT / "data/real_acceptance").resolve():
        raise ValueError("FRESH_ISOLATED_OUTPUT_REQUIRED")
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("MODEL_KEY_REQUIRED")
    directory.mkdir(mode=0o700, exist_ok=False)
    manifest = {"binding": binding, "request": request.model_dump(), "rubric": rubric,
                "prompt_version": PROMPT_VERSION, "scope": "ONE_SCENE_READBACK_NOT_QUALITY_CERTIFICATION"}
    (directory / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    budget = RequestBudget(directory / "budget.sqlite", max_requests=2,
                           max_input_chars=40000, max_output_tokens=4096)
    record = {"status": "FAILED", "structured_responses": [], "published": False,
              "manifest_sha256": hashlib.sha256(serialized(manifest).encode()).hexdigest()}
    provider = BoundedDeepSeekProvider(budget=budget, api_key=key,
        base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        quality_model=os.environ.get("LLM_QUALITY_MODEL", "deepseek-chat"), timeout_seconds=90)
    try:
        bundle = await score(provider, session, binding, request, rubric, record)
        # Re-load after the request; a concurrent candidate change invalidates this run.
        _, current, _ = prepare(store, **kwargs)
        if current != binding:
            raise ValueError("SAVED_CANDIDATE_CHANGED")
        (directory / "quality-bundle.json").write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
        record["status"] = "REPORT_SAVED"
    except Exception as exc:  # noqa: BLE001 - retain safe failure evidence, no retries.
        record["error_type"] = type(exc).__name__
    finally:
        await provider.close()
        record["budget"] = budget.status()
        record["provider_calls"] = [{k: v for k, v in asdict(call).items() if k != "cost"}
                                    for call in provider.logger.records]
        (directory / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return {key: record[key] for key in ("status", "budget")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--rubric-version", choices=["0.1", "0.2"], default="0.1")
    parser.add_argument("--database", type=Path, required=True)
    for name in ("project-id", "run-id", "source-sha256", "scene-id"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--workdir", type=Path)
    args = parser.parse_args()
    result = asyncio.run(execute(args))
    print(json.dumps(result, ensure_ascii=False))
    return 1 if result["status"] == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())

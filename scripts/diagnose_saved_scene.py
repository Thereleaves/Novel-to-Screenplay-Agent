"""One fixed scene diagnostic, never a chapter retry or publication.

Default: print a plan without writes/network. Freeze that plan with --plan before
--execute. One logical structured call, at most two HTTP requests (JSON repair
included), no QUOTE repair, no restart. Old evidence is always opened read-only.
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

from packages.agent.screenplay_normalization import RawScreenplayScene, prepare_adapt_scene
from packages.agent.state import AgentState
from packages.domain import SourceSpan, StoryStructure
from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
from packages.infra.llm import scene_resume_profile
from packages.prompts import screenplay_generate_v0_1 as prompt
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_segmented_chapter import RecordedProvider

ROOT = Path(__file__).resolve().parents[1]
LIMITS = {"max_requests": 2, "max_input_chars": 40000, "max_output_tokens": 8192}


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_inputs(report: Path, *, scene_id: str | None = None):
    evidence = json.loads(report.read_text("utf-8"))
    directory = ROOT / evidence["evidence_directory"]
    if not {"manifest.json", "chapters.sqlite"}.issubset(evidence["frozen_sha256"]):
        raise ValueError("REQUIRED_INPUTS_NOT_FROZEN")
    for name, expected in evidence["frozen_sha256"].items():
        if file_hash(directory / name) != expected:
            raise ValueError("OLD_EVIDENCE_CHANGED")
    manifest = json.loads((directory / "manifest.json").read_text("utf-8"))
    session, revision = ChapterCheckpointStore(directory / "chapters.sqlite", read_only=True).load(
        project_id=manifest["project_id"], run_id=manifest["run_id"],
        expected_source_sha256=manifest["source_sha256"])
    result = session.generation_result()
    if scene_id is None:
        if not result or result["outcome"] != "FAILED" or result["candidate"] is not None:
            raise ValueError("FAILED_UNPUBLISHED_RUN_REQUIRED")
        scene_id = result["failed_scene_id"]
    elif (not result or result["outcome"] != "READY_CANDIDATE" or not result["candidate"]
          or evidence.get("execution", {}).get("published") is not False):
        raise ValueError("EXPLICIT_UNPUBLISHED_CANDIDATE_REQUIRED")
    payload = session.checkpoint()["payload"]
    story = StoryStructure.model_validate(payload["snapshot"]["accepted_structure"])
    scene = next((s for s in story.scenes if s.id == scene_id), None)
    if scene is None:
        raise ValueError("ACCEPTED_SCENE_NOT_FOUND")
    scoped = StoryStructure(characters=story.characters, scenes=[scene],
        dialogues=[d for d in story.dialogues if d.scene_id == scene_id])
    spans = [SourceSpan.model_validate(s) for s in payload["spans"] if s["id"] in scene.source_span_ids]
    binding = payload["generation"]["binding"]
    state = AgentState.model_validate({**payload["state"], "phase": "ADAPT", "task": None,
        "lifecycle_status": "RUNNING", "structure_artifact_id": binding["structure_artifact_id"]})
    invocation = prepare_adapt_scene(state, scene=scene, structure=scoped, source_spans=spans,
                                     target_format=binding["target_format"])
    if invocation.task_status != "READY":
        raise ValueError("UNRESOLVED_REVIEW")
    profile_path = directory / "provider-profile.json"
    if profile_path.exists():
        if "provider-profile.json" not in evidence["frozen_sha256"]:
            raise ValueError("PROVIDER_PROFILE_NOT_FROZEN")
        profile = json.loads(profile_path.read_text("utf-8"))
    else:
        # Newer narrative manifests already freeze the default provider settings.
        # The actual provider identity must match before any request is made.
        settings = manifest["model"]
        profile = {"provider": "packages.infra.bounded_llm.BoundedDeepSeekProvider",
            "endpoint_sha256": hashlib.sha256(settings["base_url"].encode()).hexdigest(),
            "fast_model": settings["fast_model"], "quality_model": settings["quality_model"],
            "max_output_tokens": manifest["limits"]["max_output_tokens"], "stream": False,
            "thinking": None, "reasoning": None, "json_response_format": {"type": "json_object"}}
    return {"revision": revision, "scene_id": scene_id, "state": state.model_dump(mode="json"),
        "structure": scoped.model_dump(mode="json"), "spans": [s.model_dump(mode="json") for s in spans],
        "target_format": binding["target_format"], "messages": invocation.messages,
        "provider_profile": profile}


def plan_for(report: Path, directory: Path, inputs: dict) -> dict:
    paths = sorted({*ROOT.glob("packages/**/*.py"), Path(__file__).resolve(),
                    ROOT / "scripts/check_segmented_chapter.py"})
    return {"version": "fixed-scene-diagnostic-v1", "evidence_report_sha256": file_hash(report),
        "directory": str(directory.relative_to(ROOT)), "old_revision": inputs["revision"],
        "scene_id": inputs["scene_id"], "input_sha256": digest(inputs),
        "messages_sha256": digest(inputs["messages"]), "provider_profile": inputs["provider_profile"],
        "prompt_version": f"{prompt.PROMPT_ID}@{prompt.PROMPT_VERSION}", "limits": LIMITS,
        "implementation_sha256": {str(p.relative_to(ROOT)): file_hash(p) for p in paths},
        "question": "Does one fresh structured response satisfy the frozen scene's title/content checks?",
        "unit": "One fixed accepted scene; not an independent sample of novels or model quality",
        "stopping": "One logical call then stop regardless of outcome; no QUOTE repair or chapter continuation",
        "limitations": "New output cannot prove the missing historical response's exact failure rule",
        "published": False}


def write_private(path: Path, data: dict) -> None:
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)


async def capture_once(provider, directory: Path, inputs: dict, plan: dict, budget) -> dict:
    receipt = {"status": "INCOMPLETE", "published": False, "plan_sha256": digest(plan)}
    recorder = RecordedProvider(provider, directory, "diagnose")
    try:
        await recorder.generate_json(stage="ADAPT_SCENE", messages=inputs["messages"],
            response_model=RawScreenplayScene, model_tier=prompt.MODEL_TIER,
            prompt_version=plan["prompt_version"], trace=[])
        receipt["status"] = "STRUCTURED_RESPONSE_CAPTURED_NOT_ACCEPTED"
    except Exception as exc:  # noqa: BLE001 -- Safe receipt; never persist the error payload.
        receipt.update(status="FAILED_NO_STRUCTURED_RESPONSE", error_type=type(exc).__name__)
    finally:
        receipt["provider_calls"] = []
        try:
            await provider.close()
        finally:
            for item in provider.logger.records:
                record = asdict(item)
                record.pop("cost", None)
                receipt["provider_calls"].append(record)
            receipt["budget"] = budget.status()
            write_private(directory / "capture.json", receipt)
    return receipt


async def execute(report: Path, directory: Path, plan_path: Path, *, scene_id: str | None = None) -> dict:
    inputs = read_inputs(report, scene_id=scene_id)
    plan = plan_for(report, directory, inputs)
    if json.loads(plan_path.read_text("utf-8")) != plan:
        raise ValueError("FROZEN_DIAGNOSTIC_PLAN_CHANGED")
    if directory.parent.resolve() != (ROOT / "data/real_acceptance").resolve():
        raise ValueError("ISOLATED_DIAGNOSTIC_DIRECTORY_REQUIRED")
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("REAL_MODEL_KEY_REQUIRED")
    # Exclusive directory is also a no-resume marker, including crashed runs.
    directory.mkdir(mode=0o700, parents=False, exist_ok=False)
    write_private(directory / "plan.json", plan)
    write_private(directory / "inputs.json", inputs)
    budget = RequestBudget(directory / "budget.sqlite", **LIMITS)
    os.chmod(directory / "budget.sqlite", 0o600)
    provider = BoundedDeepSeekProvider(budget=budget, api_key=key,
        base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        fast_model=os.environ.get("LLM_FAST_MODEL", "deepseek-chat"),
        quality_model=os.environ.get("LLM_QUALITY_MODEL", "deepseek-chat"), timeout_seconds=120)
    if scene_resume_profile(provider) != inputs["provider_profile"]:
        await provider.close()
        raise ValueError("FROZEN_PROVIDER_PROFILE_CHANGED")
    return await capture_once(provider, directory, inputs, plan, budget)


def replay(directory: Path) -> dict:
    """Pure local replay of the unmodified captured response; no repair or writes."""
    from packages.agent.screenplay_content import ScreenplayContentError
    from packages.agent.screenplay_normalization import (
        BlockEvidenceRequiredError,
        normalize_screenplay_scene,
    )
    from packages.agent.single_scene_execution import _validate
    from packages.agent.validation import derive_rolebook
    from packages.domain import CanonicalScreenplay

    inputs = json.loads((directory / "inputs.json").read_text("utf-8"))
    plan = json.loads((directory / "plan.json").read_text("utf-8"))
    receipt = json.loads((directory / "capture.json").read_text("utf-8"))
    if (digest(inputs) != plan["input_sha256"] or digest(plan) != receipt["plan_sha256"]
            or receipt["status"] != "STRUCTURED_RESPONSE_CAPTURED_NOT_ACCEPTED"):
        raise ValueError("CAPTURE_BINDING_INVALID")
    raw_path = directory / "structured-diagnose-001.json"
    captured = json.loads(raw_path.read_text("utf-8"))
    if (captured["status"] != "UNNORMALIZED_MODEL_OUTPUT" or captured["published"] is not False
            or captured["prompt_version"] != plan["prompt_version"] or captured["stage"] != "ADAPT_SCENE"):
        raise ValueError("RAW_CAPTURE_BINDING_INVALID")
    summary = {"scene_id": inputs["scene_id"], "raw_sha256": file_hash(raw_path),
        "normalizer_sha256": file_hash(ROOT / "packages/agent/screenplay_normalization.py"),
        "model_calls": 0, "published": False, "complete_chapter_candidate": None}
    story = StoryStructure.model_validate(inputs["structure"])
    spans = [SourceSpan.model_validate(s) for s in inputs["spans"]]
    # No str/repr(exc): raw model fields and source text must not leak to receipts.
    try:
        raw = RawScreenplayScene.model_validate(captured["response"])
        scene = normalize_screenplay_scene(raw, scene=story.scenes[0], structure=story, source_spans=spans,
            project_id=inputs["state"]["project_id"], target_format=inputs["target_format"])
    except (TypeError, ValueError) as exc:
        summary.update(status="NORMALIZATION_FAILED", error_type=type(exc).__name__,
            error_code=exc.code if isinstance(exc, (BlockEvidenceRequiredError, ScreenplayContentError))
            else "VS1B_NORMALIZATION_FAILED")
        if isinstance(exc, BlockEvidenceRequiredError):
            summary["block_ordinal"] = exc.block_ordinal
        return summary
    screenplay = CanonicalScreenplay(id="screenplay:diagnostic:local",
        project_id=inputs["state"]["project_id"], scenes=[scene])
    books = [derive_rolebook(screenplay, speaker) for speaker in dict.fromkeys(
        b.speaker_id for b in scene.blocks if b.block_type.value == "DIALOGUE")]
    validation = _validate(story, spans, screenplay, books)
    summary.update(status="LOCAL_VERIFY_PASSED" if validation.passed else "LOCAL_VERIFY_FAILED",
                   validation=validation.model_dump(mode="json"))
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--scene-id", help="Explicit accepted scene from an unpublished READY_CANDIDATE; never mutates that run")
    args = parser.parse_args()
    directory = args.directory.resolve()
    if args.replay:
        if args.execute:
            parser.error("--replay never permits --execute")
        result = replay(directory)
    elif args.report is None:
        parser.error("planning/execution requires --report")
    elif args.execute:
        if args.plan is None:
            parser.error("--execute requires a previously frozen --plan")
        result = asyncio.run(execute(args.report.resolve(), directory, args.plan, scene_id=args.scene_id))
    else:
        result = {"status": "DRY_RUN_NO_WRITES_NO_MODEL",
                  "plan": plan_for(args.report.resolve(), directory, read_inputs(args.report.resolve(), scene_id=args.scene_id))}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

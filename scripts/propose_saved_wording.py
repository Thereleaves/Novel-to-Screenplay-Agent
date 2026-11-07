"""One bounded wording0.2 proposal from an explicitly planned saved candidate.

Default: validate and inspect only. --execute requires a version-bound plan,
permits one logical proposal / two HTTP requests including JSON repair, and
never scores, applies, or publishes. Literal protection is not semantic proof.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Literal

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import Field

from packages.agent.chapter_proposal import read_candidate_proposal
from packages.agent.chapter_quality import SavedCandidateBinding, read_candidate_quality
from packages.agent.dialogue_proposal import digest
from packages.agent.dialogue_quality import StrictModel, Text
from packages.agent.dialogue_wording import PROMPT_VERSION, WordingPlan, check_plan, propose_wording
from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.score_saved_chapter import prepare

ROOT = Path(__file__).resolve().parents[1]


class SavedWordingPlan(StrictModel):
    binding: SavedCandidateBinding
    scene_id: Text
    prompt_version: Literal["dialogue-wording-proposal-0.2"]
    quality_bundle_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_before: Text
    plan: WordingPlan


async def inspect_saved(store, quality, scene_id, *, rubric):
    kwargs = {key: quality[key] for key in ("project_id", "run_id", "source_sha256")}
    session, binding, request = prepare(store, **kwargs, scene_id=scene_id)
    await read_candidate_quality(session, binding["revision"], quality, rubric=rubric)
    if scene_id not in {report["scene_id"] for report in quality["reports"]}:
        raise ValueError("SCORED_SCENE_REQUIRED")
    return session, binding, request


def validate_saved_plan(raw, binding, request, quality):
    saved = SavedWordingPlan.model_validate(raw)
    if (saved.binding.model_dump() != binding or saved.scene_id != request.scene_id
            or saved.quality_bundle_sha256 != digest(quality)):
        raise ValueError("SAVED_WORDING_PLAN_BINDING_MISMATCH")
    check_plan(request, saved.plan)
    target = next(line for line in request.lines if line.line_id == saved.plan.target_line_id)
    if saved.expected_before != target.text:
        raise ValueError("SAVED_WORDING_BEFORE_MISMATCH")
    return saved


async def execute(args):
    quality = json.loads(args.quality_bundle.read_text(encoding="utf-8"))
    rubric = json.loads((ROOT / "notes/fixtures/dialogue_quality_rubric_v0.1.json").read_text(encoding="utf-8"))
    store = ChapterCheckpointStore(args.database, read_only=True)
    _, binding, request = await inspect_saved(store, quality, args.scene_id, rubric=rubric)
    raw_plan = None if args.plan is None else json.loads(args.plan.read_text(encoding="utf-8"))
    saved_plan = None if raw_plan is None else validate_saved_plan(raw_plan, binding, request, quality)
    if not args.execute:
        return {"status": "DRY_RUN", "binding": binding, "scene_id": request.scene_id,
                "prompt_version": PROMPT_VERSION, "input_sha256": digest(request.model_dump()),
                "quality_bundle_sha256": digest(quality), "lines": [line.model_dump() for line in request.lines],
                "validated_plan": saved_plan.model_dump() if saved_plan else None,
                "max_requests": 2, "max_output_tokens": 4096, "model_calls": 0,
                "applied": False, "semantic_fidelity": "NOT_CERTIFIED"}
    if saved_plan is None:
        raise ValueError("EXPLICIT_SAVED_WORDING_PLAN_REQUIRED")
    directory = args.workdir
    if directory is None or directory.resolve().parent != (ROOT / "data/real_acceptance").resolve():
        raise ValueError("FRESH_ISOLATED_OUTPUT_REQUIRED")
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("MODEL_KEY_REQUIRED")
    manifest = {"saved_plan": saved_plan.model_dump(), "request": request.model_dump(),
                "quality_bundle": quality, "prompt_version": PROMPT_VERSION,
                "max_requests": 2, "max_output_tokens": 4096,
                "stop": "one proposal or failure; NO_CHANGE is valid; no judge or retry-until-better",
                "semantic_fidelity": "NOT_CERTIFIED"}
    directory.mkdir(mode=0o700, exist_ok=False)
    (directory / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    budget = RequestBudget(directory / "budget.sqlite", max_requests=2,
                           max_input_chars=40000, max_output_tokens=4096)
    record = {"status": "FAILED", "manifest_sha256": digest(manifest), "applied": False,
              "published": False, "automatic_assessment": False}
    provider = None
    try:
        provider = BoundedDeepSeekProvider(budget=budget, api_key=key,
            base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            quality_model=os.environ.get("LLM_QUALITY_MODEL", "deepseek-chat"), timeout_seconds=90)
        proposal = await propose_wording(provider, request, saved_plan.plan, record=record)
        # Re-read both files and the checkpoint after awaiting the provider.
        current_quality = json.loads(args.quality_bundle.read_text(encoding="utf-8"))
        current_plan = json.loads(args.plan.read_text(encoding="utf-8"))
        if current_quality != quality or current_plan != raw_plan:
            raise ValueError("SAVED_WORDING_INPUT_FILES_CHANGED")
        current_session, current_binding, current_request = await inspect_saved(
            store, current_quality, args.scene_id, rubric=rubric)
        validate_saved_plan(current_plan, current_binding, current_request, current_quality)
        output = {"binding": binding, "proposal": proposal}
        read_candidate_proposal(current_session, current_binding["revision"], output)
        (directory / "proposal.json").write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
        record["status"] = proposal["status"]
    except Exception as exc:  # noqa: BLE001 - safe failure evidence; no retries or scoring.
        record["error_type"] = type(exc).__name__
    finally:
        if provider is not None:
            try:
                await provider.close()
            except Exception as exc:  # noqa: BLE001 - retain proposal/failure evidence on cleanup failure.
                record["close_error_type"] = type(exc).__name__
        record["budget"] = budget.status()
        record["provider_calls"] = [] if provider is None else [
            {k: v for k, v in asdict(call).items() if k != "cost"} for call in provider.logger.records]
        (directory / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return {key: record[key] for key in ("status", "budget", "applied")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--quality-bundle", type=Path, required=True)
    parser.add_argument("--scene-id", required=True)
    parser.add_argument("--plan", type=Path, help="Explicit SavedWordingPlan JSON; required to execute")
    parser.add_argument("--workdir", type=Path)
    result = asyncio.run(execute(parser.parse_args()))
    print(json.dumps(result, ensure_ascii=False))
    return 1 if result["status"] == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())

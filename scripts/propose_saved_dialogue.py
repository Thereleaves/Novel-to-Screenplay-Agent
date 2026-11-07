"""Generate one isolated pause proposal from a verified saved assessment.

Default offline; explicit execution permits at most two HTTP requests including
JSON repair. No judge, repeated search, canonical write, or publication.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent.chapter_quality import read_candidate_quality
from packages.agent.dialogue_proposal import PROMPT_VERSION, PausePlan, digest, propose_pauses
from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.score_saved_chapter import ROOT, prepare


async def execute(args):
    bundle = json.loads((args.quality_directory / "quality-bundle.json").read_text(encoding="utf-8"))
    store = ChapterCheckpointStore(args.database, read_only=True)
    kwargs = {key: bundle[key] for key in ("project_id", "run_id", "source_sha256")}
    session, binding, request = prepare(store, **kwargs, scene_id=args.scene_id)
    rubric = json.loads((ROOT / "notes/fixtures/dialogue_quality_rubric_v0.1.json").read_text(encoding="utf-8"))
    await read_candidate_quality(session, binding["revision"], bundle, rubric=rubric)
    if args.scene_id not in {report["scene_id"] for report in bundle["reports"]}:
        raise ValueError("SCORED_SCENE_REQUIRED")
    plan = PausePlan(input_sha256=digest(request.model_dump()), target_line_id=args.target_line_id,
                     objective="仅尝试用停顿标点改善连读，不改变任何词语与含义；无需修改则保留原稿。")
    from packages.agent.dialogue_proposal import validate_plan
    validate_plan(request, plan)
    manifest = {"binding": binding, "plan": plan.model_dump(), "request": request.model_dump(),
        "quality_bundle_sha256": digest(bundle), "prompt_version": PROMPT_VERSION,
        "design": {"unit": "one fixed scene, one target line", "control": "unchanged original",
            "logical_proposals": 1, "selection": "prespecified pause suggestion, not score optimization",
            "scoring": "NOT_RUN", "randomization": "NOT_APPLICABLE_NO_COMPARATIVE_JUDGE",
            "stopping": "stop after one proposal or failure; no retry-until-better",
            "quality_gain_claim": False, "human_signoff": False}}
    if not args.execute:
        return {"status": "DRY_RUN", "binding": binding, "plan": plan.model_dump(), "model_calls": 0}
    directory = args.workdir
    if directory is None or directory.resolve().parent != (ROOT / "data/real_acceptance").resolve():
        raise ValueError("FRESH_ISOLATED_OUTPUT_REQUIRED")
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("MODEL_KEY_REQUIRED")
    directory.mkdir(mode=0o700, exist_ok=False)
    (directory / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    budget = RequestBudget(directory / "budget.sqlite", max_requests=2, max_input_chars=40000, max_output_tokens=4096)
    provider = BoundedDeepSeekProvider(budget=budget, api_key=key,
        base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        quality_model=os.environ.get("LLM_QUALITY_MODEL", "deepseek-chat"), timeout_seconds=90)
    record = {"status": "FAILED", "applied": False, "manifest_sha256": digest(manifest)}
    try:
        proposal = await propose_pauses(provider, request, plan, record=record)
        _, current, _ = prepare(store, **kwargs, scene_id=args.scene_id)
        if current != binding:
            raise ValueError("SAVED_CANDIDATE_CHANGED")
        output = {"binding": binding, "proposal": proposal}
        (directory / "proposal.json").write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
        record["status"] = proposal["status"]
    except Exception as exc:  # noqa: BLE001 - persist safe failure; never retry.
        record["error_type"] = type(exc).__name__
    finally:
        await provider.close()
        record["budget"] = budget.status()
        record["provider_calls"] = [{k: v for k, v in asdict(call).items() if k != "cost"}
                                    for call in provider.logger.records]
        (directory / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return {key: record[key] for key in ("status", "budget", "applied")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--quality-directory", type=Path, required=True)
    parser.add_argument("--scene-id", required=True)
    parser.add_argument("--target-line-id", required=True)
    parser.add_argument("--workdir", type=Path)
    result = asyncio.run(execute(parser.parse_args()))
    print(json.dumps(result, ensure_ascii=False))
    return 1 if result["status"] == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())

"""One explicit command on the registered synthetic two-chapter acceptance run.

Never bulk-approve reviews. Caller must inspect each candidate before supplying
identity decisions. Medium capacity has a 24-request allowance; other runs have eight.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from dataclasses import asdict
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


async def step(workdir: Path, *, revision: int, request_id: str, action: str, arguments: dict,
               capacity_tier: str | None = None, generation_8192: bool = False):
    from packages.agent.chapter_analysis import fingerprint
    from packages.agent.chapter_runtime import ChapterRuntime
    from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
    from packages.infra.parsing import parse_text
    from packages.storage.chapter_checkpoints import ChapterCheckpointStore
    from scripts.check_chapter_real_model import SOURCE

    validate_generation_profile(generation_8192, capacity_tier, action, arguments)

    database = "chapters.sqlite"
    filename = "chapter-experiment.txt"
    project = "real-smoke"
    prefix = ""
    if capacity_tier is not None:
        from scripts.check_capacity_ladder import TIERS, source_for
        if capacity_tier not in TIERS:
            raise ValueError("INVALID_CAPACITY_TIER")
        SOURCE = source_for(capacity_tier)
        database = f"{capacity_tier}.sqlite"
        filename = f"capacity-{capacity_tier}.txt"
        project = f"capacity-{capacity_tier}"
        prefix = f"{capacity_tier}-"

    root = Path(__file__).resolve().parents[1] / "data/real_acceptance"
    if workdir.resolve().parent != root.resolve() or not (workdir / database).is_file():
        raise ValueError("EXISTING_ISOLATED_ACCEPTANCE_REQUIRED")
    if not re.fullmatch(r"[a-z0-9-]{1,60}", request_id):
        raise ValueError("INVALID_REQUEST_ID")
    evidence = workdir / f"{prefix}continuation-{request_id}.json"
    if evidence.exists():
        raise ValueError("EVIDENCE_ALREADY_EXISTS")
    spans = parse_text(SOURCE, filename=filename).spans
    source = fingerprint({"spans": [span.model_dump() for span in spans]})
    store = ChapterCheckpointStore(workdir / database)
    common = {"project_id": project, "run_id": f"run:{project}", "source_sha256": source}
    store.load(project_id=common["project_id"], run_id=common["run_id"], expected_source_sha256=source)
    budget = RequestBudget(workdir / f"{prefix}continuation-budget.sqlite",
                           max_requests=24 if capacity_tier == "medium" else 8,
                           max_input_chars=40000, max_output_tokens=4096)
    generation_budget = None
    if generation_8192:
        generation_budget = RequestBudget(workdir / f"{prefix}generation-8192-budget.sqlite",
                                         max_requests=8, max_input_chars=40000, max_output_tokens=8192)
    provider = None
    if action in {"analyze", "continue", "generate"}:
        key = os.environ.get("DEEPSEEK_API_KEY")
        if not key:
            raise ValueError("REAL_MODEL_KEY_REQUIRED")
        provider = BoundedDeepSeekProvider(budget=generation_budget or budget,
            cumulative_budget=budget if generation_budget else None, api_key=key,
            base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            fast_model=os.environ.get("LLM_FAST_MODEL", "deepseek-chat"),
            quality_model=os.environ.get("LLM_QUALITY_MODEL", "deepseek-chat"), timeout_seconds=90)
    receipt = {"status": "INCOMPLETE", "action": action, "arguments": arguments,
               "request_id": request_id, "reviewer": "agent-engineering-acceptance-not-human-signoff"}
    try:
        receipt["result"] = await ChapterRuntime(store).execute(**common,
            expected_revision=revision, request_id=request_id, action=action, arguments=arguments, provider=provider)
        restored, current = ChapterCheckpointStore(store.path).load(project_id=common["project_id"],
            run_id=common["run_id"], expected_source_sha256=source)
        if restored.snapshot() != receipt["result"]["snapshot"] or current != receipt["result"]["revision"]:
            raise ValueError("READBACK_MISMATCH")
        receipt["generation_result"] = restored.generation_result()
        receipt["status"] = receipt["result"]["status"]
        receipt["readback_verified"] = True
    finally:
        receipt["budget"] = budget.status()
        if generation_budget:
            receipt["generation_budget"] = generation_budget.status()
        receipt["provider_calls"] = []
        if provider:
            await provider.close()
            for item in provider.logger.records:
                record = asdict(item)
                record.pop("cost", None)
                receipt["provider_calls"].append(record)
        evidence.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), "utf-8")
    return receipt


def validate_generation_profile(enabled, tier, action, arguments):
    if enabled and (tier != "medium" or action != "generate" or arguments.get("retry") is not True):
        raise ValueError("GENERATION_PROFILE_REQUIRES_EXPLICIT_MEDIUM_RETRY")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--revision", type=int)
    parser.add_argument("--request-id")
    parser.add_argument("--action", choices=["analyze", "continue", "review_structure", "review_dialogue", "accept", "generate"])
    parser.add_argument("--arguments", default="{}")
    parser.add_argument("--capacity-tier", choices=["small", "medium", "large"])
    parser.add_argument("--generation-8192", action="store_true",
                        help="Explicit medium generation retry: 8192 output tokens, eight requests within original cumulative cap")
    args = parser.parse_args()
    if not args.execute:
        print("DRY_RUN: no files or model calls; maximum 24 requests for medium, eight otherwise")
        return 0
    if args.workdir is None or args.revision is None or args.request_id is None or args.action is None:
        parser.error("Explicit workdir/revision/request-id/action required")
    try:
        receipt = asyncio.run(step(args.workdir, revision=args.revision, request_id=args.request_id,
                                  action=args.action, arguments=json.loads(args.arguments), capacity_tier=args.capacity_tier,
                                  generation_8192=args.generation_8192))
    except Exception as exc:  # noqa: BLE001 - redact source/provider exception details at CLI boundary.
        print("CONTINUATION_FAILED:", type(exc).__name__)
        return 1
    print(json.dumps({"status": receipt["status"], "revision": receipt["result"]["revision"],
                      "budget": receipt["budget"]}))
    return 0 if receipt["status"] == "SUCCEEDED" else 1


if __name__ == "__main__":
    raise SystemExit(main())

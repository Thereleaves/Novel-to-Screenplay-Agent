"""Bounded first-chapter model probe of a previously saved capacity fixture.

No approval, generation, retries, or automatic escalation to larger tiers.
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

from scripts.check_capacity_ladder import TIERS, inspect_tier, source_for


def check_first_chapter(snapshot: dict, source: str) -> dict:
    first = source.split("\n\n第2章", 1)[0]
    expected = [("林澈" if line.startswith("林澈") else "苏晚", re.search(r"“([^”]+)”", line).group(1))
                for line in first.splitlines() if "“" in line]
    candidate = snapshot.get("candidate")
    story = candidate.get("story_structure") if candidate else None
    if not story:
        return {"status": "NOT_READY", "expected_dialogues": len(expected)}
    names = {c["id"]: c["canonical_name"] for c in story["characters"]}
    actual = [(names.get(line["speaker_id"]), line["text"]) for line in story["dialogues"]]
    return {"status": "PASS_DIALOGUE_ORACLE" if actual == expected else "FAIL_DIALOGUE_ORACLE",
            "expected_dialogues": len(expected), "actual_dialogues": len(actual),
            "pending_review_ids": candidate["pending_review_ids"],
            "scope": "Exact four dialogue texts and speakers only; not narrative completeness or quality"}


async def probe(directory: Path, tier: str):
    from packages.agent.chapter_runtime import ChapterRuntime
    from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
    from packages.storage.chapter_checkpoints import ChapterCheckpointStore

    root = Path(__file__).resolve().parents[1] / "data/real_acceptance"
    if directory.resolve().parent != root.resolve() or not (directory / f"{tier}.sqlite").is_file():
        raise ValueError("ISOLATED_SAVED_FIXTURE_REQUIRED")
    if (directory / f"{tier}.txt").read_text("utf-8") != source_for(tier):
        raise ValueError("FIXTURE_CHANGED")
    output = directory / f"{tier}-model.json"
    if output.exists():
        raise ValueError("PROBE_ALREADY_RECORDED")
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("REAL_MODEL_KEY_REQUIRED")
    plan = inspect_tier(tier)
    store = ChapterCheckpointStore(directory / f"{tier}.sqlite")
    common = {"project_id": f"capacity-{tier}", "run_id": f"run:capacity-{tier}", "source_sha256": plan["source_sha256"]}
    _, revision = store.load(project_id=common["project_id"], run_id=common["run_id"],
                             expected_source_sha256=common["source_sha256"])
    if revision != 1:
        raise ValueError("FRESH_FIXTURE_REQUIRED")
    budget = RequestBudget(directory / f"{tier}-budget.sqlite", max_requests=4,
                           max_input_chars=40000, max_output_tokens=4096)
    provider = BoundedDeepSeekProvider(budget=budget, api_key=key,
        base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        fast_model=os.environ.get("LLM_FAST_MODEL", "deepseek-chat"),
        quality_model=os.environ.get("LLM_QUALITY_MODEL", "deepseek-chat"), timeout_seconds=90)
    evidence = {"status": "INCOMPLETE", "tier": tier, "plan": plan, "full_book_generation_verified": False}
    try:
        result = await ChapterRuntime(store).execute(**common, expected_revision=1,
            request_id="first-chapter-probe", action="analyze", provider=provider)
        restored, current = ChapterCheckpointStore(store.path).load(project_id=common["project_id"],
            run_id=common["run_id"], expected_source_sha256=common["source_sha256"])
        if restored.snapshot() != result["snapshot"] or current != result["revision"]:
            raise ValueError("READBACK_MISMATCH")
        evidence.update(status=result["status"], result=result, readback_verified=True,
                        oracle=check_first_chapter(result["snapshot"], source_for(tier)))
    finally:
        await provider.close()
        evidence["budget"] = budget.status()
        records = [asdict(item) for item in provider.logger.records]
        for record in records:
            record.pop("cost", None)
        evidence["provider_calls"] = records
        output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), "utf-8")
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--directory", type=Path)
    parser.add_argument("--tier", choices=list(TIERS), default="small")
    args = parser.parse_args()
    if not args.execute:
        print("DRY_RUN: no files or model calls; first chapter only, maximum four requests")
        return 0
    if args.directory is None:
        parser.error("--directory required")
    try:
        result = asyncio.run(probe(args.directory, args.tier))
    except Exception as exc:  # noqa: BLE001 - redact source-bearing provider diagnostics.
        print("CAPACITY_PROBE_FAILED:", type(exc).__name__)
        return 1
    print(json.dumps({k: result[k] for k in ("status", "tier", "budget", "oracle")}, ensure_ascii=False))
    return 0 if result["status"] == "SUCCEEDED" and result["oracle"]["status"] == "PASS_DIALOGUE_ORACLE" else 1


if __name__ == "__main__":
    raise SystemExit(main())

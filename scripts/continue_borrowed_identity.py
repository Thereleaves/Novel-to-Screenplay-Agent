"""Explicit supplemental cue review then bounded continuation, never paid replay.

The strict original run remains STOPPED. This exploratory successor freezes its
narrow punctuation rule before any further requests and carries the latest cost.
"""
import argparse
import asyncio
import hashlib
import json
import os
import shutil
import sys
from dataclasses import asdict
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent.chapter_runtime import ChapterRuntime
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_borrowed_identity import PROJECT, ROOT, RUN, inputs
from scripts.review_borrowed_cues import review_terminal_colon
from scripts.run_borrowed_identity import LimitedBudget
from scripts.run_capacity_200k import CapacityProvider, RecordedProvider
from scripts.run_last_ferry import write

PRIOR = ROOT / "data/real_acceptance/borrowed-identity-20261115"
OUTPUT = ROOT / "data/real_acceptance/borrowed-identity-20261115-reviewed"
FROZEN = {
    "plan.json": "d7063f88e5472e31231c8373ff42939e945f7dd9691168953a2aafb2166e8e93",
    "receipt.json": "2a890ed46a31ee1274c4c9837b239c6bac97c9032e45074f1e7bd8a0810af4b5",
    "chapters.sqlite": "d3305463098f5fa39ca5991012be8b32990747c558587b2607d12c94ef7e96c2",
    "currency.sqlite": "83ca809f3a50c0ff22f8bfb6a982aa143b805534e8beb2ba69b8eb066aa79c6e",
}


async def run():
    for name, digest in FROZEN.items():
        if hashlib.sha256((PRIOR / name).read_bytes()).hexdigest() != digest:
            raise ValueError("FROZEN_PREDECESSOR_CHANGED")
    plan = json.loads((PRIOR / "plan.json").read_text())
    for name, digest in plan["implementation"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError("IMPLEMENTATION_CHANGED")
    initial, expected = inputs()
    binding = {"project_id": PROJECT, "run_id": RUN, "source_sha256": initial.snapshot()["source_sha256"]}
    session, revision = ChapterCheckpointStore(PRIOR / "chapters.sqlite", read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=binding["source_sha256"])
    first_check = review_terminal_colon(session.snapshot(), expected)
    before = LimitedBudget(PRIOR / "currency.sqlite").status()
    if revision != 2 or before["new_attempts"] != 136 or before["accounted_cny"] != 4.054996:
        raise ValueError("LATEST_BALANCE_AND_STOPPED_CHECKPOINT_REQUIRED")
    if not os.environ.get("DEEPSEEK_API_KEY"):
        raise ValueError("MODEL_KEY_REQUIRED")
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    for name in ["chapters.sqlite", "currency.sqlite"]:
        shutil.copy2(PRIOR / name, OUTPUT / name)
    write(OUTPUT / "plan.json", {"original_plan": plan, "prior_hashes": FROZEN,
        "supplemental_implementation": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [Path(__file__), ROOT / "scripts/review_borrowed_cues.py"]},
        "starting_budget": before, "max_additional_requests": 8, "cumulative_limit_cny": 10,
        "protocol_change": "Explicit A-engineering source-bound review of only missing terminal Chinese colon in cues; original run remains STOPPED. No candidate text mutation.",
        "stop": "Any other source/identity/dialogue mismatch, unresolved review or runtime failure",
        "statistical_claim": "None. Post-hoc exploratory continuation, not retrospective automatic pass."})
    write(OUTPUT / "unit-0-cue-review.json", first_check)
    store = ChapterCheckpointStore(OUTPUT / "chapters.sqlite")
    runtime = ChapterRuntime(store)
    budget = LimitedBudget(OUTPUT / "currency.sqlite")
    provider = RecordedProvider(CapacityProvider(budget, os.environ["DEEPSEEK_API_KEY"]), OUTPUT, "continued")
    receipt = {"status": "INCOMPLETE", "published": False, "human_signoff": False, "steps": []}
    write(OUTPUT / "started.json", receipt)

    async def command(action, arguments=None):
        _, current = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=binding["source_sha256"])
        result = await runtime.execute(**binding, expected_revision=current,
            request_id=f"supplemental-{current}-{action}", action=action, arguments=arguments,
            provider=provider if action == "analyze" else None)
        write(OUTPUT / f"step-{current:02d}-{action}.json", result)
        receipt["steps"].append({"action": action, "status": result["status"]})
        if result["status"] != "SUCCEEDED":
            raise ValueError("RUNTIME_STOPPED")
        restored, _ = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=binding["source_sha256"])
        if restored.snapshot() != result["snapshot"]:
            raise ValueError("CHECKPOINT_READBACK_MISMATCH")
        return restored.snapshot()

    try:
        await command("accept", {"decisions": first_check["decisions"]})
        for index in [1, 2]:
            snapshot = await command("analyze")
            check = review_terminal_colon(snapshot, expected)
            write(OUTPUT / f"unit-{index}-oracle.json", check)
            snapshot = await command("accept", {"decisions": check["decisions"]})
            print(json.dumps({"accepted_units": index + 1, "budget": budget.status()}), flush=True)
        if (snapshot["status"] != "COMPLETE_ANALYSIS"
                or len(snapshot["accepted_structure"]["characters"]) != 3
                or len(snapshot["accepted_structure"]["dialogues"]) != 15):
            raise ValueError("FINAL_REGISTRY_MISMATCH")
        write(OUTPUT / "final-snapshot.json", snapshot)
        receipt.update(status="PASS_IDENTITY_ATTRIBUTION_SOURCE_AFTER_CUE_REVIEW", zero_call_checkpoint_readback=True)
    except Exception as exc:
        receipt.update(status="STOPPED", reason=str(exc) if isinstance(exc, ValueError) else type(exc).__name__)
        raise
    finally:
        await provider.close()
        receipt["provider_calls"] = [{k: v for k, v in asdict(r).items() if k != "cost"} for r in provider.logger.records]
        receipt["budget"] = budget.status()
        receipt["predecessor_unchanged"] = all(hashlib.sha256((PRIOR / name).read_bytes()).hexdigest() == digest for name, digest in FROZEN.items())
        write(OUTPUT / "receipt.json", receipt)
    print(json.dumps({k: v for k, v in receipt.items() if k != "provider_calls"}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    if parser.parse_args().execute:
        asyncio.run(run())
    else:
        print("DRY_RUN_NO_WRITES_NO_CALLS")

"""One bounded v0.1.5 successor; preserves stopped v0.1.4 evidence and budget."""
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
from packages.prompts import structure_extract_v0_1
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_borrowed_identity import ORACLE, PROJECT, ROOT, RUN, SOURCE, inputs
from scripts.review_borrowed_cues import review_terminal_colon
from scripts.run_capacity_200k import (
    CapacityProvider,
    RecordedProvider,
    SettledBudget,
    implementation,
)
from scripts.run_last_ferry import write

REPORT = ROOT / "notes/reviews/A_BORROWED_IDENTITY_RESULT_2026-11-15.json"
OUTPUT = ROOT / "data/real_acceptance/borrowed-identity-v015-20261115"


class LimitedBudget(SettledBudget):
    def reserve(self, **kwargs):
        if self.status()["new_attempts"] >= 145:
            raise ValueError("EIGHT_REQUEST_LIMIT")
        return super().reserve(**kwargs)


def validate_resume(snapshot):
    if (snapshot["error"] != "CHAPTER_ANALYSIS_FAILED" or snapshot["candidate"] is not None
            or snapshot["analysis_units"]["accepted_units"] != 1
            or snapshot["analysis_units"]["current_unit_index"] != 1
            or len(snapshot["accepted_structure"]["characters"]) != 3
            or len(snapshot["accepted_structure"]["dialogues"]) != 6):
        raise ValueError("EXPECTED_STOPPED_SECOND_CHAPTER_REQUIRED")


async def run():
    if structure_extract_v0_1.PROMPT_VERSION != "v0.1.5":
        raise ValueError("FIXED_PROMPT_REQUIRED")
    previous = json.loads(REPORT.read_text("utf-8"))
    prior = ROOT / previous["evidence_directory"]
    for name, digest in previous["frozen_sha256"].items():
        if hashlib.sha256((prior / name).read_bytes()).hexdigest() != digest:
            raise ValueError("PREDECESSOR_CHANGED")
    initial, expected = inputs()
    binding = {"project_id": PROJECT, "run_id": RUN, "source_sha256": initial.snapshot()["source_sha256"]}
    session, _ = ChapterCheckpointStore(prior / "chapters.sqlite", read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=binding["source_sha256"])
    validate_resume(session.snapshot())
    before = LimitedBudget(prior / "currency.sqlite").status()
    if before["accounted_cny"] != 4.08235 or before["new_attempts"] != 137:
        raise ValueError("LATEST_BALANCE_REQUIRED")
    if not os.environ.get("DEEPSEEK_API_KEY"):
        raise ValueError("MODEL_KEY_REQUIRED")
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    for name in ["chapters.sqlite", "currency.sqlite"]:
        shutil.copy2(prior / name, OUTPUT / name)
    hashes = implementation()
    for path in [SOURCE, ORACLE, REPORT, Path(__file__), ROOT / "scripts/check_borrowed_identity.py",
                 ROOT / "scripts/review_borrowed_cues.py", ROOT / "scripts/run_last_ferry.py"]:
        hashes[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    write(OUTPUT / "plan.json", {"implementation": hashes, "prior_hashes": previous["frozen_sha256"],
        "starting_budget": before, "max_new_requests": 8, "cumulative_limit_cny": 10,
        "resume": "One explicit retry of failed second chapter under v0.1.5; no repeated first chapter.",
        "scope": "Identity/attribution/source coverage only; no metadata, full semantic or generation approval.",
        "review_policy": "Existing explicit terminal-colon review allowed; any pending identity review stops.",
        "stop": "First provider/runtime failure, unresolved review or fixed oracle mismatch; no retry loop.",
        "method": "experimental-design; fixed sequential regression on one previously seen story, not a causal prompt comparison"})
    store = ChapterCheckpointStore(OUTPUT / "chapters.sqlite")
    runtime = ChapterRuntime(store)
    budget = LimitedBudget(OUTPUT / "currency.sqlite")
    provider = RecordedProvider(CapacityProvider(budget, os.environ["DEEPSEEK_API_KEY"]), OUTPUT, "v015")
    receipt = {"status": "INCOMPLETE", "published": False, "human_signoff": False, "steps": []}
    write(OUTPUT / "started.json", receipt)

    async def command(action, arguments=None):
        _, revision = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=binding["source_sha256"])
        result = await runtime.execute(**binding, expected_revision=revision,
            request_id=f"v015-{revision}-{action}", action=action, arguments=arguments,
            provider=provider if action == "analyze" else None)
        write(OUTPUT / f"step-{revision:02d}-{action}.json", result)
        receipt["steps"].append({"action": action, "status": result["status"]})
        if result["status"] != "SUCCEEDED":
            raise ValueError("RUNTIME_STOPPED")
        restored, _ = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=binding["source_sha256"])
        if restored.snapshot() != result["snapshot"]:
            raise ValueError("CHECKPOINT_READBACK_MISMATCH")
        return restored.snapshot()

    try:
        for index in [1, 2]:
            snapshot = await command("analyze", {"retry": index == 1})
            if snapshot["candidate"]["pending_review_ids"] or snapshot["candidate"]["structure_review_snapshot"]:
                receipt.update(status="WAITING_EXPLICIT_REVIEW", stopped_unit=index)
                break
            check = review_terminal_colon(snapshot, expected)
            write(OUTPUT / f"unit-{index}-oracle.json", check)
            snapshot = await command("accept", {"decisions": check["decisions"]})
            print(json.dumps({"accepted_units": index + 1, "budget": budget.status()}), flush=True)
        else:
            if (snapshot["status"] != "COMPLETE_ANALYSIS"
                    or len(snapshot["accepted_structure"]["characters"]) != 3
                    or len(snapshot["accepted_structure"]["dialogues"]) != 15):
                raise ValueError("FINAL_REGISTRY_MISMATCH")
            receipt.update(status="PASS_FIXED_IDENTITY_ATTRIBUTION_SOURCE_ONLY")
        write(OUTPUT / "final-snapshot.json", snapshot)
        receipt["zero_call_checkpoint_readback"] = True
    except Exception as exc:
        receipt.update(status="STOPPED", reason=str(exc) if isinstance(exc, ValueError) else type(exc).__name__)
        raise
    finally:
        await provider.close()
        receipt["provider_calls"] = [{k: v for k, v in asdict(r).items() if k != "cost"} for r in provider.logger.records]
        receipt["budget"] = budget.status()
        receipt["predecessor_unchanged"] = all(hashlib.sha256((prior / name).read_bytes()).hexdigest() == digest
            for name, digest in previous["frozen_sha256"].items())
        write(OUTPUT / "receipt.json", receipt)
    print(json.dumps({k: v for k, v in receipt.items() if k != "provider_calls"}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    if parser.parse_args().execute:
        asyncio.run(run())
    else:
        print("DRY_RUN_NO_WRITES_NO_CALLS")

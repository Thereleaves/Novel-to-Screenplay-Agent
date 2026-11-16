"""One-shot automatic analysis regression; default dry-run, no publication."""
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
from scripts.check_ferry_identity import PROJECT, RUN, fresh_session, review
from scripts.check_last_ferry import FIXTURE, ROOT
from scripts.run_capacity_200k import (
    CapacityProvider,
    RecordedProvider,
    SettledBudget,
    implementation,
)
from scripts.run_last_ferry import write

OUTPUT = ROOT / "data/real_acceptance/ferry-identity-20261115"
PREVIOUS = ROOT / "notes/reviews/A_LAST_FERRY_RESULT_2026-11-15.json"


class LimitedBudget(SettledBudget):
    def reserve(self, **kwargs):
        if self.status()["new_attempts"] >= 126 + 12:
            raise ValueError("TWELVE_REQUEST_LIMIT")
        return super().reserve(**kwargs)


async def run():
    session = fresh_session()
    spans = session.checkpoint()["payload"]["spans"]
    if len(session.snapshot()["analysis_units"]["units"]) != 3:
        raise ValueError("THREE_UNITS_REQUIRED")
    report = json.loads(PREVIOUS.read_text("utf-8"))
    prior = ROOT / report["evidence_directory"]
    for name, expected in report["frozen_sha256"].items():
        if hashlib.sha256((prior / name).read_bytes()).hexdigest() != expected:
            raise ValueError("PRIOR_EVIDENCE_CHANGED")
    before = SettledBudget(prior / "currency.sqlite").status()
    if before["new_attempts"] != 126 or before["accounted_cny"] != 3.925526:
        raise ValueError("LATEST_BALANCE_REQUIRED")
    if not os.environ.get("DEEPSEEK_API_KEY"):
        raise ValueError("MODEL_KEY_REQUIRED")
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    shutil.copy2(prior / "currency.sqlite", OUTPUT / "currency.sqlite")
    hashes = implementation()
    for path in [FIXTURE, Path(__file__), ROOT / "scripts/check_ferry_identity.py",
                 ROOT / "scripts/run_last_ferry.py", PREVIOUS]:
        hashes[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    write(OUTPUT / "plan.json", {"implementation": hashes, "starting_budget": before,
        "max_requests": 12, "cumulative_limit_cny": 10, "source": spans,
        "unit": "one authored story, three dependent chapters, adapted from prior seen fixture",
        "method": "Fixed identity, scene and attribution criteria before calls; no statistical efficacy claim",
        "stop": "First failure, pending review or fixed oracle mismatch; no paid retries",
        "identity_decisions": "Explicit A-engineering oracle, NOT automatic production identity merging",
        "scope": "Automatic analysis only; no generation, publishing, semantic quality or long-novel claim"})
    store = ChapterCheckpointStore(OUTPUT / "chapters.sqlite")
    store.save(session, expected_revision=0, request_id="import")
    (OUTPUT / "chapters.sqlite").chmod(0o600)
    binding = {"project_id": PROJECT, "run_id": RUN,
               "source_sha256": session.snapshot()["source_sha256"]}
    runtime = ChapterRuntime(store)
    budget = LimitedBudget(OUTPUT / "currency.sqlite")
    provider = RecordedProvider(CapacityProvider(budget, os.environ["DEEPSEEK_API_KEY"]), OUTPUT, "identity")
    receipt = {"status": "INCOMPLETE", "published": False, "human_signoff": False, "steps": []}
    write(OUTPUT / "started.json", receipt)

    async def command(action, arguments=None):
        _, revision = store.load(project_id=PROJECT, run_id=RUN,
                                expected_source_sha256=binding["source_sha256"])
        result = await runtime.execute(**binding, expected_revision=revision,
            request_id=f"identity-{revision}-{action}", action=action,
            arguments=arguments, provider=provider if action in {"analyze", "continue"} else None)
        write(OUTPUT / f"step-{revision:02d}-{action}.json", result)
        receipt["steps"].append({"action": action, "status": result["status"]})
        if result["status"] != "SUCCEEDED":
            raise ValueError("RUNTIME_STOPPED")
        restored, _ = store.load(project_id=PROJECT, run_id=RUN,
                                 expected_source_sha256=binding["source_sha256"])
        return restored.snapshot()

    try:
        for index in range(3):
            snapshot = await command("analyze")
            check = review(snapshot, spans, with_dialogue=False)
            write(OUTPUT / f"unit-{index}-structure-oracle.json", check)
            if snapshot["candidate"]["structure_review_snapshot"]:
                snapshot = await command("continue")
            check = review(snapshot, spans, with_dialogue=True)
            write(OUTPUT / f"unit-{index}-attribution-oracle.json", check)
            snapshot = await command("accept", {"decisions": check["decisions"]})
            print(json.dumps({"accepted_units": index + 1, "budget": budget.status()}), flush=True)
        if (snapshot["status"] != "COMPLETE_ANALYSIS"
                or len(snapshot["accepted_structure"]["characters"]) != 4
                or len(snapshot["accepted_structure"]["dialogues"]) != 12):
            raise ValueError("FINAL_REGISTRY_MISMATCH")
        write(OUTPUT / "final-snapshot.json", snapshot)
        receipt.update(status="PASS_FIXED_IDENTITY_AND_ATTRIBUTION_ONLY", zero_call_checkpoint_readback=True)
    except Exception as exc:
        receipt.update(status="STOPPED", reason=str(exc) if isinstance(exc, ValueError) else type(exc).__name__)
        raise
    finally:
        await provider.close()
        receipt["provider_calls"] = [{k: v for k, v in asdict(r).items() if k != "cost"} for r in provider.logger.records]
        receipt["budget"] = budget.status()
        receipt["prior_ledger_unchanged"] = hashlib.sha256((prior / "currency.sqlite").read_bytes()).hexdigest() == report["frozen_sha256"]["currency.sqlite"]
        write(OUTPUT / "receipt.json", receipt)
    print(json.dumps({k: v for k, v in receipt.items() if k != "provider_calls"}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    if parser.parse_args().execute:
        asyncio.run(run())
    else:
        print("DRY_RUN_NO_WRITES_NO_CALLS")

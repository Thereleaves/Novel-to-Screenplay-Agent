"""Frozen continuation: chapter 2 attribution then chapter 3; eight requests maximum.

One previously seen story, engineering regression only. No retries, generation,
semantic-quality certification, renewed allowance or changes to frozen originals.
"""
import argparse
import asyncio
import hashlib
import json
import os
import shutil
from dataclasses import asdict
from pathlib import Path

from packages.agent.chapter_runtime import ChapterRuntime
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

PRIOR = ROOT / "data/real_acceptance/borrowed-entity-review-20261116"
LEDGER = ROOT / "data/real_acceptance/borrowed-identity-v015-20261115/currency.sqlite"
OUTPUT = ROOT / "data/real_acceptance/borrowed-reviewed-continuation-20261116"
QUOTE = "周岑一直把陈岳称作老陈，许宁也知道老陈和陈岳是同一个人。"


class LimitedBudget(SettledBudget):
    def reserve(self, **kwargs):
        if self.status()["new_attempts"] >= 146:
            raise ValueError("EIGHT_REQUEST_LIMIT")
        return super().reserve(**kwargs)


def validate_resume(snapshot):
    candidate = snapshot.get("candidate")
    if (snapshot["error"] is not None or not candidate
            or snapshot["analysis_units"]["accepted_units"] != 1
            or snapshot["analysis_units"]["current_unit_index"] != 1
            or len(snapshot["accepted_structure"]["characters"]) != 3
            or len(snapshot["accepted_structure"]["dialogues"]) != 6
            or candidate["pending_review_ids"] or not candidate["structure_review_snapshot"]
            or len(snapshot.get("entity_identity_reviews", [])) != 1):
        raise ValueError("REVIEWED_SECOND_CHAPTER_REQUIRED")


def third_identity_decision(snapshot, spans):
    """Only the already frozen explicit old-Chen identity statement is reviewable."""
    candidate = snapshot["candidate"]
    core = candidate["structure_core"]
    issues = core["unresolved"]
    if (len(issues) != 1 or issues[0]["kind"] != "ENTITY_UNSURE" or issues[0]["mention"] != "老陈"
            or candidate["pending_review_ids"] != [f"structure-issue:{PROJECT}:0"]):
        raise ValueError("UNPLANNED_STRUCTURE_REVIEW")
    local = [c for c in core["structure"]["characters"] if c["canonical_name"] == "老陈"]
    target = [c for c in snapshot["accepted_structure"]["characters"] if c["canonical_name"] == "陈岳"]
    if len(local) != 1 or len(target) != 1:
        raise ValueError("AMBIGUOUS_IDENTITY_REVIEW")
    source = next(s for s in spans if QUOTE in s["normalized_text"])
    return {"review_id": f"structure-issue:{PROJECT}:0", "local_character_id": local[0]["id"],
            "target_character_id": target[0]["id"], "citations": [{"span_id": source["id"], "quote": QUOTE}],
            "reason": "A 工程复核：沿用冻结原文明示的老陈与陈岳身份等同，仅此身份问题允许复核。"}


async def run():
    initial, expected = inputs()
    spans = initial.checkpoint()["payload"]["spans"]
    binding = {"project_id": PROJECT, "run_id": RUN, "source_sha256": initial.snapshot()["source_sha256"]}
    session, revision = ChapterCheckpointStore(PRIOR / "chapters.sqlite", read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=binding["source_sha256"])
    validate_resume(session.snapshot())
    if revision != 2:
        raise ValueError("FROZEN_REVIEW_REVISION_REQUIRED")
    predecessor = json.loads((PRIOR / "result.json").read_text("utf-8"))
    if hashlib.sha256(LEDGER.read_bytes()).hexdigest() != predecessor["original_hashes_unchanged"]["currency.sqlite"]:
        raise ValueError("PREDECESSOR_LEDGER_CHANGED")
    before = LimitedBudget(LEDGER).status()
    if before["accounted_cny"] != 4.104718 or before["new_attempts"] != 138 or before["settled_attempts"] != 138:
        raise ValueError("LATEST_BALANCE_REQUIRED")
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("MODEL_KEY_REQUIRED")
    frozen = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in [PRIOR / "chapters.sqlite", PRIOR / "result.json", LEDGER, SOURCE, ORACLE]}
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    shutil.copy2(PRIOR / "chapters.sqlite", OUTPUT / "chapters.sqlite")
    shutil.copy2(LEDGER, OUTPUT / "currency.sqlite")
    hashes = implementation()
    for name in [__file__, ROOT / "scripts/check_borrowed_identity.py", ROOT / "scripts/review_borrowed_cues.py"]:
        path = Path(name)
        hashes[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    write(OUTPUT / "plan.json", {"implementation": hashes, "predecessor_hashes": frozen,
        "starting_budget": before, "max_new_requests": 8, "cumulative_limit_cny": 10,
        "question": "Can the fixed alias story complete identity/attribution/source checks after explicit review?",
        "design": "One previously seen story; fixed sequential engineering regression, no randomization or causal comparison",
        "sequence": ["continue chapter 2", "frozen source oracle", "accept chapter 2", "analyze chapter 3",
                     "only frozen old-Chen review if required", "continue if reviewed", "oracle", "accept"],
        "stop": "First failure, unplanned review or oracle mismatch; no automatic retry",
        "review_policy": "Only exact terminal-colon omission and explicit old-Chen quote; raw model outputs retained",
        "exclusions": ["generation", "publication", "metadata approval", "semantic approval", "200k completion"],
        "pricing_rechecked": "2026-11-16", "pricing_source": "https://api-docs.deepseek.com/zh-cn/quick_start/pricing/",
        "skill": "experimental-design: frozen schedule and stop rules; no statistical efficacy claim"})
    store = ChapterCheckpointStore(OUTPUT / "chapters.sqlite")
    budget = LimitedBudget(OUTPUT / "currency.sqlite")
    provider = RecordedProvider(CapacityProvider(budget, key), OUTPUT, "reviewed")
    receipt = {"status": "INCOMPLETE", "published": False, "human_signoff": False, "steps": []}
    write(OUTPUT / "started.json", receipt)

    async def command(action, arguments=None):
        _, revision = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=binding["source_sha256"])
        result = await ChapterRuntime(store).execute(**binding, expected_revision=revision,
            request_id=f"reviewed-{revision}-{action}", action=action, arguments=arguments,
            provider=provider if action in {"continue", "analyze"} else None)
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
            snapshot = await command("continue" if index == 1 else "analyze")
            if index == 2 and snapshot["candidate"]["structure_review_snapshot"]:
                snapshot = await command("review_entity_identity", {"decision": third_identity_decision(snapshot, spans)})
                snapshot = await command("continue")
            check = review_terminal_colon(snapshot, expected)
            write(OUTPUT / f"unit-{index}-oracle.json", check)
            snapshot = await command("accept", {"decisions": check["decisions"]})
            print(json.dumps({"accepted_units": index + 1, "budget": budget.status()}), flush=True)
        if (snapshot["status"] != "COMPLETE_ANALYSIS"
                or len(snapshot["accepted_structure"]["characters"]) != 3
                or len(snapshot["accepted_structure"]["dialogues"]) != 15):
            raise ValueError("FINAL_REGISTRY_MISMATCH")
        receipt["status"] = "PASS_FIXED_IDENTITY_ATTRIBUTION_SOURCE_ONLY"
    except Exception as exc:
        receipt.update(status="STOPPED", reason=str(exc) if isinstance(exc, ValueError) else type(exc).__name__)
        raise
    finally:
        await provider.close()
        restored, revision = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=binding["source_sha256"])
        write(OUTPUT / "final-snapshot.json", restored.snapshot())
        receipt["revision"] = revision
        receipt["provider_calls"] = [{k: v for k, v in asdict(r).items() if k != "cost"} for r in provider.logger.records]
        receipt["budget"] = budget.status()
        receipt["new_accounted_cny"] = round(budget.status()["accounted_cny"] - before["accounted_cny"], 6)
        receipt["predecessors_unchanged"] = all(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest
                                                for path, digest in frozen.items())
        write(OUTPUT / "receipt.json", receipt)
    print(json.dumps({k: v for k, v in receipt.items() if k != "provider_calls"}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    if parser.parse_args().execute:
        asyncio.run(run())
    else:
        print("DRY_RUN_NO_WRITES_NO_CALLS")

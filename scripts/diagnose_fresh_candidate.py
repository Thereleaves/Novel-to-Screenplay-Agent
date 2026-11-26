"""Fixed one-scene diagnostic inheriting the cumulative 10 CNY ledger.

Dry-run by default. Two HTTP attempts total, including JSON repair, no transport
retry, no directory override/reuse, no rewrite or publication. Old CLI/evidence
bytes remain unchanged. A failed or interrupted attempt retains its reservation.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil

from packages.agent import dialogue_obligation_definitions as prompts
from packages.agent.chapter_obligation_binding import verify_obligation_inputs
from packages.agent.chapter_obligation_diagnostic import (
    diagnose_saved_scene,
    verify_saved_diagnostic,
)
from packages.agent.human_dialogue_review import digest
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.diagnose_chapter_obligations import write_private
from scripts.run_capacity_200k import CapacityProvider, SettledBudget, implementation
from scripts.verify_fresh_workflow_result import (
    DIRECTORY,
    INPUTS,
    REPORT,
    ROOT,
    read,
    require,
    sha,
    verify,
)

OUTPUT = ROOT / "data/real_acceptance/fresh-candidate-diagnostic-20261125"
PARENT = DIRECTORY / "currency.sqlite"
SCENE = "screenplay-scene:fresh-archive:0001"
LIMITS = {"max_requests": 2, "max_input_chars": 40000, "max_output_tokens": 8192,
          "currency_limit_cny": 10, "max_total_attempts": 179}


def preflight():
    require(read(REPORT) == verify(), "PARENT_EVIDENCE_CHANGED")
    inputs = read(INPUTS)
    binding = inputs["binding"]
    store = ChapterCheckpointStore(DIRECTORY / "chapters.sqlite", read_only=True)

    def loader():
        return store.load(project_id=binding["project_id"], run_id=binding["run_id"],
                          expected_source_sha256=binding["source_sha256"])

    verify_obligation_inputs(*loader(), inputs)
    row = next(r for r in inputs["scenes"] if r["screenplay_scene_id"] == SCENE)
    require(row["input"] is not None, "NONEMPTY_SCENE_REQUIRED")
    contexts = [prompts.messages_for_source(row["input"]), prompts.messages_for_candidate(row["input"])]
    sizes = [sum(len(v) for m in messages for v in m.values()) for messages in contexts]
    require(max(sizes) <= LIMITS["max_input_chars"], "INPUT_LIMIT_EXCEEDED")
    before = SettledBudget(PARENT).status()
    require(before["accounted_cny"] == 5.108636 and before["new_attempts"] == before["settled_attempts"] == 177,
            "LATEST_SETTLED_LEDGER_REQUIRED")
    hashes = implementation()
    for name in ("scripts/diagnose_fresh_candidate.py", "scripts/diagnose_chapter_obligations.py",
                 "scripts/verify_fresh_workflow_result.py", "scripts/check_fresh_workflow_content.py"):
        hashes[name] = sha(ROOT / name)
    return {"kind": "SINGLE_SCENE_OBLIGATION_RUN_V1", "inputs": inputs, "scene_id": SCENE,
            "prompt_version": prompts.PROMPT_VERSION, "limits": LIMITS, "model": "deepseek-flash",
            "message_sha256": [digest(m) for m in contexts], "input_chars": sizes,
            "starting_budget": before, "parent_ledger_sha256": sha(PARENT),
            "parent_evidence_report_sha256": sha(REPORT), "implementation_sha256": hashes,
            "pricing_checked": "2026-11-25", "pricing_source": "https://api-docs.deepseek.com/zh-cn/quick_start/pricing/",
            "scope": "One saved scene: delegated-message and narrative-repetition diagnostics only. Not full quality scoring or rewrite comparison.",
            "stop": "First failure, invalid evidence or exhaustion; no second output directory and no automatic continuation."}, loader


async def execute(*, live=False):
    plan, loader = preflight()
    if not live:
        return {"status": "DRY_RUN", "model_calls": 0, "writes": False,
                "limits": plan["limits"], "starting_budget": plan["starting_budget"],
                "input_chars": plan["input_chars"], "plan_sha256": digest(plan)}
    key = os.environ.get("DEEPSEEK_API_KEY")
    require(bool(key), "MODEL_KEY_REQUIRED")
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    write_private(OUTPUT / "manifest.json", plan)
    shutil.copy2(PARENT, OUTPUT / "budget.sqlite")
    require(sha(OUTPUT / "budget.sqlite") == plan["parent_ledger_sha256"] == sha(PARENT),
            "PARENT_LEDGER_CHANGED_DURING_COPY")
    (OUTPUT / "budget.sqlite").chmod(0o600)
    budget = SettledBudget(OUTPUT / "budget.sqlite", max_attempts=plan["limits"]["max_total_attempts"])
    provider = None
    record = {"status": "FAILED", "manifest_sha256": digest(plan), "report": None,
              "published": False, "applied": False, "automatic_publication_allowed": False}
    try:
        provider = CapacityProvider(budget, key)
        report = await diagnose_saved_scene(provider, loader, plan["inputs"], screenplay_scene_id=plan["scene_id"],
            persist=lambda phase, value: write_private(OUTPUT / f"raw-{phase.lower()}.json", value))
        verified = verify_saved_diagnostic(loader, plan["inputs"], report)
        require(sha(PARENT) == plan["parent_ledger_sha256"], "PARENT_LEDGER_CHANGED")
        record.update(status="DIAGNOSTIC_SAVED_NOT_ACCEPTED", report=verified["report"])
    except asyncio.CancelledError:
        record["status"] = "CANCELLED"
        raise
    except Exception as exc:  # noqa: BLE001 - never persist provider/key/error text
        record["error_type"] = type(exc).__name__
    finally:
        try:
            if provider is not None:
                await provider.close()
        except Exception as exc:  # noqa: BLE001
            record.update(status="FAILED", report=None, error_type=type(exc).__name__)
        finally:
            record["budget"] = budget.status()
            record["artifacts_sha256"] = {p.name: sha(p) for p in OUTPUT.iterdir() if p.is_file()}
            write_private(OUTPUT / "result.json", record)
    return {"status": record["status"], "budget": record["budget"], "published": False, "applied": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if args.execute:
        from dotenv import load_dotenv
        load_dotenv()
    result = asyncio.run(execute(live=args.execute))
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] in {"DRY_RUN", "DIAGNOSTIC_SAVED_NOT_ACCEPTED"} else 1


if __name__ == "__main__":
    raise SystemExit(main())

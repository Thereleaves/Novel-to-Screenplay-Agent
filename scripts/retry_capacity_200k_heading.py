"""One explicit heading-fix trial; old evidence immutable, cumulative budget copied.

No automatic retries, no publication, no analysis rerun. A fresh output directory
is required. Production generation keys decide cache eligibility after prompt change.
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
from scripts.check_capacity_200k import PROJECT, RUN, fresh_session, manifest
from scripts.run_capacity_200k import (
    CapacityProvider,
    RecordedProvider,
    SettledBudget,
    implementation,
)


def verify_previous(directory, report):
    for name, expected in report["frozen_sha256"].items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != expected:
            raise ValueError("PREVIOUS_EVIDENCE_CHANGED: " + name)
    budget = SettledBudget(directory / "currency-v2.sqlite").status()
    if budget["accounted_cny"] != report["cumulative_budget"]["conservative_ledger_accounted_cny"]:
        raise ValueError("PREVIOUS_BUDGET_CHANGED")
    return budget


def check_candidate(session):
    generation = session.generation_result()
    candidate = generation.get("candidate")
    if not candidate:
        return {"status": "FAILED_NO_CANDIDATE", "generation": generation}
    scenes = candidate["screenplay"]["scenes"]
    accepted = session.snapshot()["accepted_structure"]["scenes"]
    spans = fresh_session().checkpoint()["payload"]["spans"]
    expected = [s["id"] for s in spans if '苏晚说：“我记住了。”' in s["normalized_text"]]
    lines = [b for scene in scenes for b in scene["blocks"] if b["block_type"] == "DIALOGUE"]
    if (len(scenes) != len(accepted) or len(lines) != 40
            or [b["source_span_ids"] for b in lines] != [[sid] for sid in expected]
            or any(b["text"] != "我记住了。" or b["speaker_id"] != "char:capacity-200k:0001" for b in lines)
            or any(scene["blocks"][0]["text"] != f"场景 - {meta['location']} - 白天"
                   for scene, meta in zip(scenes, accepted, strict=True))):
        raise ValueError("GENERATED_FIXED_ORACLE_MISMATCH")
    return {"status": "PASS_SYNTHETIC_CAPACITY_NOT_SEMANTIC_APPROVAL",
            "scenes": len(scenes), "dialogues": len(lines), "published": False,
            "natural_novel_quality_verified": False, "original_scene_granularity_failure_resolved": False}


async def run(previous, output):
    root = Path(__file__).resolve().parents[1]
    if previous.resolve().parent != root / "data/real_acceptance" or output.resolve().parent != previous.resolve().parent:
        raise ValueError("ISOLATED_EVIDENCE_DIRECTORY_REQUIRED")
    # This is a one-shot trial, not a reusable ledger-fork command. Another output
    # name must not create a second allowance from the same historical balance.
    if output.resolve().name != "capacity-200k-heading-v3-20261115":
        raise ValueError("FIXED_SUCCESSOR_LEDGER_REQUIRED")
    report_path = root / "notes/reviews/A_CAPACITY_200K_CONTINUATION_RESULT_2026-11-15.json"
    report = json.loads(report_path.read_text())
    budget_before = verify_previous(previous, report)
    output.mkdir(mode=0o700, exist_ok=False)
    # Old DB, ledger and receipts remain byte-for-byte untouched. The copied
    # ledger includes all reservations/settlements, not a renewed allowance.
    for name in ("chapters.sqlite", "currency-v2.sqlite"):
        shutil.copy2(previous / name, output / name)
    store = ChapterCheckpointStore(output / "chapters.sqlite")
    source_hash = manifest()["source_sha256"]
    session, revision = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=source_hash)
    if revision != 82 or session.generation_result()["outcome"] != "FAILED":
        raise ValueError("EXPECTED_FAILED_GENERATION_REQUIRED")
    protocol = {"version": "heading-fix-v3", "previous_report_sha256": hashlib.sha256(report_path.read_bytes()).hexdigest(),
        "source_sha256": source_hash, "implementation": implementation(),
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "starting_budget": budget_before, "cumulative_limit_cny": 10,
        "request": {"target_format": "short_drama", "retry": True},
        "automatic_retry": False, "publication": False,
        "scope": "Same synthetic capacity oracle, new heading prompt; not a causal quality comparison"}
    (output / "plan.json").write_text(json.dumps(protocol, ensure_ascii=False, indent=2))
    budget = SettledBudget(output / "currency-v2.sqlite")
    provider = RecordedProvider(CapacityProvider(budget, os.environ["DEEPSEEK_API_KEY"]), output, "heading-v3")
    receipt = {"status": "INCOMPLETE"}
    (output / "result.json").write_text(json.dumps(receipt))
    try:
        result = await ChapterRuntime(store).execute(project_id=PROJECT, run_id=RUN,
            source_sha256=source_hash, expected_revision=revision, request_id="capacity-heading-v3",
            action="generate", arguments=protocol["request"], provider=provider)
        saved, final_revision = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=source_hash)
        receipt.update(check_candidate(saved), runtime_status=result["status"], revision=final_revision)
    except Exception as exc:
        receipt.update(status="STOPPED", error_type=type(exc).__name__)
        raise
    finally:
        await provider.close()
        receipt["provider_calls"] = [{k: v for k, v in asdict(record).items() if k != "cost"}
                                     for record in provider.logger.records]
        receipt["budget"] = budget.status()
        verify_previous(previous, report)
        (output / "result.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2))
        print(json.dumps({k: v for k, v in receipt.items() if k not in {"provider_calls", "generation"}}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if args.execute:
        asyncio.run(run(args.previous, args.output))
    else:
        print("DRY_RUN_NO_CALLS_NO_WRITES")

"""Frozen v0.1.13 sequential regression: stop at the first content discrepancy."""
import argparse
import asyncio
import hashlib
import json
import os
import shutil
from dataclasses import asdict

from pydantic import TypeAdapter

from packages.agent.multi_scene_execution import MultiSceneResult, execute_multi_scene
from packages.agent.single_scene_execution import SingleSceneCandidate
from packages.agent.state import AgentState
from packages.prompts.screenplay_generate_v0_1 import PROMPT_VERSION
from scripts.retest_borrowed_recipient import ROOT, check_hashes, prepare
from scripts.run_borrowed_generation import scene_checks
from scripts.run_capacity_200k import (
    CapacityProvider,
    RecordedProvider,
    SettledBudget,
    implementation,
)
from scripts.run_last_ferry import NoModel, write

REPORT = ROOT / "notes/reviews/A_BORROWED_RECIPIENT_RETEST_2026-11-16.json"
OUTPUT = ROOT / "data/real_acceptance/borrowed-v013-20261116"


class TrialBudget(SettledBudget):
    def reserve(self, **kwargs):
        if self.status()["new_attempts"] >= 151:
            raise ValueError("EIGHT_REQUEST_LIMIT")
        return super().reserve(**kwargs)


def preflight():
    _, _, inputs, story, spans, _, _, _ = prepare()
    report = json.loads(REPORT.read_text())
    prior = ROOT / report["evidence_directory"]
    check_hashes(prior, report["frozen_sha256"])
    ledger = ROOT / report["budget"]["active_ledger"]
    if ledger != prior / "currency.sqlite" or PROMPT_VERSION != "v0.1.13":
        raise ValueError("VERSION_OR_LEDGER_CHANGED")
    before = TrialBudget(ledger).status()
    if before["accounted_cny"] != 4.226176 or before["new_attempts"] != 143:
        raise ValueError("LATEST_BALANCE_REQUIRED")
    return report, inputs, story, spans, ledger, before


async def run():
    report, inputs, story, spans, ledger, before = preflight()
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("MODEL_KEY_REQUIRED")
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    shutil.copy2(ledger, OUTPUT / "currency.sqlite")
    hashes = implementation()
    for name in ("run_borrowed_v013.py", "retest_borrowed_recipient.py", "prepare_borrowed_generation.py",
                 "run_borrowed_generation.py", "audit_narrative_coverage.py", "check_last_ferry.py"):
        path = ROOT / "scripts" / name
        hashes[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    write(OUTPUT / "plan.json", {"implementation": hashes, "prior_hashes": report["frozen_sha256"],
        "starting_budget": before, "max_new_requests": 8, "prompt_version": PROMPT_VERSION,
        "method": "experimental-design: fixed sequential engineering regression, not independent quality evidence",
        "stop": "First runtime/literal coverage/event failure before next scene; no network retries; existing one quote repair per scene remains bounded by total request budget",
        "scope": "Five scenes of previously seen reviewed story, fresh generation, no publication",
        "acceptance": inputs["fixture"]["acceptance"], "published": False})
    write(OUTPUT / "inputs.json", inputs)
    budget = TrialBudget(OUTPUT / "currency.sqlite")
    provider = RecordedProvider(CapacityProvider(budget, key), OUTPUT, "v013")
    receipt = {"status": "INCOMPLETE", "published": False, "human_signoff": False}
    write(OUTPUT / "started.json", receipt)
    saved, prefix, covered = [], [], set()

    async def save(candidate):
        saved.append(candidate)
        raw = candidate.model_dump(mode="json")
        write(OUTPUT / f"scene-{len(saved):02d}.json", raw)
        scene = next(s for s in story.scenes if s.id == candidate.scene_id)
        prefix.extend(raw["screenplay"]["scenes"])
        covered.update(scene.source_span_ids)
        check = scene_checks(inputs, scene, raw, prefix, covered)
        write(OUTPUT / f"audit-{len(saved):02d}.json", check)
        print(json.dumps({"scene": len(saved), "audit": check["status"]}), flush=True)
        if check["status"] != "PASS_LITERAL_ONLY":
            raise ValueError("CONTENT_REVIEW_BEFORE_NEXT_SCENE")

    args = {"state": AgentState.model_validate(inputs["state"]),
            "structure_artifact_id": inputs["structure_artifact_id"], "target_format": "short_drama"}
    try:
        result = await execute_multi_scene(provider, story, spans, save_scene=save, **args)
        write(OUTPUT / "result.json", TypeAdapter(MultiSceneResult).dump_python(result, mode="json"))
        receipt.update(status=result.outcome, error_code=result.error_code)
        if result.candidate:
            restored = await execute_multi_scene(NoModel(), story, spans,
                resume_candidates=tuple(SingleSceneCandidate.model_validate(c.model_dump()) for c in saved), **args)
            if restored.logical_calls != 0 or restored.candidate != result.candidate:
                raise ValueError("ZERO_CALL_RESTORE_MISMATCH")
            receipt.update(status="PASS_LITERAL_ONLY_REQUIRES_SEMANTIC_INSPECTION", zero_call_restore=True)
    except ValueError as exc:
        if str(exc) != "CONTENT_REVIEW_BEFORE_NEXT_SCENE":
            raise
        receipt.update(status="STOPPED", reason=str(exc))
    finally:
        await provider.close()
        receipt.update(saved_scenes=len(saved), budget=budget.status(),
            new_accounted_cny=round(budget.status()["accounted_cny"] - before["accounted_cny"], 6),
            provider_calls=[{k: v for k, v in asdict(r).items() if k != "cost"}
                            for r in provider.logger.records])
        check_hashes(ROOT / report["evidence_directory"], report["frozen_sha256"])
        receipt["predecessors_unchanged"] = True
        write(OUTPUT / "receipt.json", receipt)
    print(json.dumps(receipt, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    if parser.parse_args().execute:
        asyncio.run(run())
    else:
        preflight()
        print("PREFLIGHT_PASS_NO_WRITES_NO_CALLS")

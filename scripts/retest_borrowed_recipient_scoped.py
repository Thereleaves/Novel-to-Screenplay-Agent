"""Correctly scoped successor to the zero-call context-boundary failure."""
import argparse
import asyncio
import hashlib
import json
import os
import shutil
from dataclasses import asdict

from packages.agent.single_scene_execution import execute_single_scene
from packages.agent.state import AgentState, RunLifecycleStatus
from packages.domain import Phase, StoryStructure
from scripts.retest_borrowed_recipient import ROOT, OneRequestBudget, check_hashes, prepare
from scripts.run_borrowed_generation import scene_checks
from scripts.run_capacity_200k import CapacityProvider, RecordedProvider, implementation
from scripts.run_last_ferry import write

OUTPUT = ROOT / "data/real_acceptance/borrowed-recipient-scoped-20261116"


def scoped_context(inputs, story, spans):
    scene = story.scenes[0]
    scoped = StoryStructure(characters=story.characters, scenes=[scene],
        dialogues=[d for d in story.dialogues if d.scene_id == scene.id])
    selected = [s for s in spans if s.id in scene.source_span_ids]
    state = AgentState.model_validate({**inputs["state"], "phase": Phase.ADAPT,
                                      "lifecycle_status": RunLifecycleStatus.RUNNING, "task": None})
    return scoped, selected, state


async def run():
    previous, preflight, inputs, story, spans, cues, before, ledger = prepare()
    scoped, selected, state = scoped_context(inputs, story, spans)
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("MODEL_KEY_REQUIRED")
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    shutil.copy2(ledger, OUTPUT / "currency.sqlite")
    hashes = implementation()
    for name in ("retest_borrowed_recipient_scoped.py", "retest_borrowed_recipient.py",
                 "run_borrowed_generation.py", "audit_narrative_coverage.py", "check_last_ferry.py",
                 "prepare_borrowed_generation.py"):
        path = ROOT / "scripts" / name
        hashes[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    write(OUTPUT / "plan.json", {
        "implementation": hashes, "prior_hashes": previous["frozen_sha256"],
        "preflight_hashes": preflight["frozen_sha256"], "starting_budget": before,
        "max_new_requests": 1, "scope": "First scene only; previously seen story, not an independent quality benchmark",
        "stop": "One request, no retries; runtime/coverage/event issues require review before any later scene",
        "method": "experimental-design: predeclared engineering regression, not causal comparison",
        "required_recipient_cues": cues, "published": False,
        "pricing_checked": "2026-11-16; official Flash peak input 2/output 8 CNY per million tokens",
        "acceptance": "Unmodified literal oracle; attribution omissions reviewed separately"})
    write(OUTPUT / "inputs.json", inputs)
    budget = OneRequestBudget(OUTPUT / "currency.sqlite")
    provider = RecordedProvider(CapacityProvider(budget, key), OUTPUT, "recipient")
    receipt = {"status": "INCOMPLETE", "published": False, "human_signoff": False}
    write(OUTPUT / "started.json", receipt)
    try:
        result = await execute_single_scene(provider, scoped, selected, state=state,
            structure_artifact_id=inputs["structure_artifact_id"],
            scene_id=scoped.scenes[0].id, target_format="short_drama")
        write(OUTPUT / "result.json", result.model_dump(mode="json"))
        receipt.update(status=result.outcome, errors=[e.model_dump(mode="json") for e in result.state.errors])
        if result.candidate:
            candidate = result.candidate.model_dump(mode="json")
            write(OUTPUT / "scene-01.json", candidate)
            check = scene_checks(inputs, scoped.scenes[0], candidate,
                candidate["screenplay"]["scenes"], set(scoped.scenes[0].source_span_ids))
            write(OUTPUT / "audit-01.json", check)
            receipt.update(status=check["status"], saved_scenes=1)
    finally:
        await provider.close()
        receipt["budget"] = budget.status()
        receipt["new_accounted_cny"] = round(budget.status()["accounted_cny"] - before["accounted_cny"], 6)
        receipt["provider_calls"] = [{k: v for k, v in asdict(r).items() if k != "cost"}
                                     for r in provider.logger.records]
        check_hashes(ROOT / previous["evidence_directory"], previous["frozen_sha256"])
        check_hashes(ROOT / preflight["evidence_directory"], preflight["frozen_sha256"])
        receipt["predecessors_unchanged"] = True
        write(OUTPUT / "receipt.json", receipt)
    print(json.dumps(receipt, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    if parser.parse_args().execute:
        asyncio.run(run())
    else:
        prepared = prepare()
        scoped_context(prepared[2], prepared[3], prepared[4])
        print("PREFLIGHT_PASS_NO_WRITES_NO_CALLS")

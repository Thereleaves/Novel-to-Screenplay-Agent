"""One paid first-scene regression; immutable predecessor, no retry/publication."""
import argparse
import asyncio
import hashlib
import json
import os
import shutil
from dataclasses import asdict
from pathlib import Path

from packages.agent.screenplay_content import CONTENT_CONTRACT
from packages.agent.single_scene_execution import execute_single_scene
from packages.agent.state import AgentState
from packages.domain import SourceSpan, StoryStructure
from packages.prompts.source_order_plan import build_required_recipient_cues
from scripts.check_borrowed_identity import ROOT
from scripts.prepare_borrowed_generation import replay_beat, validate_fixture
from scripts.run_borrowed_generation import scene_checks
from scripts.run_capacity_200k import (
    CapacityProvider,
    RecordedProvider,
    SettledBudget,
    implementation,
)
from scripts.run_last_ferry import write

PREVIOUS = ROOT / "notes/reviews/A_BORROWED_GENERATION_RESULT_2026-11-16.json"
PREFLIGHT = ROOT / "notes/reviews/A_BORROWED_GENERATION_PREFLIGHT_2026-11-16.json"
OUTPUT = ROOT / "data/real_acceptance/borrowed-recipient-retest-20261116"


def check_hashes(directory, hashes):
    for name, expected in hashes.items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != expected:
            raise ValueError("FROZEN_EVIDENCE_CHANGED")


class OneRequestBudget(SettledBudget):
    def reserve(self, **kwargs):
        if self.status()["new_attempts"] >= 143:
            raise ValueError("ONE_REQUEST_LIMIT")
        return super().reserve(**kwargs)


def prepare():
    previous = json.loads(PREVIOUS.read_text())
    prior = ROOT / previous["evidence_directory"]
    check_hashes(prior, previous["frozen_sha256"])
    preflight = json.loads(PREFLIGHT.read_text())
    source = ROOT / preflight["evidence_directory"]
    check_hashes(source, preflight["frozen_sha256"])
    inputs = json.loads((source / "inputs.json").read_text())
    original = StoryStructure.model_validate_json((source / "original-structure.json").read_text())
    story = replay_beat(original, inputs["spans"], json.loads((source / "review-receipt.json").read_text()))
    if story.model_dump(mode="json") != inputs["structure"]:
        raise ValueError("REVIEWED_STRUCTURE_CHANGED")
    validate_fixture(inputs["fixture"], inputs["spans"], story)
    spans = [SourceSpan.model_validate(s) for s in inputs["spans"]]
    cues = build_required_recipient_cues(
        [d for d in story.dialogues if d.scene_id == story.scenes[0].id], spans, story.characters)
    if not any(c["text"] == "周岑问许宁：" for c in cues):
        raise ValueError("RECIPIENT_FIX_NOT_ACTIVE")
    if CONTENT_CONTRACT != "screenplay-content-v4-direct-question-cue":
        raise ValueError("CONTENT_CONTRACT_CHANGED")
    ledger = ROOT / previous["budget"]["active_ledger"]
    if ledger != prior / "currency.sqlite":
        raise ValueError("LATEST_LEDGER_REQUIRED")
    before = OneRequestBudget(ledger).status()
    if before["accounted_cny"] != 4.191318 or before["new_attempts"] != 142:
        raise ValueError("LATEST_BALANCE_REQUIRED")
    return previous, preflight, inputs, story, spans, cues, before, ledger


async def run():
    previous, preflight, inputs, story, spans, cues, before, ledger = prepare()
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("MODEL_KEY_REQUIRED")
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    shutil.copy2(ledger, OUTPUT / "currency.sqlite")
    hashes = implementation()
    for path in (Path(__file__), ROOT / "scripts/run_borrowed_generation.py",
                 ROOT / "scripts/audit_narrative_coverage.py", ROOT / "scripts/check_last_ferry.py",
                 ROOT / "scripts/prepare_borrowed_generation.py"):
        hashes[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    write(OUTPUT / "plan.json", {
        "implementation": hashes, "prior_hashes": previous["frozen_sha256"],
        "preflight_hashes": preflight["frozen_sha256"], "starting_budget": before,
        "content_contract": CONTENT_CONTRACT, "max_new_requests": 1,
        "scope": "First scene only, engineering regression on a previously seen story; no causal or general quality claim",
        "method": "experimental-design: fixed scope and stopping rule before collection",
        "stop": "After one scene regardless of outcome; no repair/retry; no later scene until content review",
        "required_recipient_cues": cues, "published": False,
        "acceptance": "Existing unmodified literal coverage and event checks; diagnose permissible attribution separately"})
    write(OUTPUT / "inputs.json", inputs)
    budget = OneRequestBudget(OUTPUT / "currency.sqlite")
    provider = RecordedProvider(CapacityProvider(budget, key), OUTPUT, "recipient")
    receipt = {"status": "INCOMPLETE", "published": False, "human_signoff": False}
    write(OUTPUT / "started.json", receipt)
    try:
        scene = story.scenes[0]
        result = await execute_single_scene(provider, story, spans,
            state=AgentState.model_validate(inputs["state"]),
            structure_artifact_id=inputs["structure_artifact_id"],
            scene_id=scene.id, target_format="short_drama")
        write(OUTPUT / "result.json", result.model_dump(mode="json"))
        receipt.update(status=result.outcome, errors=[e.model_dump(mode="json") for e in result.state.errors])
        if result.candidate:
            candidate = result.candidate.model_dump(mode="json")
            write(OUTPUT / "scene-01.json", candidate)
            check = scene_checks(inputs, scene, candidate, candidate["screenplay"]["scenes"],
                                 set(scene.source_span_ids))
            write(OUTPUT / "audit-01.json", check)
            receipt.update(status=check["status"], saved_scenes=1)
    except Exception as exc:
        receipt.update(status="STOPPED", reason=type(exc).__name__)
        raise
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
        prepare()
        print("PREFLIGHT_PASS_NO_WRITES_NO_CALLS")

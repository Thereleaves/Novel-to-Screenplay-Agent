"""One fresh scene-4 request, carrying the frozen browser ledger; dry-run default."""
import argparse
import asyncio
import hashlib
import json
import os
import shutil
from pathlib import Path

from packages.agent.screenplay_content import CONTENT_CONTRACT
from packages.agent.single_scene_execution import execute_single_scene
from packages.agent.state import AgentState, RunLifecycleStatus
from packages.domain import Phase, SourceSpan, StoryStructure
from packages.prompts.screenplay_generate_v0_1 import PROMPT_VERSION
from packages.prompts.source_order_plan import build_required_recipient_cues
from scripts.review_pure_attribution import review
from scripts.run_capacity_200k import (
    CapacityProvider,
    RecordedProvider,
    SettledBudget,
    implementation,
)
from scripts.run_last_ferry import write
from scripts.serve_budgeted_browser import ROOT, preflight
from scripts.serve_replay_readback import frozen_files

REPORT = ROOT / "notes/reviews/A_BUDGETED_BROWSER_2026-11-16.json"
OUTPUT = ROOT / "data/real_acceptance/registered-recipient-v014-20261117"


def scoped_context(inputs, index=3):
    story = StoryStructure.model_validate(inputs["structure"])
    scene = story.scenes[index]
    scoped = StoryStructure(characters=story.characters, scenes=[scene],
        dialogues=[d for d in story.dialogues if d.scene_id == scene.id])
    selected = [SourceSpan.model_validate(s) for s in inputs["spans"] if s["id"] in scene.source_span_ids]
    state = AgentState.model_validate({**inputs["state"], "phase": Phase.ADAPT,
        "lifecycle_status": RunLifecycleStatus.RUNNING, "task": None})
    return scoped, selected, state


def prepare():
    previous = json.loads(REPORT.read_text("utf-8"))
    prior, _ = frozen_files(ROOT, previous)
    _, _, _, _, expected = preflight()
    inputs = json.loads((ROOT / "data/real_acceptance/borrowed-generation-preflight-20261116/inputs.json").read_text())
    if inputs["structure"] != expected:
        raise ValueError("FROZEN_STRUCTURE_CHANGED")
    scoped, selected, state = scoped_context(inputs)
    if scoped.scenes[0].id != "scene:borrowed-identity:0004":
        raise ValueError("SCENE_FOUR_REQUIRED")
    cues = build_required_recipient_cues(scoped.dialogues, selected,
        [c for c in scoped.characters if c.id in scoped.scenes[0].cast_ids])
    if not any(c["text"] == "许宁对老陈说：" for c in cues):
        raise ValueError("REGISTERED_ALIAS_GUARD_REQUIRED")
    if (PROMPT_VERSION != "v0.1.14"
            or CONTENT_CONTRACT != "screenplay-content-v5-registered-recipient-alias"):
        raise ValueError("FROZEN_RUNTIME_VERSION_REQUIRED")
    ledger = prior / "currency.sqlite"
    if ROOT / previous["budget"]["active_ledger"] != ledger:
        raise ValueError("LATEST_LEDGER_REQUIRED")
    before = SettledBudget(ledger).status()
    if (before["accounted_cny"] != 4.52842 or before["new_attempts"] != 153
            or before["settled_attempts"] != 153):
        raise ValueError("LATEST_SETTLED_BALANCE_REQUIRED")
    return inputs, scoped, selected, state, cues, ledger, before


async def run():
    inputs, scoped, selected, state, cues, ledger, before = prepare()
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("MODEL_KEY_REQUIRED")
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    shutil.copy2(ledger, OUTPUT / "currency.sqlite")
    hashes = implementation()
    for path in (Path(__file__), ROOT / "scripts/review_pure_attribution.py",
                 ROOT / "scripts/run_borrowed_generation.py", ROOT / "scripts/audit_narrative_coverage.py"):
        hashes[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    write(OUTPUT / "plan.json", {"implementation": hashes, "starting_budget": before,
        "parent_report": str(REPORT.relative_to(ROOT)), "parent_report_sha256": hashlib.sha256(REPORT.read_bytes()).hexdigest(),
        "parent_ledger_sha256": hashlib.sha256(ledger.read_bytes()).hexdigest(),
        "max_new_requests": 1, "max_total_attempts": 154, "total_limit_cny": 10,
        "scene_id": scoped.scenes[0].id, "required_recipient_cues": cues,
        "prompt_version": PROMPT_VERSION, "content_contract": CONTENT_CONTRACT,
        "design": "experimental-design: one previously seen scene, fixed engineering regression, no independent quality claim",
        "stop": "After one request regardless of outcome. No paid repair/retry, no other scenes, no publication.",
        "pricing_checked": "2026-11-17", "pricing_source": "https://api-docs.deepseek.com/zh-cn/quick_start/pricing/",
        "acceptance": "Existing exact coverage, dialogue identity, literal event order and narrow canonical attribution review; no relaxed oracle",
        "published": False})
    write(OUTPUT / "inputs.json", inputs)
    budget = SettledBudget(OUTPUT / "currency.sqlite", max_attempts=154)
    provider = RecordedProvider(CapacityProvider(budget, key), OUTPUT, "alias-recipient")
    receipt = {"status": "INCOMPLETE", "published": False, "human_signoff": False,
               "semantic_approval": False}
    try:
        result = await execute_single_scene(provider, scoped, selected, state=state,
            structure_artifact_id=inputs["structure_artifact_id"],
            scene_id=scoped.scenes[0].id, target_format="short_drama")
        write(OUTPUT / "result.json", result.model_dump(mode="json"))
        receipt.update(status=result.outcome, errors=[e.code for e in result.state.errors])
        if result.candidate:
            candidate = result.candidate.model_dump(mode="json")
            write(OUTPUT / "scene-04.json", candidate)
            checked = review(inputs, scoped.scenes[0], candidate, candidate["screenplay"]["scenes"],
                set(scoped.scenes[0].source_span_ids))
            write(OUTPUT / "content-audit.json", checked)
            receipt.update(status=checked["status"], scene_saved=True)
    except BaseException as exc:
        receipt.update(status="STOPPED", reason=type(exc).__name__)
        raise
    finally:
        await provider.close()
        receipt.update(budget=budget.status(),
            new_accounted_cny=round(budget.status()["accounted_cny"] - before["accounted_cny"], 6))
        prepare()  # Recheck every predecessor, without opening a model client.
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
        print(json.dumps({"status": "PREFLIGHT_NO_WRITES_NO_CALLS", "budget": prepared[-1], "max_new_requests": 1}))

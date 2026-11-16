"""One fixed generation trial on reviewed input; stop before paying for the next bad scene."""
import argparse
import asyncio
import hashlib
import json
import os
import shutil
from dataclasses import asdict
from pathlib import Path

from pydantic import TypeAdapter

from packages.agent.multi_scene_execution import MultiSceneResult, execute_multi_scene
from packages.agent.multi_scene_plan import build_multi_scene_plan
from packages.agent.single_scene_execution import SingleSceneCandidate
from packages.agent.state import AgentState
from packages.domain import SourceSpan, StoryStructure
from scripts.audit_narrative_coverage import audit
from scripts.check_borrowed_identity import ROOT
from scripts.check_last_ferry import event_audit
from scripts.prepare_borrowed_generation import replay_beat, validate_fixture
from scripts.run_capacity_200k import (
    CapacityProvider,
    RecordedProvider,
    SettledBudget,
    implementation,
)
from scripts.run_last_ferry import NoModel, write

REPORT = ROOT / "notes/reviews/A_BORROWED_GENERATION_PREFLIGHT_2026-11-16.json"
OUTPUT = ROOT / "data/real_acceptance/borrowed-generation-20261116"


class LimitedBudget(SettledBudget):
    def reserve(self, **kwargs):
        if self.status()["new_attempts"] >= 149:
            raise ValueError("EIGHT_REQUEST_LIMIT")
        return super().reserve(**kwargs)


def scene_checks(inputs, scene, candidate, prefix_scenes, covered):
    spans = inputs["spans"]
    selected = [s for s in spans if s["id"] in scene.source_span_ids]
    excluded = [spans[i]["id"] for i in inputs["fixture"]["excluded_heading_indices"]
                if spans[i]["id"] in scene.source_span_ids]
    structure = {"dialogues": [d for d in inputs["structure"]["dialogues"] if d["scene_id"] == scene.id]}
    coverage = audit(selected, structure, {"outcome": "READY_CANDIDATE", "candidate": candidate},
                     excluded_span_ids=excluded)
    events = [e for e in inputs["fixture"]["events"] if spans[e["paragraph"]]["id"] in covered]
    ids = {e["id"] for e in events}
    fixture = {"events": events, "event_order": [pair for pair in inputs["fixture"]["event_order"]
                                                if set(pair) <= ids]}
    anchors = event_audit(fixture, [SourceSpan.model_validate(s) for s in spans],
                         {"screenplay": {"scenes": prefix_scenes}})
    return {"coverage": coverage, "events": anchors,
            "status": "PASS_LITERAL_ONLY" if coverage["status"] == "PASS_LITERAL_COVERAGE_ONLY"
            and anchors["status"] == "PASS_LITERAL_EVENTS_ONLY" else "REVIEW_REQUIRED"}


async def run():
    report = json.loads(REPORT.read_text("utf-8"))
    prior = ROOT / report["evidence_directory"]
    for name, expected in report["frozen_sha256"].items():
        if hashlib.sha256((prior / name).read_bytes()).hexdigest() != expected:
            raise ValueError("PREFLIGHT_CHANGED")
    inputs = json.loads((prior / "inputs.json").read_text("utf-8"))
    original = StoryStructure.model_validate_json((prior / "original-structure.json").read_text())
    story = replay_beat(original, inputs["spans"], json.loads((prior / "review-receipt.json").read_text()))
    if story.model_dump(mode="json") != inputs["structure"]:
        raise ValueError("REVIEWED_STRUCTURE_CHANGED")
    validate_fixture(inputs["fixture"], inputs["spans"], story)
    spans = [SourceSpan.model_validate(s) for s in inputs["spans"]]
    state = AgentState.model_validate(inputs["state"])
    args = {"state": state, "structure_artifact_id": inputs["structure_artifact_id"], "target_format": "short_drama"}
    if build_multi_scene_plan(story, spans, state=state, structure_artifact_id=args["structure_artifact_id"]).status != "READY":
        raise ValueError("GENERATION_NOT_READY")
    ledger = ROOT / report["budget"]["active_ledger"]
    ledger_hash = hashlib.sha256(ledger.read_bytes()).hexdigest()
    prior_analysis = json.loads((ROOT / "notes/reviews/A_BORROWED_REVIEWED_CONTINUATION_2026-11-16.json").read_text())
    if ledger_hash != prior_analysis["frozen_sha256"]["currency.sqlite"]:
        raise ValueError("PRIOR_LEDGER_CHANGED")
    before = LimitedBudget(ledger).status()
    if before["accounted_cny"] != 4.1568 or before["new_attempts"] != 141:
        raise ValueError("LATEST_BALANCE_REQUIRED")
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("MODEL_KEY_REQUIRED")
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    shutil.copy2(ledger, OUTPUT / "currency.sqlite")
    hashes = implementation()
    for p in [Path(__file__), ROOT / "scripts/prepare_borrowed_generation.py",
              ROOT / "scripts/check_last_ferry.py", ROOT / "scripts/audit_narrative_coverage.py"]:
        hashes[str(p.relative_to(ROOT))] = hashlib.sha256(p.read_bytes()).hexdigest()
    write(OUTPUT / "plan.json", {"implementation": hashes, "preflight_hashes": report["frozen_sha256"],
        "starting_budget": before, "max_new_requests": 8, "total_limit_cny": 10,
        "scope": "One previously seen story, explicit reviewed structure, literal coverage and event order only",
        "method": "experimental-design: fixed sequential regression, scenes not independent samples, no causal comparison",
        "stop": "First runtime/coverage/event failure before next paid scene; no retries",
        "acceptance": inputs["fixture"]["acceptance"], "published": False})
    write(OUTPUT / "inputs.json", inputs)
    budget = LimitedBudget(OUTPUT / "currency.sqlite")
    provider = RecordedProvider(CapacityProvider(budget, key), OUTPUT, "borrowed")
    receipt = {"status": "INCOMPLETE", "published": False, "human_signoff": False}
    write(OUTPUT / "started.json", receipt)
    paths, prefix_scenes, covered = [], [], set()

    async def save_scene(candidate):
        path = OUTPUT / f"scene-{len(paths) + 1:02d}.json"
        raw = candidate.model_dump(mode="json")
        write(path, raw)
        paths.append(path)
        scene = next(s for s in story.scenes if s.id == candidate.scene_id)
        prefix_scenes.extend(raw["screenplay"]["scenes"])
        covered.update(scene.source_span_ids)
        check = scene_checks(inputs, scene, raw, prefix_scenes, covered)
        write(OUTPUT / f"audit-{len(paths):02d}.json", check)
        print(json.dumps({"scene": len(paths), "audit": check["status"], "budget": budget.status()}), flush=True)
        if check["status"] != "PASS_LITERAL_ONLY":
            raise ValueError("CONTENT_REVIEW_BEFORE_NEXT_SCENE")

    try:
        result = await execute_multi_scene(provider, story, spans, save_scene=save_scene, **args)
        raw = TypeAdapter(MultiSceneResult).dump_python(result, mode="json")
        write(OUTPUT / "result.json", raw)
        receipt.update(status=result.outcome, error_code=result.error_code, failed_scene_id=result.failed_scene_id)
        if result.candidate:
            restored = await execute_multi_scene(NoModel(), story, spans, resume_candidates=tuple(
                SingleSceneCandidate.model_validate_json(p.read_text()) for p in paths), **args)
            if restored.candidate != result.candidate or restored.logical_calls != 0:
                raise ValueError("ZERO_CALL_RESTORE_MISMATCH")
            receipt["zero_call_restore"] = True
            receipt["events"] = event_audit(inputs["fixture"], spans, raw["candidate"])
            receipt["coverage"] = audit(inputs["spans"], inputs["structure"], raw,
                excluded_span_ids=[spans[i].id for i in inputs["fixture"]["excluded_heading_indices"]])
            receipt["status"] = ("PASS_LITERAL_ONLY_REQUIRES_SEMANTIC_INSPECTION"
                if receipt["events"]["status"] == "PASS_LITERAL_EVENTS_ONLY"
                and receipt["coverage"]["status"] == "PASS_LITERAL_COVERAGE_ONLY" else "REVIEW_REQUIRED")
    except Exception as exc:
        receipt.update(status="STOPPED", reason=str(exc) if isinstance(exc, ValueError) else type(exc).__name__)
        raise
    finally:
        await provider.close()
        receipt["saved_scenes"] = len(paths)
        receipt["provider_calls"] = [{k: v for k, v in asdict(r).items() if k != "cost"} for r in provider.logger.records]
        receipt["budget"] = budget.status()
        receipt["new_accounted_cny"] = round(budget.status()["accounted_cny"] - before["accounted_cny"], 6)
        receipt["predecessors_unchanged"] = hashlib.sha256(ledger.read_bytes()).hexdigest() == ledger_hash and all(
            hashlib.sha256((prior / n).read_bytes()).hexdigest() == h for n, h in report["frozen_sha256"].items())
        write(OUTPUT / "receipt.json", receipt)
    print(json.dumps({k: v for k, v in receipt.items() if k not in {"provider_calls", "events", "coverage"}}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    if parser.parse_args().execute:
        asyncio.run(run())
    else:
        print("DRY_RUN_NO_WRITES_NO_CALLS")

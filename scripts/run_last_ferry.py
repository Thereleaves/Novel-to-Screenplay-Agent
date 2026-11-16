"""One-shot generation-only real-model regression, six HTTP requests maximum.

Uses the latest cumulative currency ledger. No analysis claim, retry after
failure, publication or renewed allowance. CLI defaults to no writes/no calls.
"""
from __future__ import annotations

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

from pydantic import TypeAdapter

from packages.agent.multi_scene_execution import MultiSceneResult, execute_multi_scene
from packages.agent.multi_scene_plan import build_multi_scene_plan
from packages.agent.single_scene_execution import SingleSceneCandidate
from scripts.audit_narrative_coverage import audit
from scripts.check_last_ferry import FIXTURE, ROOT, STRUCTURE_ID, event_audit, inputs
from scripts.run_capacity_200k import (
    CapacityProvider,
    RecordedProvider,
    SettledBudget,
    implementation,
)

OUTPUT = ROOT / "data/real_acceptance/last-ferry-v012-20261115-v2"
PREVIOUS_REPORT = ROOT / "notes/reviews/A_CAPACITY_200K_HEADING_RESULT_2026-11-15.json"


def write(path, value):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)


class LimitedBudget(SettledBudget):
    def reserve(self, **kwargs):
        # Single owning process, fresh fixed output path. The underlying ledger
        # additionally enforces the original 10 CNY cumulative monetary ceiling.
        if self.status()["new_attempts"] >= 123 + 6:
            raise ValueError("SIX_REQUEST_LIMIT")
        return super().reserve(**kwargs)


class NoModel:
    async def generate_json(self, **kwargs):
        raise AssertionError("REPLAY_MUST_NOT_CALL_MODEL")


async def run():
    fixture, spans, story, state = inputs()
    if build_multi_scene_plan(story, spans, state=state, structure_artifact_id=STRUCTURE_ID).status != "READY":
        raise ValueError("PREFLIGHT_REQUIRED")
    prior_report = json.loads(PREVIOUS_REPORT.read_text())
    prior = ROOT / prior_report["evidence_directory"]
    for name, expected in prior_report["frozen_sha256"].items():
        if hashlib.sha256((prior / name).read_bytes()).hexdigest() != expected:
            raise ValueError("PREVIOUS_EVIDENCE_CHANGED")
    budget_before = SettledBudget(prior / "currency-v2.sqlite").status()
    if budget_before["accounted_cny"] != 3.863318 or budget_before["new_attempts"] != 123:
        raise ValueError("LATEST_BALANCE_REQUIRED")
    failed = ROOT / "data/real_acceptance/last-ferry-v012-20261115"
    stopped = json.loads((failed / "receipt.json").read_text())
    if (stopped.get("reason") != "STALE_STRUCTURE" or stopped.get("provider_calls") != []
            or hashlib.sha256((failed / "currency.sqlite").read_bytes()).hexdigest()
            != prior_report["frozen_sha256"]["currency-v2.sqlite"]):
        raise ValueError("ONLY_ZERO_CALL_SETUP_FAILURE_CAN_RESTART")
    if not os.environ.get("DEEPSEEK_API_KEY"):
        raise ValueError("MODEL_KEY_REQUIRED")
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    shutil.copy2(prior / "currency-v2.sqlite", OUTPUT / "currency.sqlite")
    hashes = implementation()
    for path in [FIXTURE, Path(__file__), ROOT / "scripts/check_last_ferry.py", ROOT / "scripts/audit_narrative_coverage.py"]:
        hashes[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    write(OUTPUT / "plan.json", {"version": "last-ferry-generation-v2-preflight", "implementation": hashes,
        "prior_zero_call_failure": str(failed.relative_to(ROOT)),
        "starting_budget": budget_before, "max_http_requests": 6, "cumulative_limit_cny": 10,
        "unit": "one authored story; scenes are not independent samples", "randomization": "Not applicable to a single sequential regression, no comparative effect claim",
        "scope": "Generation only, explicit A-engineering structure; no analysis quality or long-novel capacity claim",
        "stop": "First runtime failure or non-exact scene coverage; no automatic further attempts",
        "method": "experimental-design skill: criteria frozen before calls; one story, not three independent samples"})
    write(OUTPUT / "inputs.json", {"spans": [s.model_dump(mode="json") for s in spans],
        "structure": story.model_dump(mode="json"), "state": state.model_dump(mode="json"), "fixture": fixture})
    budget = LimitedBudget(OUTPUT / "currency.sqlite")
    provider = RecordedProvider(CapacityProvider(budget, os.environ["DEEPSEEK_API_KEY"]), OUTPUT, "last-ferry")
    receipt = {"status": "INCOMPLETE", "published": False, "human_signoff": False}
    write(OUTPUT / "started.json", receipt)
    scene_paths = []
    async def save_scene(candidate):
        path = OUTPUT / f"scene-{len(scene_paths)+1:02d}.json"
        write(path, candidate.model_dump(mode="json"))
        scene_paths.append(path)
        scene = next(s for s in story.scenes if s.id == candidate.scene_id)
        selected = [s.model_dump(mode="json") for s in spans if s.id in scene.source_span_ids]
        structure = {"dialogues": [d.model_dump(mode="json") for d in story.dialogues if d.scene_id == scene.id]}
        check = audit(selected, structure, {"outcome": "READY_CANDIDATE", "candidate": candidate.model_dump(mode="json")})
        write(OUTPUT / f"coverage-{len(scene_paths):02d}.json", check)
        if check["status"] != "PASS_LITERAL_COVERAGE_ONLY":
            raise ValueError("CONTENT_REVIEW_BEFORE_NEXT_SCENE")
    args = {"state": state, "structure_artifact_id": STRUCTURE_ID,
            "target_format": "short_drama"}
    try:
        result = await execute_multi_scene(provider, story, spans, save_scene=save_scene, **args)
        raw = TypeAdapter(MultiSceneResult).dump_python(result, mode="json")
        write(OUTPUT / "result.json", raw)
        receipt.update(status=result.outcome, logical_calls=result.logical_calls,
                       failed_scene_id=result.failed_scene_id, error_code=result.error_code)
        if result.candidate:
            saved = TypeAdapter(MultiSceneResult).validate_json((OUTPUT / "result.json").read_text())
            restored = await execute_multi_scene(NoModel(), story, spans,
                resume_candidates=tuple(SingleSceneCandidate.model_validate_json(p.read_text()) for p in scene_paths), **args)
            if restored.candidate != saved.candidate or restored.logical_calls != 0:
                raise ValueError("ZERO_CALL_READBACK_MISMATCH")
            receipt["zero_call_readback"] = True
            receipt["events"] = event_audit(fixture, spans, raw["candidate"])
            receipt["coverage"] = audit([s.model_dump(mode="json") for s in spans],
                story.model_dump(mode="json"), raw)
            receipt["status"] = ("PASS_FIXED_LITERAL_REGRESSION_NOT_SEMANTIC_APPROVAL"
                if receipt["events"]["status"] == "PASS_LITERAL_EVENTS_ONLY"
                and receipt["coverage"]["status"] == "PASS_LITERAL_COVERAGE_ONLY" else "REVIEW_REQUIRED")
    except Exception as exc:
        receipt.update(status="STOPPED", error_type=type(exc).__name__,
                       reason=str(exc) if isinstance(exc, ValueError) else "UNEXPECTED_ERROR")
        raise
    finally:
        await provider.close()
        receipt["provider_calls"] = [{k: v for k, v in asdict(r).items() if k != "cost"} for r in provider.logger.records]
        receipt["budget"] = budget.status()
        receipt["prior_ledger_unchanged"] = hashlib.sha256((prior / "currency-v2.sqlite").read_bytes()).hexdigest() == prior_report["frozen_sha256"]["currency-v2.sqlite"]
        write(OUTPUT / "receipt.json", receipt)
    print(json.dumps({k: v for k, v in receipt.items() if k not in {"provider_calls", "events", "coverage"}}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    if parser.parse_args().execute:
        asyncio.run(run())
    else:
        print("DRY_RUN_NO_WRITES_NO_CALLS")

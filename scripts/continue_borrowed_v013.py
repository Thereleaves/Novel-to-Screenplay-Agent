"""Resume a reviewed prefix, allowing only explicit pure-attribution omissions."""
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
from packages.domain import SourceSpan, StoryStructure
from packages.prompts.screenplay_generate_v0_1 import PROMPT_VERSION
from scripts.retest_borrowed_recipient import ROOT, check_hashes
from scripts.review_pure_attribution import review
from scripts.run_capacity_200k import (
    CapacityProvider,
    RecordedProvider,
    SettledBudget,
    implementation,
)
from scripts.run_last_ferry import NoModel, write

PRIOR = ROOT / "data/real_acceptance/borrowed-v013-20261116"
OUTPUT = ROOT / "data/real_acceptance/borrowed-v013-reviewed-20261116"
HASHES = {
    "inputs.json": "c300a17928be54700087358162a466f2582f8a13471b53d4992d542af2d98b67",
    "plan.json": "2cf59834224f93736bfde1e8a28e245dc376feec65ba1ddf56af63e1fec56354",
    "receipt.json": "d860718e9b06b9c57de9830ebc0718a711c40352249d47088e910361d6929efb",
    "scene-01.json": "73352bcf0948f5d9d006395c0c03eb2259423be0616060e4ae2a9d6609b2c587",
    "audit-01.json": "b16383d5a65ed379142b7ce869ab3cd0c3b4d5d099158ba050696c90e9755b4a",
    "currency.sqlite": "0ca9f9711d4806ed7c0e2697a182864a9a54496edaa2e86aff50bdeb25c96ddf"}


class Budget(SettledBudget):
    def reserve(self, **kwargs):
        if self.status()["new_attempts"] >= 152:
            raise ValueError("EIGHT_REQUEST_LIMIT")
        return super().reserve(**kwargs)


def prepare():
    check_hashes(PRIOR, HASHES)
    inputs = json.loads((PRIOR / "inputs.json").read_text())
    story = StoryStructure.model_validate(inputs["structure"])
    spans = [SourceSpan.model_validate(s) for s in inputs["spans"]]
    first = SingleSceneCandidate.model_validate_json((PRIOR / "scene-01.json").read_text())
    before = Budget(PRIOR / "currency.sqlite").status()
    if PROMPT_VERSION != "v0.1.13" or before["new_attempts"] != 144 or before["accounted_cny"] != 4.261674:
        raise ValueError("VERSION_OR_BALANCE_CHANGED")
    return inputs, story, spans, first, before


async def run():
    inputs, story, spans, first, before = prepare()
    saved = [first]
    prefix = first.screenplay.model_dump(mode="json")["scenes"]
    covered = set(story.scenes[0].source_span_ids)
    first_review = review(inputs, story.scenes[0], first.model_dump(mode="json"), prefix, covered)
    if first_review["status"] != "PASS_WITH_EXPLICIT_ATTRIBUTION_REVIEW":
        raise ValueError("PREFIX_REQUIRES_REVIEW")
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("MODEL_KEY_REQUIRED")
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    shutil.copy2(PRIOR / "currency.sqlite", OUTPUT / "currency.sqlite")
    hashes = implementation()
    for name in ("continue_borrowed_v013.py", "review_pure_attribution.py", "run_borrowed_generation.py",
                 "audit_narrative_coverage.py", "check_last_ferry.py", "retest_borrowed_recipient.py"):
        path = ROOT / "scripts" / name
        hashes[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    write(OUTPUT / "plan.json", {"implementation": hashes, "prior_hashes": HASHES,
        "starting_budget": before, "max_new_requests": 8, "published": False,
        "method": "Fixed engineering continuation, explicit supplementary review; original literal oracle unchanged",
        "stop": "First runtime/event/coverage failure other than exactly proven canonical-speaker 说/回答 attribution omission",
        "limits": "No alias, pronoun, action, recipient, negation or wording waiver; no semantic approval; no automatic retry"})
    write(OUTPUT / "inputs.json", inputs)
    write(OUTPUT / "review-01.json", first_review)
    write(OUTPUT / "scene-01.json", first.model_dump(mode="json"))
    budget = Budget(OUTPUT / "currency.sqlite")
    provider = RecordedProvider(CapacityProvider(budget, key), OUTPUT, "continued")
    receipt = {"status": "INCOMPLETE", "published": False, "human_signoff": False}
    write(OUTPUT / "started.json", receipt)

    async def save(candidate):
        saved.append(candidate)
        raw = candidate.model_dump(mode="json")
        write(OUTPUT / f"scene-{len(saved):02d}.json", raw)
        scene = next(s for s in story.scenes if s.id == candidate.scene_id)
        prefix.extend(raw["screenplay"]["scenes"])
        covered.update(scene.source_span_ids)
        checked = review(inputs, scene, raw, prefix, covered)
        write(OUTPUT / f"review-{len(saved):02d}.json", checked)
        print(json.dumps({"scene": len(saved), "review": checked["status"]}), flush=True)
        if checked["status"] != "PASS_WITH_EXPLICIT_ATTRIBUTION_REVIEW":
            raise ValueError("CONTENT_REVIEW_BEFORE_NEXT_SCENE")

    args = {"state": AgentState.model_validate(inputs["state"]),
            "structure_artifact_id": inputs["structure_artifact_id"], "target_format": "short_drama"}
    try:
        result = await execute_multi_scene(provider, story, spans, resume_candidates=(first,), save_scene=save, **args)
        write(OUTPUT / "result.json", TypeAdapter(MultiSceneResult).dump_python(result, mode="json"))
        receipt.update(status=result.outcome, error_code=result.error_code)
        if result.candidate:
            restored = await execute_multi_scene(NoModel(), story, spans, resume_candidates=tuple(saved), **args)
            if restored.logical_calls != 0 or restored.candidate != result.candidate:
                raise ValueError("ZERO_CALL_RESTORE_MISMATCH")
            receipt.update(status="PASS_AFTER_EXPLICIT_ATTRIBUTION_REVIEW", zero_call_restore=True)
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
        check_hashes(PRIOR, HASHES)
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

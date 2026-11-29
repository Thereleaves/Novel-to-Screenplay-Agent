"""Isolated two-call literary paragraph comparison. Default is offline preflight."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path

from packages.agent.narrative_layer_review import narrative_context_fingerprint
from packages.agent.state import AgentState, RunLifecycleStatus
from packages.agent.vs1b import run_vs1b_one_scene
from packages.domain import Character, Phase, Scene, SourceSpan, StoryStructure
from scripts.run_capacity_200k import PRICING, SettledBudget, implementation
from scripts.run_last_ferry import write
from scripts.run_natural_10k import TrialProvider

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / "data/real_acceptance/natural-10k-guduzhe-live-20261126"
OUTPUT = ROOT / "data/real_acceptance/guduzhe-paragraph19-pair-20261126"
CARRY = 5395192


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs():
    path = PARENT / "result-step-1-analyze.json"
    if sha(path) != "16722df252185d0606d8a644d4b47ae191a96fc1052ac1b3e15eaaf0f318ac39":
        raise ValueError("SOURCE_EVIDENCE_CHANGED")
    snapshot = json.loads(path.read_text())["snapshot"]["candidate"]["structure_review_snapshot"]
    span = SourceSpan.model_validate(next(s for s in snapshot["source_spans"] if s["paragraph_index"] == 19))
    cast = [Character(id="char:pair:0001", canonical_name="叙述者"),
            Character(id="char:pair:0002", canonical_name="魏连殳", aliases=["连殳"])]
    scene = Scene(id="scene:pair:0001", chapter_id="chapter:pair:0001", source_span_ids=[span.id],
        cast_ids=[c.id for c in cast], summary="相识背景与客厅相对沉默", location="客厅",
        time_of_day="UNKNOWN", confidence=0.9)
    story = StoryStructure(characters=cast, scenes=[scene], dialogues=[])
    cut = span.normalized_text.index("两间连通的客厅")
    review = {"context_fingerprint": narrative_context_fingerprint(scene, [span]), "reviewer": "AGENT",
        "reason": "第19段相识/访问背景与客厅现场分层；非全篇分析验收。", "paragraphs": [
            {"span_id": span.id, "fragments": [
                {"start": start, "end": end, "quote": span.normalized_text[start:end], "layer": layer}
                for start, end, layer in [(0, cut, "BACKGROUND"),
                    (cut, len(span.normalized_text), "CURRENT_EVENT")]]}]}
    state = AgentState(project_id="pair", run_id="run:pair:19", source_artifact_id="source:pair:19",
        phase=Phase.ADAPT, lifecycle_status=RunLifecycleStatus.RUNNING)
    return story, [span], state, review


class PairBudget(SettledBudget):
    def reserve(self, *, model, messages, response_format):
        if model != PRICING["model"]:
            raise ValueError("UNPRICED_MODEL")
        payload = json.dumps({"messages": messages, "response_format": response_format}, ensure_ascii=False)
        if len(payload) > 40000:
            raise ValueError("INPUT_ENVELOPE_EXCEEDED")
        bound = 2 * len(payload.encode()) + 4096
        amount = bound * 2 + 8192 * 8
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            carry, config = db.execute("SELECT carry,config FROM budget WHERE id=1").fetchone()
            used, count, pending = db.execute("SELECT coalesce(sum(charged),0),count(*),"
                "coalesce(sum(CASE WHEN settled=0 THEN 1 ELSE 0 END),0) FROM calls").fetchone()
            if carry != CARRY or config != json.dumps(PRICING, sort_keys=True):
                raise ValueError("LEDGER_CHANGED")
            if pending or count >= 2 or used + amount > 400000 or carry + used + amount > 7348624:
                raise ValueError("PAIR_BUDGET_STOP")
            return db.execute("INSERT INTO calls(reserved,charged,input_bound) VALUES(?,?,?)",
                (amount, amount, bound)).lastrowid


class OneCall:
    def __init__(self, provider):
        self.provider, self.calls = provider, 0

    async def generate_json(self, **kwargs):
        if self.calls:
            raise ValueError("PAIR_REPAIR_DISABLED")
        self.calls += 1
        return await self.provider.generate_json(**kwargs)


async def execute(live=False):
    story, spans, state, review = inputs()
    if sha(PARENT / "budget.sqlite") != "40b8443fe556f8cac1c8635587755211b05b02c8fbc1cff44fe1237d61d9f1e3":
        raise ValueError("PARENT_LEDGER_CHANGED")
    prior = SettledBudget(PARENT / "budget.sqlite").status()
    if prior["accounted_cny"] != CARRY / 1000000 or prior["settled_attempts"] != prior["new_attempts"]:
        raise ValueError("UNSETTLED_PARENT")
    plan = {"max_requests": 2, "max_new_cny": 0.4, "carry_micro_cny": CARRY,
        "original_round_ceiling_micro_cny": 7348624, "cumulative_ceiling_cny": 10,
        "pricing": PRICING, "pricing_checked": "2026-11-26",
        "implementation": implementation(), "runner_sha256": sha(Path(__file__)),
        "source": [s.model_dump(mode="json") for s in spans], "structure": story.model_dump(mode="json"),
        "review": review, "publication_allowed": False,
        "scope": "One generation per arm; hand-prepared structure, not end-to-end analysis or statistical evidence",
        "authorization": "User agreed to bounded small-sample real comparison; within original allowance",
        "stop": "First execution error or unsettled request; no retries; parent STOP stays unchanged"}
    if not live:
        print(json.dumps({"status": "PREFLIGHT_NO_CALLS", "chars": len(spans[0].normalized_text),
            "max_requests": 2, "max_new_cny": 0.4, "carry_cny": CARRY / 1000000}))
        return
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("API_KEY_MISSING")
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    write(OUTPUT / "plan.json", plan)
    budget = PairBudget(OUTPUT / "budget.sqlite")
    budget.create(CARRY)
    provider = TrialProvider(budget, key)
    try:
        for name, annotation in [("baseline", None), ("annotated", review)]:
            write(OUTPUT / f"started-{name}.json", {"arm": name})
            result = await run_vs1b_one_scene(OneCall(provider), story, spans, scene_id=story.scenes[0].id,
                state=state, target_format="话剧", narrative_review=annotation)
            write(OUTPUT / f"result-{name}.json", result.model_dump(mode="json"))
            if result.task_status != "SUCCEEDED":
                raise ValueError("ARM_NOT_SUCCEEDED")
            status = budget.status()
            if status["new_attempts"] != status["settled_attempts"]:
                raise ValueError("UNSETTLED_REQUEST_STOP")
        write(OUTPUT / "receipt.json", {"status": "GENERATED_NEEDS_CONTENT_COMPARISON", "budget": budget.status()})
        print(json.dumps({"status": "GENERATED_NEEDS_CONTENT_COMPARISON", "budget": budget.status()}))
    except BaseException as exc:  # noqa: BLE001 -- Persist stop on cancellation without sensitive payloads.
        write(OUTPUT / "STOP.json", {"error_type": type(exc).__name__, "code": getattr(exc, "code", None),
            "budget": budget.status()})
        print(json.dumps({"status": "STOPPED", "error_type": type(exc).__name__, "budget": budget.status()}))
    finally:
        await provider.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    asyncio.run(execute(parser.parse_args().live))

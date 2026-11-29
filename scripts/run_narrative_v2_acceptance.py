"""One bounded successor request; defaults to offline preflight, never resumes old STOP."""
import argparse
import asyncio
import json
import os
from pathlib import Path

from scripts.run_capacity_200k import PRICING, SettledBudget, implementation
from scripts.run_last_ferry import write
from scripts.run_narrative_pair import OneCall, inputs, sha
from scripts.run_natural_10k import TrialProvider

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / "data/real_acceptance/guduzhe-paragraph19-pair-20261126"
OUTPUT = ROOT / "data/real_acceptance/guduzhe-presentation-v2-20261129"
CARRY = 5420254


class Budget(SettledBudget):
    def reserve(self, *, model, messages, response_format):
        if model != PRICING["model"]:
            raise ValueError("UNPRICED_MODEL")
        payload = json.dumps({"messages": messages, "response_format": response_format}, ensure_ascii=False)
        bound = 2 * len(payload.encode()) + 4096
        amount = bound * 2 + 8192 * 8
        if len(payload) > 40000 or amount > 250000:
            raise ValueError("ONE_CALL_ENVELOPE_EXCEEDED")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            carry, config = db.execute("SELECT carry,config FROM budget WHERE id=1").fetchone()
            if carry != CARRY or config != json.dumps(PRICING, sort_keys=True):
                raise ValueError("LEDGER_CHANGED")
            if db.execute("SELECT count(*) FROM calls").fetchone()[0] or carry + amount > 7348624:
                raise ValueError("BUDGET_STOP")
            return db.execute("INSERT INTO calls(reserved,charged,input_bound) VALUES(?,?,?)",
                (amount, amount, bound)).lastrowid


async def execute(live=False):
    from packages.agent.vs1b import run_vs1b_one_scene

    story, spans, state, review = inputs()
    review["presentation"] = "LABELED_PROSE_V1"
    if sha(PARENT / "budget.sqlite") != "ac7b71bd8cf6535969a3dce2dbb6c20ae3eafded3820be9d2ef3d90ebac5ac52":
        raise ValueError("PARENT_CHANGED")
    if not live:
        print(json.dumps({"status": "PREFLIGHT_NO_CALLS", "max_calls": 1, "max_new_cny": 0.25,
            "carry_cny": CARRY / 1000000}))
        return
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("API_KEY_MISSING")
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    write(OUTPUT / "plan.json", {"implementation": implementation(), "runner_sha256": sha(Path(__file__)),
        "pricing": PRICING, "pricing_checked": "2026-11-29", "carry_micro_cny": CARRY,
        "max_calls": 1, "max_new_cny": 0.25, "original_round_ceiling_micro_cny": 7348624,
        "source": [s.model_dump(mode="json") for s in spans], "review": review,
        "structure": story.model_dump(mode="json"), "publication_allowed": False,
        "authorization": "Continue through final acceptance; bounded within existing allowance",
        "stop": "No retries or repairs; one request only; old STOP unchanged"})
    budget = Budget(OUTPUT / "budget.sqlite")
    budget.create(CARRY)
    provider = TrialProvider(budget, key)
    try:
        result = await run_vs1b_one_scene(OneCall(provider), story, spans, scene_id=story.scenes[0].id,
            state=state, target_format="话剧", narrative_review=review)
        write(OUTPUT / "result.json", result.model_dump(mode="json"))
        write(OUTPUT / "receipt.json", {"status": result.task_status, "budget": budget.status(),
            "content_review_required": True})
        print(json.dumps({"status": result.task_status, "budget": budget.status()}))
    except BaseException as exc:  # noqa: BLE001 -- Preserve safe stop evidence on cancellation too.
        write(OUTPUT / "STOP.json", {"error_type": type(exc).__name__, "code": getattr(exc, "code", None),
            "budget": budget.status()})
        print(json.dumps({"status": "STOPPED", "code": getattr(exc, "code", None), "budget": budget.status()}))
    finally:
        await provider.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    asyncio.run(execute(parser.parse_args().live))

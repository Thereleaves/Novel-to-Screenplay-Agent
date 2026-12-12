"""One explicit live step; fixed Flash profile and a conservative 10 CNY ledger.

No automatic review/acceptance/retry, and no refund for failed or uncertain calls.
Reservations are a conservative token-cost envelope, not a provider invoice.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import sqlite3
import sys
from dataclasses import asdict
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent.chapter_runtime import ChapterRuntime
from packages.infra.llm import DeepSeekProvider
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_capacity_200k import PROJECT, RUN, manifest, prepare, source_text
from scripts.check_segmented_chapter import RecordedProvider

ROOT = Path(__file__).resolve().parents[1]
PRICING = {"model": "deepseek-flash", "input_cny_per_million": 2,
           "output_cny_per_million": 8, "limit_micro_cny": 10000000,
           "max_output_tokens": 8192, "thinking": "disabled",
           "source": "https://api-docs.deepseek.com/zh-cn/quick_start/pricing/",
           "checked": "2026-11-15", "refunds": False}


class CurrencyBudget:
    def __init__(self, path: Path):
        self.path = path.resolve()

    def create(self):
        self.path.touch(mode=0o600, exist_ok=False)
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE budget (id INTEGER PRIMARY KEY CHECK(id=1), config TEXT, used INTEGER)")
            db.execute("INSERT INTO budget VALUES(1,?,0)", (json.dumps(PRICING, sort_keys=True),))
            db.execute("CREATE TABLE calls (id INTEGER PRIMARY KEY, reserved INTEGER NOT NULL)")

    def connect(self):
        # Missing ledger must never be silently recreated on restart.
        return sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True)

    def reserve(self, *, model, messages, response_format):
        if model != PRICING["model"]:
            raise ValueError("UNPRICED_MODEL")
        payload = json.dumps({"messages": messages, "response_format": response_format}, ensure_ascii=False)
        if len(payload) > 40000:
            raise ValueError("INPUT_ENVELOPE_EXCEEDED")
        # Two UTF-8 bytes per worst-case token allowance plus 4096 framing tokens;
        # no cache discounts, off-peak discounts or expected-short-output assumptions.
        input_tokens = 2 * len(payload.encode()) + 4096
        reserve = input_tokens * 2 + PRICING["max_output_tokens"] * 8
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT config,used FROM budget WHERE id=1").fetchone()
            total = db.execute("SELECT coalesce(sum(reserved),0) FROM calls").fetchone()[0]
            if row is None or row[0] != json.dumps(PRICING, sort_keys=True) or row[1] != total:
                raise ValueError("CURRENCY_LEDGER_CHANGED")
            if total + reserve > PRICING["limit_micro_cny"]:
                raise ValueError("CURRENCY_BUDGET_EXHAUSTED")
            db.execute("INSERT INTO calls(reserved) VALUES(?)", (reserve,))
            db.execute("UPDATE budget SET used=used+? WHERE id=1", (reserve,))

    def status(self):
        with self.connect() as db:
            used = db.execute("SELECT used FROM budget WHERE id=1").fetchone()[0]
            count = db.execute("SELECT count(*) FROM calls").fetchone()[0]
        return {"reserved_cny": used / 1000000, "limit_cny": 10, "attempts_reserved": count,
                "actual_invoice_verified": False}


class CapacityProvider(DeepSeekProvider):
    def __init__(self, budget, api_key):
        super().__init__(api_key=api_key, base_url="https://api.deepseek.com",
            fast_model="deepseek-flash", quality_model="deepseek-flash",
            max_retries=0, max_output_tokens=8192, thinking={"type": "disabled"}, timeout_seconds=120)
        self.budget = budget

    async def _request_completion(self, *, model, messages, response_format):
        reservation = self.budget.reserve(model=model, messages=messages, response_format=response_format)
        result = await super()._request_completion(model=model, messages=messages, response_format=response_format)
        if isinstance(self.budget, SettledBudget):
            self.budget.settle(reservation, result.prompt_tokens, result.completion_tokens)
        return result

    async def close(self):
        await self._client.close()


def implementation():
    paths = sorted({*ROOT.glob("packages/**/*.py"), ROOT / "scripts/check_capacity_200k.py",
                    ROOT / "scripts/run_capacity_200k.py", ROOT / "scripts/check_segmented_chapter.py",
                    ROOT / "scripts/check_capacity_200k_oracle.py"})
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


class SettledBudget:
    """Append-only reservations with one-time settlement from validated usage.

    Prior v1 reservations remain charged in full. Unknown usage and failures keep
    their full reservation. SQLite serializes reserve/settle across processes.
    """
    def __init__(self, path: Path, *, max_attempts: int | None = None, limit_micro_cny: int = 10_000_000):
        if type(limit_micro_cny) is not int or limit_micro_cny <= 0:
            raise ValueError("INVALID_BUDGET_LIMIT")
        self.limit_micro_cny = limit_micro_cny
        if max_attempts is not None and (type(max_attempts) is not int or max_attempts < 1):
            raise ValueError("INVALID_ATTEMPT_LIMIT")
        self.path = path.resolve()
        self.max_attempts = max_attempts

    def connect(self):
        return sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True)

    def create(self, carry_micro_cny: int):
        if type(carry_micro_cny) is not int or not 0 <= carry_micro_cny <= self.limit_micro_cny:
            raise ValueError("INVALID_CARRY")
        self.path.touch(mode=0o600, exist_ok=False)
        with self.connect() as db:
            db.execute("CREATE TABLE budget (id INTEGER PRIMARY KEY CHECK(id=1), carry INTEGER, config TEXT)")
            db.execute("INSERT INTO budget VALUES(1,?,?)", (carry_micro_cny, json.dumps(PRICING, sort_keys=True)))
            db.execute("CREATE TABLE calls (id INTEGER PRIMARY KEY, reserved INTEGER, charged INTEGER, "
                       "input_bound INTEGER, settled INTEGER DEFAULT 0)")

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
            if config != json.dumps(PRICING, sort_keys=True):
                raise ValueError("CURRENCY_LEDGER_CHANGED")
            if (self.max_attempts is not None
                    and db.execute("SELECT count(*) FROM calls").fetchone()[0] >= self.max_attempts):
                raise ValueError("REQUEST_LIMIT_REACHED")
            used = db.execute("SELECT coalesce(sum(charged),0) FROM calls").fetchone()[0]
            if carry + used + amount > self.limit_micro_cny:
                raise ValueError("CURRENCY_BUDGET_EXHAUSTED")
            return db.execute("INSERT INTO calls(reserved,charged,input_bound) VALUES(?,?,?)",
                              (amount, amount, bound)).lastrowid

    def settle(self, reservation, prompt_tokens, completion_tokens):
        # A missing usage object is represented as zeros by the provider. Never
        # release reservations on missing, malformed or out-of-envelope usage.
        if (type(prompt_tokens) is not int or type(completion_tokens) is not int
                or prompt_tokens <= 0 or completion_tokens <= 0):
            return
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT input_bound,settled FROM calls WHERE id=?", (reservation,)).fetchone()
            if row is None or row[1]:
                raise ValueError("INVALID_SETTLEMENT")
            if prompt_tokens > row[0] or completion_tokens > 8192:
                raise ValueError("USAGE_EXCEEDS_RESERVED_ENVELOPE")
            db.execute("UPDATE calls SET charged=?,settled=1 WHERE id=?",
                       (prompt_tokens * 2 + completion_tokens * 8, reservation))

    def status(self):
        with self.connect() as db:
            carry = db.execute("SELECT carry FROM budget WHERE id=1").fetchone()[0]
            used, attempts, settled = db.execute(
                "SELECT coalesce(sum(charged),0),count(*),coalesce(sum(settled),0) FROM calls").fetchone()
        return {"accounted_cny": (carry + used) / 1000000, "prior_reserved_cny": carry / 1000000,
                "new_attempts": attempts, "settled_attempts": settled, "limit_cny": self.limit_micro_cny / 1000000,
                "actual_invoice_verified": False}


async def step(directory: Path, action: str, request_id: str, arguments: dict):
    if directory.resolve().parent != (ROOT / "data/real_acceptance").resolve():
        raise ValueError("ISOLATED_DIRECTORY_REQUIRED")
    budget = CurrencyBudget(directory / "currency.sqlite")
    if action == "init":
        result = prepare(directory)
        budget.create()
        (directory / "live-plan.json").write_text(json.dumps({"pricing": PRICING,
            "implementation_sha256": implementation()}, indent=2), encoding="utf-8")
        return result
    if (json.loads((directory / "manifest.json").read_text()) != manifest()
            or (directory / "source.txt").read_text("utf-8") != source_text()):
        raise ValueError("FROZEN_EXPERIMENT_CHANGED")
    original_plan = directory / "live-plan.json"
    amended_plan = directory / "live-plan-v2.json"
    if action == "amend-budget":
        # Explicit one-time migration, preserving old ledger, plan and receipts.
        prior = budget.status()
        carry = round(prior["reserved_cny"] * 1000000)
        successor = SettledBudget(directory / "currency-v2.sqlite")
        successor.create(carry)
        amendment = {"prior_plan_sha256": hashlib.sha256(original_plan.read_bytes()).hexdigest(),
            "prior_ledger_sha256": hashlib.sha256(budget.path.read_bytes()).hexdigest(),
            "carry_micro_cny": carry, "pricing": PRICING,
            "settlement": "validated successful usage at peak price; unknown attempts never refunded",
            "implementation_sha256": implementation()}
        with amended_plan.open("x", encoding="utf-8") as handle:
            json.dump(amendment, handle, indent=2)
        return {"status": "BUDGET_AMENDED_NO_CALLS", "budget": successor.status()}
    if amended_plan.exists():
        amended = json.loads(amended_plan.read_text())
        if (amended["prior_plan_sha256"] != hashlib.sha256(original_plan.read_bytes()).hexdigest()
                or amended["prior_ledger_sha256"] != hashlib.sha256(budget.path.read_bytes()).hexdigest()
                or amended["implementation_sha256"] != implementation() or amended["pricing"] != PRICING):
            raise ValueError("FROZEN_AMENDMENT_CHANGED")
        budget = SettledBudget(directory / "currency-v2.sqlite")
        if round(budget.status()["prior_reserved_cny"] * 1000000) != amended["carry_micro_cny"]:
            raise ValueError("PRIOR_COST_CARRY_CHANGED")
    elif json.loads(original_plan.read_text()) != {"pricing": PRICING, "implementation_sha256": implementation()}:
        raise ValueError("FROZEN_IMPLEMENTATION_CHANGED")
    store = ChapterCheckpointStore(directory / "chapters.sqlite", read_only=True)
    session, revision = store.load(project_id=PROJECT, run_id=RUN,
                                  expected_source_sha256=manifest()["source_sha256"])
    if action == "inspect":
        return {"revision": revision, "snapshot": session.snapshot(), "budget": budget.status()}
    if (directory / "STOP.json").exists():
        raise ValueError("EXPERIMENT_STOPPED")
    for previous in directory.glob("step-*.json"):
        if json.loads(previous.read_text())["status"] != "SUCCEEDED":
            raise ValueError("EXPERIMENT_STOPPED_ON_PREVIOUS_FAILURE")
    if not re.fullmatch(r"[a-z0-9-]{1,60}", request_id) or arguments.get("retry"):
        raise ValueError("UNIQUE_REQUEST_NO_RETRY_REQUIRED")
    output = directory / f"step-{request_id}.json"
    # Reserve the evidence filename before work so a crash blocks silent replay.
    with output.open("x", encoding="utf-8") as handle:
        json.dump({"status": "INCOMPLETE", "action": action}, handle)
    provider = None
    receipt = {"status": "INCOMPLETE", "action": action, "arguments": arguments,
               "reviewer": "agent-engineering-review-not-human-signoff"}
    try:
        if action in {"analyze", "continue", "generate"}:
            key = os.environ.get("DEEPSEEK_API_KEY")
            if not key:
                raise ValueError("MODEL_KEY_REQUIRED")
            provider = RecordedProvider(CapacityProvider(budget, key), directory, request_id)
        result = await ChapterRuntime(ChapterCheckpointStore(store.path)).execute(
            project_id=PROJECT, run_id=RUN, source_sha256=manifest()["source_sha256"],
            expected_revision=revision, request_id=request_id, action=action,
            arguments=arguments, provider=provider)
        saved, current = store.load(project_id=PROJECT, run_id=RUN,
                                   expected_source_sha256=manifest()["source_sha256"])
        if current != result["revision"] or saved.snapshot() != result["snapshot"]:
            raise ValueError("READBACK_MISMATCH")
        receipt.update(status=result["status"], result=result)
    finally:
        receipt["provider_calls"] = []
        if provider:
            await provider.close()
            for record in provider.logger.records:
                entry = asdict(record)
                entry.pop("cost", None)
                receipt["provider_calls"].append(entry)
        receipt["budget"] = budget.status()
        output.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"status": receipt["status"], "budget": receipt["budget"],
            "revision": receipt.get("result", {}).get("revision")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--action", choices=["init", "amend-budget", "inspect", "analyze", "continue", "accept",
        "review_structure", "review_dialogue", "review_scene_metadata", "generate"], default="inspect")
    parser.add_argument("--request-id", default="")
    parser.add_argument("--arguments", default="{}")
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps({"status": "DRY_RUN_NO_WRITES_NO_CALLS", "pricing": PRICING}))
        return
    print(json.dumps(asyncio.run(step(args.directory, args.action, args.request_id,
                                      json.loads(args.arguments))), ensure_ascii=False))


if __name__ == "__main__":
    main()

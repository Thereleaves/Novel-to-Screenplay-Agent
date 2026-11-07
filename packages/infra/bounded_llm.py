"""Opt-in real-model experiments with durable, pre-request reservations.

Reservations count attempted HTTP calls, including repair, timeout and failure.
They are deliberately not refunded: an interrupted request may still be billed.
This is a request/output budget, not a currency-cost guarantee.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from packages.infra.llm import DeepSeekProvider


class RequestBudget:
    def __init__(self, path: Path, *, max_requests: int, max_input_chars: int,
                 max_output_tokens: int):
        values = (max_requests, max_input_chars, max_output_tokens)
        if any(type(v) is not int or v <= 0 for v in values):
            raise ValueError("POSITIVE_INTEGER_BUDGET_REQUIRED")
        self.path = path
        self.max_input_chars = max_input_chars
        self.max_output_tokens = max_output_tokens
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS request_budget "
                       "(id INTEGER PRIMARY KEY CHECK(id=1), requests INTEGER, "
                       "input_chars INTEGER, output_tokens INTEGER, used INTEGER)")
            db.execute("INSERT OR IGNORE INTO request_budget VALUES (1,?,?,?,0)", values)
            row = db.execute("SELECT requests,input_chars,output_tokens FROM request_budget").fetchone()
            if row != values:
                raise ValueError("BUDGET_CONFIGURATION_MISMATCH")

    def reserve(self, messages: list[dict[str, str]]) -> None:
        if sum(len(value) for message in messages for value in message.values()) > self.max_input_chars:
            raise ValueError("MODEL_INPUT_BUDGET_EXCEEDED")
        with sqlite3.connect(self.path) as db:
            db.execute("BEGIN IMMEDIATE")
            changed = db.execute("UPDATE request_budget SET used=used+1 "
                                 "WHERE id=1 AND used < requests").rowcount
            if changed != 1:
                raise ValueError("MODEL_REQUEST_BUDGET_EXHAUSTED")

    def status(self) -> dict:
        with sqlite3.connect(self.path) as db:
            row = db.execute("SELECT requests,used,input_chars,output_tokens "
                             "FROM request_budget WHERE id=1").fetchone()
        return dict(zip(("max_requests", "reserved_requests", "max_input_chars",
                         "max_output_tokens"), row, strict=True))


class BoundedDeepSeekProvider(DeepSeekProvider):
    def __init__(self, *, budget: RequestBudget, cumulative_budget: RequestBudget | None = None, **kwargs):
        if "max_retries" in kwargs or "max_output_tokens" in kwargs:
            raise ValueError("BUDGET_OWNS_TRANSPORT_LIMITS")
        super().__init__(max_retries=0, max_output_tokens=budget.max_output_tokens, **kwargs)
        self.budget = budget
        self.cumulative_budget = cumulative_budget

    async def _request_completion(self, *, model, messages, response_format):
        # Reserve the cumulative allowance first. A later rejection may consume a
        # reservation without HTTP, but can never allow an uncounted paid request.
        if self.cumulative_budget is not None:
            self.cumulative_budget.reserve(messages)
        self.budget.reserve(messages)
        return await super()._request_completion(model=model, messages=messages,
                                                 response_format=response_format)

    async def close(self):
        await self._client.close()

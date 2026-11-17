import sqlite3
from types import SimpleNamespace

import pytest

from scripts.run_capacity_200k import (
    CapacityProvider,
    CurrencyBudget,
    DeepSeekProvider,
    SettledBudget,
)


def test_budget_reserves_before_calls_and_survives_reopen(tmp_path):
    budget = CurrencyBudget(tmp_path / "budget.sqlite")
    budget.create()
    message = [{"role": "user", "content": "测试"}]
    budget.reserve(model="deepseek-flash", messages=message, response_format=None)
    before = budget.status()
    assert 0 < before["reserved_cny"] < 10 and before["attempts_reserved"] == 1
    assert CurrencyBudget(budget.path).status() == before
    with pytest.raises(FileExistsError):
        budget.create()
    with pytest.raises(ValueError, match="UNPRICED"):
        budget.reserve(model="deepseek-chat", messages=message, response_format=None)
    assert budget.status() == before


def test_budget_never_exceeds_ten_even_after_failed_reservations(tmp_path):
    budget = CurrencyBudget(tmp_path / "budget.sqlite")
    budget.create()
    args = {"model": "deepseek-flash", "messages": [{"role": "user", "content": "文" * 20000}],
            "response_format": None}
    for _ in range(200):
        try:
            budget.reserve(**args)
        except ValueError as exc:
            assert str(exc) == "CURRENCY_BUDGET_EXHAUSTED"
            break
    else:
        pytest.fail("budget did not stop")
    before = budget.status()
    assert 0 < before["reserved_cny"] <= 10
    with pytest.raises(ValueError, match="EXHAUSTED"):
        CurrencyBudget(budget.path).reserve(**args)
    assert budget.status() == before


def test_missing_corrupt_or_oversized_budget_fails_closed(tmp_path):
    budget = CurrencyBudget(tmp_path / "budget.sqlite")
    args = {"model": "deepseek-flash", "messages": [], "response_format": None}
    with pytest.raises(sqlite3.OperationalError):
        budget.reserve(**args)
    assert not budget.path.exists()
    budget.create()
    with pytest.raises(ValueError, match="INPUT_ENVELOPE"):
        budget.reserve(**{**args, "messages": [{"content": "文" * 40001}]})
    assert budget.status()["attempts_reserved"] == 0
    with sqlite3.connect(budget.path) as db:
        db.execute("UPDATE budget SET used=0,config='{}'")
    with pytest.raises(ValueError, match="LEDGER_CHANGED"):
        budget.reserve(**args)


def test_settlement_carries_prior_cost_and_never_releases_uncertain_usage(tmp_path):
    budget = SettledBudget(tmp_path / "settled.sqlite")
    budget.create(327868)
    args = {"model": "deepseek-flash", "messages": [], "response_format": None}
    first = budget.reserve(**args)
    initial = budget.status()
    budget.settle(first, 0, 0)
    assert budget.status() == initial
    budget.settle(first, 1000, 500)
    assert budget.status()["accounted_cny"] == (327868 + 2000 + 4000) / 1000000
    with pytest.raises(ValueError, match="INVALID_SETTLEMENT"):
        budget.settle(first, 1, 1)
    second = budget.reserve(**args)
    reserved = budget.status()
    with pytest.raises(ValueError, match="ENVELOPE"):
        budget.settle(second, 1000000, 1)
    assert budget.status() == reserved
    assert SettledBudget(budget.path).status() == reserved


def test_settled_budget_checks_full_reservation_not_expected_usage(tmp_path):
    budget = SettledBudget(tmp_path / "settled.sqlite")
    budget.create(9999999)
    with pytest.raises(ValueError, match="EXHAUSTED"):
        budget.reserve(model="deepseek-flash", messages=[], response_format=None)
    assert budget.status()["accounted_cny"] == 9.999999
    assert budget.status()["new_attempts"] == 0


def test_attempt_limit_is_atomic_across_reopened_connections(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    path = tmp_path / "currency.sqlite"
    SettledBudget(path).create(4379426)

    def attempt(_):
        try:
            return SettledBudget(path, max_attempts=2).reserve(
                model="deepseek-flash", messages=[], response_format=None)
        except ValueError as exc:
            assert str(exc) == "REQUEST_LIMIT_REACHED"
            return None

    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(attempt, range(8)))
    assert sum(result is not None for result in results) == 2
    assert SettledBudget(path).status()["new_attempts"] == 2
    assert SettledBudget(path).status()["accounted_cny"] > 4.379426
    assert attempt(None) is None


@pytest.mark.parametrize("limit", [True, 0, -1, 1.5])
def test_invalid_attempt_limit_never_creates_ledger(tmp_path, limit):
    path = tmp_path / "missing.sqlite"
    with pytest.raises(ValueError, match="INVALID_ATTEMPT_LIMIT"):
        SettledBudget(path, max_attempts=limit)
    assert not path.exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("fail", [False, True])
async def test_transport_is_reserved_before_call_and_failure_keeps_reservation(tmp_path, monkeypatch, fail):
    budget = SettledBudget(tmp_path / "settled.sqlite")
    budget.create(0)

    async def transport(self, **kwargs):
        assert budget.status()["new_attempts"] == 1
        assert budget.status()["accounted_cny"] > 0
        if fail:
            raise TimeoutError("test-only")
        return SimpleNamespace(prompt_tokens=1000, completion_tokens=500)

    monkeypatch.setattr(DeepSeekProvider, "_request_completion", transport)
    provider = CapacityProvider(budget, "test-only-key")
    try:
        args = {"model": "deepseek-flash", "messages": [], "response_format": None}
        if fail:
            with pytest.raises(TimeoutError):
                await provider._request_completion(**args)
            assert budget.status()["settled_attempts"] == 0
            assert budget.status()["accounted_cny"] > 0.006
        else:
            await provider._request_completion(**args)
            assert budget.status()["accounted_cny"] == 0.006
            assert budget.status()["settled_attempts"] == 1
    finally:
        await provider.close()

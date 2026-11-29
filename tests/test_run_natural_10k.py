import sqlite3

import pytest

from scripts.run_natural_10k import CARRY, TrialBudget, TrialProvider


def reserve(budget):
    return budget.reserve(model='deepseek-flash', messages=[], response_format=None)


def test_40_request_limit_and_pending_stop(tmp_path):
    budget = TrialBudget(tmp_path / 'budget.sqlite')
    budget.create(CARRY)
    for _ in range(40):
        request = reserve(budget)
        with pytest.raises(ValueError, match='UNSETTLED_REQUEST_STOP'):
            reserve(budget)
        budget.settle(request, 1, 1)
    with pytest.raises(ValueError, match='REQUEST_LIMIT_REACHED'):
        reserve(budget)
    assert budget.status()['new_attempts'] == 40


def test_local_currency_limit_atomic_rejection(tmp_path):
    budget = TrialBudget(tmp_path / 'budget.sqlite')
    budget.create(CARRY)
    # Fixture simulates prior paid usage; production never rewrites settled rows.
    with sqlite3.connect(budget.path) as db:
        db.execute('INSERT INTO calls(reserved,charged,input_bound,settled) VALUES(1999999,1999999,1,1)')
    with pytest.raises(ValueError, match='CURRENCY_BUDGET_EXHAUSTED'):
        reserve(budget)
    assert budget.status()['new_attempts'] == 1


def test_changed_carry_cannot_reset_budget(tmp_path):
    budget = TrialBudget(tmp_path / 'budget.sqlite')
    budget.create(0)
    with pytest.raises(ValueError, match='CURRENCY_LEDGER_CHANGED'):
        reserve(budget)


async def test_json_repair_stopped_before_request():
    provider = object.__new__(TrialProvider)
    with pytest.raises(ValueError, match='AUTOMATIC_REPAIR_NOT_AUTHORIZED'):
        await provider._generate_text(repaired=True)

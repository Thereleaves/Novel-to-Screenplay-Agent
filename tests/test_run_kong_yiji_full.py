import pytest

from scripts.run_kong_yiji_full import CARRY, TrialBudget


def reserve(budget):
    return budget.reserve(model='deepseek-flash', messages=[], response_format={})


def test_eight_requests_and_no_unsettled_retry(tmp_path):
    budget = TrialBudget(tmp_path / 'budget.sqlite')
    budget.create(CARRY)
    reservation = reserve(budget)
    with pytest.raises(ValueError, match='UNSETTLED'):
        reserve(budget)
    budget.settle(reservation, 100, 100)
    for _ in range(7):
        budget.settle(reserve(budget), 100, 100)
    with pytest.raises(ValueError, match='REQUEST_LIMIT'):
        reserve(budget)
    assert budget.status()['new_attempts'] == 8


def test_half_yuan_reservation_ceiling(tmp_path):
    budget = TrialBudget(tmp_path / 'budget.sqlite')
    budget.create(CARRY)
    for _ in range(6):
        # A valid high-usage settlement leaves insufficient room for request seven.
        budget.settle(reserve(budget), 4096, 8192)
    with pytest.raises(ValueError, match='BUDGET_EXHAUSTED'):
        reserve(budget)
    assert budget.status()['new_attempts'] == 6


def test_wrong_carry_and_unpriced_model_fail_before_request(tmp_path):
    budget = TrialBudget(tmp_path / 'budget.sqlite')
    budget.create(CARRY - 1)
    with pytest.raises(ValueError, match='LEDGER_CHANGED'):
        reserve(budget)
    with pytest.raises(ValueError, match='UNPRICED'):
        budget.reserve(model='other', messages=[], response_format={})
    assert budget.status()['new_attempts'] == 0

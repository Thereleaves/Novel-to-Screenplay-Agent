import pytest

from scripts.run_narrative_v2_acceptance import CARRY, Budget


def test_budget_one_call_and_bound(tmp_path):
    budget = Budget(tmp_path / "budget.sqlite")
    budget.create(CARRY)
    with pytest.raises(ValueError, match="ENVELOPE"):
        budget.reserve(model="deepseek-flash", messages=[{"content": "汉" * 20000}], response_format={})
    assert budget.status()["new_attempts"] == 0
    reservation = budget.reserve(model="deepseek-flash", messages=[], response_format={})
    budget.settle(reservation, 100, 100)
    with pytest.raises(ValueError, match="BUDGET_STOP"):
        budget.reserve(model="deepseek-flash", messages=[], response_format={})

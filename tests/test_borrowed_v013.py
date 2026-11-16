import pytest

from scripts.run_borrowed_v013 import TrialBudget


def test_trial_cap_blocks_before_request(tmp_path, monkeypatch):
    budget = TrialBudget(tmp_path / "absent.sqlite")
    monkeypatch.setattr(budget, "status", lambda: {"new_attempts": 151})
    with pytest.raises(ValueError, match="EIGHT_REQUEST_LIMIT"):
        budget.reserve(model="deepseek-flash", messages=[], response_format=None)
    assert not budget.path.exists()


def test_total_budget_cannot_reset(tmp_path):
    budget = TrialBudget(tmp_path / "budget.sqlite")
    budget.create(9_999_999)
    with pytest.raises(ValueError, match="CURRENCY_BUDGET_EXHAUSTED"):
        budget.reserve(model="deepseek-flash", messages=[], response_format=None)

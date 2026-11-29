import pytest

from scripts.run_narrative_pair import CARRY, OneCall, PairBudget


def reserve(budget):
    return budget.reserve(model="deepseek-flash", messages=[], response_format={})


def test_two_request_cap_and_unsettled_stop(tmp_path):
    budget = PairBudget(tmp_path / "budget.sqlite")
    budget.create(CARRY)
    first = reserve(budget)
    with pytest.raises(ValueError, match="PAIR_BUDGET_STOP"):
        reserve(budget)
    budget.settle(first, 100, 100)
    second = reserve(budget)
    budget.settle(second, 100, 100)
    with pytest.raises(ValueError, match="PAIR_BUDGET_STOP"):
        reserve(budget)
    assert budget.status()["new_attempts"] == 2


def test_cost_cap_rejects_before_reserving(tmp_path):
    budget = PairBudget(tmp_path / "budget.sqlite")
    budget.create(CARRY)
    with pytest.raises(ValueError, match="PAIR_BUDGET_STOP"):
        budget.reserve(model="deepseek-flash", messages=[{"content": "汉" * 39000}], response_format={})
    assert budget.status()["new_attempts"] == 0


@pytest.mark.asyncio
async def test_one_call_disallows_automatic_quote_repair():
    class Fake:
        calls = 0

        async def generate_json(self, **kwargs):
            self.calls += 1
            return {}

    fake = Fake()
    wrapper = OneCall(fake)
    assert await wrapper.generate_json() == {}
    with pytest.raises(ValueError, match="PAIR_REPAIR_DISABLED"):
        await wrapper.generate_json()
    assert fake.calls == 1

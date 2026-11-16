import asyncio
import hashlib
from pathlib import Path

import pytest

from scripts.retry_capacity_200k_heading import run, verify_previous
from scripts.run_capacity_200k import SettledBudget


def test_retry_requires_unchanged_evidence_and_full_cumulative_budget(tmp_path):
    evidence = tmp_path / "evidence.json"
    evidence.write_text("original failed output")
    budget = SettledBudget(tmp_path / "currency-v2.sqlite")
    budget.create(carry_micro_cny=2225108)
    report = {"frozen_sha256": {evidence.name: hashlib.sha256(evidence.read_bytes()).hexdigest()},
              "cumulative_budget": {"conservative_ledger_accounted_cny": 2.225108}}
    assert verify_previous(tmp_path, report)["accounted_cny"] == 2.225108
    report["cumulative_budget"]["conservative_ledger_accounted_cny"] = 0
    with pytest.raises(ValueError, match="BUDGET_CHANGED"):
        verify_previous(tmp_path, report)
    evidence.write_text("rewritten")
    with pytest.raises(ValueError, match="EVIDENCE_CHANGED"):
        verify_previous(tmp_path, report)


def test_another_output_name_cannot_fork_historical_budget():
    root = Path(__file__).resolve().parents[1] / "data/real_acceptance"
    with pytest.raises(ValueError, match="FIXED_SUCCESSOR_LEDGER_REQUIRED"):
        asyncio.run(run(root / "capacity-200k-20261115-01", root / "another-budget"))

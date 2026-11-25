"""The successor carries the newest ledger and fails closed on changed inputs."""
import json
import sqlite3

import pytest

from scripts import serve_v014_browser as trial
from scripts.run_capacity_200k import SettledBudget


def prepare_fixture(tmp_path, monkeypatch, *, carry=4586386, attempts=154, settled=1, active=None):
    prior = tmp_path / "prior"
    prior.mkdir()
    ledger = SettledBudget(prior / "currency.sqlite")
    ledger.create(carry)
    with ledger.connect() as db:
        db.executemany("INSERT INTO calls(reserved,charged,input_bound,settled) VALUES(0,0,0,?)",
                       [(settled,)] * attempts)
    report = tmp_path / "report.json"
    report.write_text(json.dumps({"budget": {"active_ledger": active or "prior/currency.sqlite"}}))
    monkeypatch.setattr(trial, "ROOT", tmp_path)
    monkeypatch.setattr(trial, "REPORT", report)
    monkeypatch.setattr(trial, "frozen_files", lambda root, report: (prior, {}))
    monkeypatch.setattr(trial, "preflight", lambda: ("session", None, None, "decision", "expected"))
    monkeypatch.setattr(trial, "PROMPT_VERSION", "v0.1.14")
    monkeypatch.setattr(trial, "CONTENT_CONTRACT", "screenplay-content-v5-registered-recipient-alias")
    return ledger


def test_preflight_uses_latest_ledger_without_writes(tmp_path, monkeypatch):
    ledger = prepare_fixture(tmp_path, monkeypatch)
    before = ledger.path.read_bytes()
    result = trial.prepare()
    assert result[:1] == ("session",)
    assert result[1] == ledger.path
    assert result[2]["accounted_cny"] == 4.586386
    assert result[2]["new_attempts"] == 154
    assert result[-2:] == ("decision", "expected")
    assert trial.MAX_ATTEMPTS - result[2]["new_attempts"] == 8
    assert ledger.path.read_bytes() == before


@pytest.mark.parametrize("kwargs", [{"carry": 4586385}, {"attempts": 153}, {"settled": 0},
                                   {"active": "obsolete/currency.sqlite"}])
def test_preflight_rejects_old_or_changed_balance(tmp_path, monkeypatch, kwargs):
    ledger = prepare_fixture(tmp_path, monkeypatch, **kwargs)
    before = ledger.path.read_bytes()
    with pytest.raises(ValueError, match="LATEST_"):
        trial.prepare()
    assert ledger.path.read_bytes() == before


def test_attempt_limit_survives_latest_ledger_copy(tmp_path, monkeypatch):
    ledger = prepare_fixture(tmp_path, monkeypatch)
    guarded = SettledBudget(ledger.path, max_attempts=trial.MAX_ATTEMPTS)
    for _ in range(8):
        guarded.reserve(model="deepseek-flash", messages=[], response_format=None)
    with pytest.raises(ValueError, match="REQUEST_LIMIT_REACHED"):
        SettledBudget(ledger.path, max_attempts=162).reserve(
            model="deepseek-flash", messages=[], response_format=None)
    with sqlite3.connect(ledger.path) as db:
        assert db.execute("SELECT count(*) FROM calls").fetchone()[0] == 162


def test_historical_readback_can_skip_version_guard_but_live_start_cannot(tmp_path, monkeypatch):
    prepare_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(trial, "PROMPT_VERSION", "newer-version")
    with pytest.raises(ValueError, match="V014_RUNTIME_REQUIRED"):
        trial.prepare()
    assert trial.prepare(check_runtime=False)[2]["new_attempts"] == 154

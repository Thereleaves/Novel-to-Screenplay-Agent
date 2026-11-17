"""Synthetic server startup checks: no model or private fixture dependency."""
import asyncio
import sys

import pytest

from scripts import serve_budgeted_browser as server
from scripts.run_capacity_200k import SettledBudget
from tests.agent.test_scene_beat_review import ready


def setup(monkeypatch, tmp_path):
    monkeypatch.setattr(server, "ROOT", tmp_path)
    ledger = tmp_path / "prior.sqlite"
    budget = SettledBudget(ledger)
    budget.create(4379426)
    session = asyncio.run(ready("test-budgeted-browser"))
    monkeypatch.setattr(server, "PROJECT", session.snapshot()["project_id"])
    monkeypatch.setattr(server, "RUN", session.snapshot()["run_id"])
    monkeypatch.setattr(server, "OUTPUT", tmp_path / "new")
    monkeypatch.setattr(server, "preflight", lambda: (session, ledger, budget.status(), {}, {}))
    return ledger


def test_dry_run_does_not_create_output_or_client(monkeypatch, tmp_path):
    ledger = setup(monkeypatch, tmp_path)
    before = ledger.read_bytes()
    monkeypatch.setattr(sys, "argv", ["serve_budgeted_browser"])
    monkeypatch.setattr(server, "CapacityProvider", lambda *a: pytest.fail("No client in dry run"))
    server.main()
    assert not server.OUTPUT.exists()
    assert ledger.read_bytes() == before


def test_missing_key_stops_before_any_writes(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setattr(sys, "argv", ["serve_budgeted_browser", "--execute"])
    with pytest.raises(ValueError, match="KEY_AND_PRIVATE_TOKEN_REQUIRED"):
        server.main()
    assert not server.OUTPUT.exists()


def test_server_carries_ledger_and_refuses_restart(monkeypatch, tmp_path):
    import uvicorn
    from fastapi.testclient import TestClient

    ledger = setup(monkeypatch, tmp_path)
    before = ledger.read_bytes()
    monkeypatch.setattr(sys, "argv", ["serve_budgeted_browser", "--execute"])
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-only-unused")
    monkeypatch.setenv("CHAPTER_EXPERIMENT_TOKEN", "test-only-browser-server-token-32chars")
    observed = []

    class Provider:
        def __init__(self, budget, key):
            observed.append(budget)

        async def close(self):
            pass

    def run(app, **kwargs):
        assert kwargs["host"] == "127.0.0.1"
        with TestClient(app) as client:
            assert client.get("/health").json()["budget"]["accounted_cny"] == 4.379426

    monkeypatch.setattr(server, "CapacityProvider", Provider)
    monkeypatch.setattr(uvicorn, "run", run)
    server.main()
    assert observed[0].path == server.OUTPUT / "currency.sqlite"
    assert observed[0].max_attempts == 156
    assert ledger.read_bytes() == before
    assert (server.OUTPUT / "receipt.json").is_file()
    saved = {p.name: p.read_bytes() for p in server.OUTPUT.iterdir()}
    with pytest.raises(FileExistsError):
        server.main()
    assert saved == {p.name: p.read_bytes() for p in server.OUTPUT.iterdir()}

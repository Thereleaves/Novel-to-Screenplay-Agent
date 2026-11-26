"""No paid calls: fresh import, budget continuity and failed-command restart."""
import json
import sqlite3
import sys

import pytest
from fastapi.testclient import TestClient

from scripts import serve_fresh_workflow as server
from scripts.run_capacity_200k import SettledBudget

TOKEN = "test-only-fresh-workflow-32-character-token"
HEADERS = {"X-Chapter-Token": TOKEN}


@pytest.fixture
def setup(tmp_path, monkeypatch):
    parent = SettledBudget(tmp_path / "parent.sqlite")
    parent.create(4901308)
    with parent.connect() as db:
        db.executemany("INSERT INTO calls(reserved,charged,input_bound,settled) VALUES(0,0,0,1)",
                       [()] * 164)
    monkeypatch.setattr(server, "ROOT", tmp_path)
    monkeypatch.setattr(server, "OUTPUT", tmp_path / "trial")
    plan = {"fixture": server.check_fixture(), "starting_budget": {
        **parent.status(), "ledger": "parent.sqlite"}, "max_total_attempts": 180,
        "import_source_sha256": server.import_source_sha256()}
    monkeypatch.setattr(server, "manifest", lambda: plan)
    return plan, parent


def test_dry_run_and_missing_key_are_write_free(setup, monkeypatch):
    _plan, parent = setup
    before = parent.path.read_bytes()
    monkeypatch.setattr(sys, "argv", ["trial"])
    monkeypatch.setattr(server, "CapacityProvider", lambda *a: pytest.fail("No client"))
    server.main()
    monkeypatch.setattr(sys, "argv", ["trial", "--execute"])
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    with pytest.raises(ValueError, match="KEY_AND_PRIVATE_TOKEN_REQUIRED"):
        server.main()
    assert not server.OUTPUT.exists()
    assert parent.path.read_bytes() == before


def import_source(client):
    return client.put(server.PREFIX + "/source-text", headers=HEADERS, json={
        "request_id": "import", "text": server.SOURCE.read_text("utf-8"),
        "split_long_chapters": True})


def test_fresh_import_restart_preserves_run_and_budget(setup):
    plan, parent = setup
    original = parent.path.read_bytes()
    server.initialize(server.OUTPUT, plan)
    with TestClient(server.make_app(server.OUTPUT, plan, TOKEN)) as client:
        health1 = client.get("/health").json()
        imported = import_source(client).json()
        assert imported["snapshot"]["accepted_chapters"] == 0
        assert imported["snapshot"]["candidate"] is None
    budget = server.validate_existing(server.OUTPUT, plan)
    # A pending/uncertain HTTP reservation stays charged across restart.
    budget.reserve(model="deepseek-flash", messages=[], response_format=None)
    before = budget.status()
    db_bytes = (server.OUTPUT / "chapters.sqlite").read_bytes()
    with TestClient(server.make_app(server.OUTPUT, plan, TOKEN)) as client:
        health2 = client.get("/health").json()
        assert health2["server_epoch"] != health1["server_epoch"]
        assert health2["budget"] == before
        read = client.get(server.PREFIX, headers=HEADERS,
            params={"source_sha256": plan["import_source_sha256"]}).json()
        assert read["snapshot"] == imported["snapshot"]
        assert read["generation_result"] is None
    assert db_bytes == (server.OUTPUT / "chapters.sqlite").read_bytes()
    assert parent.path.read_bytes() == original
    assert len(list(server.OUTPUT.glob("startup-*.json"))) == 2
    assert len(list(server.OUTPUT.glob("shutdown-*.json"))) == 2


def test_failed_command_latches_read_only_across_restart(setup):
    plan, _ = setup
    server.initialize(server.OUTPUT, plan)
    with TestClient(server.make_app(server.OUTPUT, plan, TOKEN)) as client:
        imported = import_source(client).json()
        failed = client.post(server.PREFIX + "/commands", headers=HEADERS, json={
            "request_id": "bad-accept", "source_sha256": plan["import_source_sha256"],
            "expected_revision": imported["revision"], "action": "accept", "arguments": {"decisions": {}}})
        assert failed.json()["status"] == "FAILED"
        assert import_source(client).status_code == 403
    with TestClient(server.make_app(server.OUTPUT, plan, TOKEN)) as client:
        assert client.get("/health").json()["read_only"]
        assert import_source(client).status_code == 403
    assert len(list(server.OUTPUT.glob("response-*.json"))) == 2


@pytest.mark.parametrize("change", ["missing_budget", "missing_checkpoint", "changed_plan", "changed_parent", "lost_call"])
def test_invalid_resume_rejected_without_recreation(setup, change):
    plan, _ = setup
    server.initialize(server.OUTPUT, plan)
    if change == "missing_budget":
        (server.OUTPUT / "currency.sqlite").unlink()
    elif change == "missing_checkpoint":
        (server.OUTPUT / "chapters.sqlite").unlink()
    elif change == "changed_plan":
        (server.OUTPUT / "plan.json").write_text(json.dumps({**plan, "max_total_attempts": 181}))
    else:
        with sqlite3.connect(server.OUTPUT / "currency.sqlite") as db:
            if change == "lost_call":
                db.execute("DELETE FROM calls WHERE id=164")
            else:
                db.execute("UPDATE calls SET charged=1 WHERE id=1")
    before = {p.name: p.read_bytes() for p in server.OUTPUT.iterdir()}
    with pytest.raises((ValueError, sqlite3.Error)):
        server.validate_existing(server.OUTPUT, plan)
    assert before == {p.name: p.read_bytes() for p in server.OUTPUT.iterdir()}


def test_request_cap_and_currency_cap_survive_restart(setup):
    plan, _ = setup
    server.initialize(server.OUTPUT, plan)
    budget = server.validate_existing(server.OUTPUT, plan)
    for _ in range(16):
        budget.reserve(model="deepseek-flash", messages=[], response_format=None)
    with pytest.raises(ValueError, match="REQUEST_LIMIT_REACHED"):
        server.validate_existing(server.OUTPUT, plan).reserve(model="deepseek-flash", messages=[], response_format=None)
    with sqlite3.connect(server.OUTPUT / "currency.sqlite") as db:
        db.execute("UPDATE budget SET carry=9999999")
    with pytest.raises(ValueError, match="CURRENCY_BUDGET_EXHAUSTED"):
        SettledBudget(server.OUTPUT / "currency.sqlite").reserve(model="deepseek-flash", messages=[], response_format=None)


def test_foreign_source_initialize_retry_and_no_auth_rejected(setup):
    plan, _ = setup
    server.initialize(server.OUTPUT, plan)
    with TestClient(server.make_app(server.OUTPUT, plan, TOKEN)) as client:
        assert client.put(server.PREFIX + "/source-text", json={}).status_code == 401
        assert client.put(server.PREFIX, headers=HEADERS, json={}).status_code == 403
        assert client.put(server.PREFIX + "/source-text", headers=HEADERS, json={
            "text": "other source", "split_long_chapters": True}).status_code == 403
        assert client.post(server.PREFIX + "/commands", headers=HEADERS, json={
            "source_sha256": plan["import_source_sha256"], "action": "analyze",
            "arguments": {"retry": True}}).status_code == 403
        assert client.get("/health").json()["budget"]["new_attempts"] == 164
    assert not list(server.OUTPUT.glob("request-*.json"))

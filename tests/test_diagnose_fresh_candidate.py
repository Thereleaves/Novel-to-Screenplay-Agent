import asyncio
import json
import os

import pytest

from packages.agent.chapter_obligation_binding import prepare_obligation_inputs
from scripts import diagnose_fresh_candidate as cli
from scripts.run_capacity_200k import SettledBudget
from tests.test_chapter_obligation_diagnostic import Provider

pytest_plugins = ["tests.test_chapter_obligation_binding"]


@pytest.fixture
def configured(saved, tmp_path, monkeypatch):
    store, session, revision, common, _ = saved
    manifest = prepare_obligation_inputs(session, revision)
    parent = tmp_path / "parent.sqlite"
    budget = SettledBudget(parent)
    budget.create(5100000)
    attempt = budget.reserve(model="deepseek-flash", messages=[], response_format={})
    budget.settle(attempt, 100, 50)
    output = tmp_path / "diagnostic"
    monkeypatch.setattr(cli, "PARENT", parent)
    monkeypatch.setattr(cli, "OUTPUT", output)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "synthetic-test-only")

    def loader():
        return store.load(project_id=common["project_id"], run_id=common["run_id"],
                          expected_source_sha256=common["source_sha256"])

    def preflight():
        return {"inputs": manifest, "scene_id": manifest["scenes"][0]["screenplay_scene_id"],
                "limits": {**cli.LIMITS, "max_total_attempts": 3}, "starting_budget": budget.status(),
                "input_chars": [1, 1], "parent_ledger_sha256": cli.sha(parent)}, loader

    monkeypatch.setattr(cli, "preflight", preflight)
    return store.path, parent, output


def install(monkeypatch, *, fail=None, bad=None, repair=False, cancel=False, close_fail=False):
    instances = []

    class CurrencyFake(Provider):
        def __init__(self, budget, key):
            super().__init__(fail=fail, bad=bad)
            self.budget, self.closed = budget, False
            instances.append(self)

        async def generate_json(self, **kwargs):
            reservation = self.budget.reserve(model="deepseek-flash", messages=kwargs["messages"],
                                              response_format={"type": "json_object"})
            if cancel:
                raise asyncio.CancelledError
            if repair and not self.calls:
                self.budget.reserve(model="deepseek-flash", messages=kwargs["messages"], response_format={})
            result = await super().generate_json(**kwargs)
            self.budget.settle(reservation, 100, 50)
            return result

        async def close(self):
            self.closed = True
            if close_fail:
                raise RuntimeError("synthetic-secret-do-not-record")

    monkeypatch.setattr(cli, "CapacityProvider", CurrencyFake)
    return instances


async def test_dry_run_no_key_no_files_no_provider(configured, monkeypatch):
    instances = install(monkeypatch)
    monkeypatch.delenv("DEEPSEEK_API_KEY")
    result = await cli.execute()
    assert result["status"] == "DRY_RUN" and result["model_calls"] == 0
    assert not configured[2].exists() and not instances


async def test_success_inherits_ledger_keeps_parent_and_db_and_rejects_reuse(configured, monkeypatch):
    instances = install(monkeypatch)
    database, parent, output = configured
    before = [cli.sha(database), cli.sha(parent)]
    result = await cli.execute(live=True)
    assert result["status"] == "DIAGNOSTIC_SAVED_NOT_ACCEPTED"
    assert result["budget"]["new_attempts"] == result["budget"]["settled_attempts"] == 3
    assert result["budget"]["accounted_cny"] == 5.1018
    assert [cli.sha(database), cli.sha(parent)] == before
    assert {p.name for p in output.iterdir()} == {
        "manifest.json", "budget.sqlite", "raw-source.json", "raw-candidate.json", "result.json"}
    if os.name == "posix":  # 0o600/0o700 为 POSIX 权限语义，Windows 无该 mode 位
        assert output.stat().st_mode & 0o777 == 0o700
        assert all(p.stat().st_mode & 0o777 == 0o600 for p in output.iterdir())
    assert json.loads((output / "result.json").read_text())["report"]["decision"] == "KEEP_ORIGINAL"
    with pytest.raises(FileExistsError):
        await cli.execute(live=True)
    assert len(instances) == 1 and instances[0].closed


@pytest.mark.parametrize("mode", ["fail", "bad", "repair", "cancel", "close_fail"])
async def test_failure_retains_cost_and_no_accepted_partial(configured, monkeypatch, mode):
    instances = install(monkeypatch, **{mode: 1 if mode in {"fail", "bad"} else True})
    before = SettledBudget(configured[1]).status()
    if mode == "cancel":
        with pytest.raises(asyncio.CancelledError):
            await cli.execute(live=True)
    else:
        assert (await cli.execute(live=True))["status"] == "FAILED"
    record = cli.read(configured[2] / "result.json")
    assert record["report"] is None and not record["published"] and not record["applied"]
    assert before["accounted_cny"] < record["budget"]["accounted_cny"] <= 10
    assert record["budget"]["new_attempts"] <= 3 and instances[0].closed
    assert "synthetic-secret" not in json.dumps(record)
    if mode in {"cancel", "fail", "repair"}:
        assert record["budget"]["settled_attempts"] < record["budget"]["new_attempts"]


async def test_currency_exhaustion_before_any_model_call(configured, monkeypatch):
    instances = install(monkeypatch)
    with SettledBudget(configured[1]).connect() as db:
        db.execute("UPDATE budget SET carry=9990000")
    result = await cli.execute(live=True)
    assert result["status"] == "FAILED" and result["budget"]["new_attempts"] == 1
    assert not instances[0].calls


async def test_missing_key_does_not_create_output(configured, monkeypatch):
    instances = install(monkeypatch)
    monkeypatch.delenv("DEEPSEEK_API_KEY")
    with pytest.raises(ValueError, match="MODEL_KEY_REQUIRED"):
        await cli.execute(live=True)
    assert not configured[2].exists() and not instances


def test_real_preflight_is_read_only():
    if os.environ.get("LIVE_BROWSER_EVIDENCE") != "1":
        pytest.skip("Requires private fixed-candidate evidence")
    before = cli.sha(cli.PARENT)
    plan, _ = cli.preflight()
    assert plan["starting_budget"]["new_attempts"] == 177
    assert plan["limits"]["max_total_attempts"] == 179
    assert cli.sha(cli.PARENT) == before

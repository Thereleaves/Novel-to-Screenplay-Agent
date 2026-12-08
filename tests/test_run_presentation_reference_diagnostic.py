import asyncio
import json
import os

import pytest

from scripts import run_presentation_reference_diagnostic as runner
from tests.test_presentation_reference_protocol import responses

pytest_plugins = ["tests.test_chapter_obligation_binding"]


@pytest.fixture
def configured(saved, tmp_path, monkeypatch):
    store, session, revision, common, _ = saved
    manifest = runner.prepare(session, revision)
    parent = tmp_path / "parent.sqlite"
    budget = runner.SettledBudget(parent)
    budget.create(5100000)
    n = budget.reserve(model="deepseek-flash", messages=[], response_format={})
    budget.settle(n, 100, 50)
    output = tmp_path / "trial"
    monkeypatch.setattr(runner, "PARENT", parent)
    monkeypatch.setattr(runner, "OUTPUT", output)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-secret-never-record")

    def loader():
        return store.load(project_id=common["project_id"], run_id=common["run_id"],
                          expected_source_sha256=common["source_sha256"])

    plan = {"inputs": manifest, "scene_id": manifest["scenes"][0]["scene_id"],
            "limits": {**runner.LIMITS, "max_total_attempts": 3}, "starting_budget": budget.status(),
            "input_chars": [1, 1], "parent_ledger_sha256": runner.sha(parent), "implementation_sha256": {}}
    monkeypatch.setattr(runner, "preflight", lambda: (plan, loader))
    return store.path, parent, output, plan


def install(monkeypatch, configured, mode=None):
    plan = configured[3]
    row = runner.select(plan["inputs"], plan["scene_id"])
    raw = responses(row)
    instances = []

    class Fake:
        def __init__(self, budget, key):
            self.budget, self.calls, self.closed = budget, 0, False
            instances.append(self)

        async def generate_json(self, **kwargs):
            n = self.budget.reserve(model="deepseek-flash", messages=kwargs["messages"], response_format={})
            if mode == "cancel":
                raise asyncio.CancelledError
            if mode == "failure":
                raise RuntimeError("test-secret-never-record")
            if mode == "repair" and self.calls == 0:
                repair = self.budget.reserve(model="deepseek-flash", messages=kwargs["messages"], response_format={})
                self.budget.settle(repair, 100, 50)
            value = json.loads(json.dumps(raw[self.calls]))
            if mode == "bad_source" and self.calls == 0:
                value["requirements"][0]["evidence_ids"] = ["E9999"]
            if mode == "missing_block" and self.calls == 1:
                value["coverage"].pop()
            self.calls += 1
            self.budget.settle(n, 100, 50)
            return kwargs["response_model"].model_validate(value)

        async def close(self):
            self.closed = True
            if mode == "close_failure":
                raise RuntimeError("test-secret-never-record")
            if mode == "close_cancel":
                raise asyncio.CancelledError

    monkeypatch.setattr(runner, "CapacityProvider", Fake)
    return instances


async def test_default_dryrun_no_key_no_write_no_provider(configured, monkeypatch):
    instances = install(monkeypatch, configured)
    monkeypatch.delenv("DEEPSEEK_API_KEY")
    result = await runner.execute()
    assert result["model_calls"] == 0 and result["writes"] is False
    assert not instances and not configured[2].exists()


async def test_plan_mismatch_no_output_or_provider(configured, monkeypatch):
    instances = install(monkeypatch, configured)
    with pytest.raises(ValueError, match="EXACT_PLAN_HASH_REQUIRED"):
        await runner.execute(live=True, expected_plan="old")
    assert not instances and not configured[2].exists()


@pytest.mark.skipif(os.name == 'nt', reason='POSIX private-file mode bits not expressible on Windows')
async def test_success_replay_readonly_and_no_reuse(configured, monkeypatch):
    database, parent, output, plan = configured
    instances = install(monkeypatch, configured)
    before = [runner.sha(database), runner.sha(parent)]
    result = await runner.execute(live=True, expected_plan=runner.digest(plan))
    assert result["status"] == "SAVED_NOT_ACCEPTED"
    assert result["budget"]["new_attempts"] == result["budget"]["settled_attempts"] == 3
    assert instances[0].calls == 2 and instances[0].closed
    evidence = {p.name: runner.sha(p) for p in output.iterdir()}
    assert runner.replay()["model_calls"] == 0
    assert evidence == {p.name: runner.sha(p) for p in output.iterdir()}
    assert before == [runner.sha(database), runner.sha(parent)]
    assert output.stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in output.iterdir())
    with pytest.raises(FileExistsError):
        await runner.execute(live=True, expected_plan=runner.digest(plan))
    assert len(instances) == 1


@pytest.mark.parametrize("mode", ["cancel", "failure", "bad_source", "missing_block", "repair",
                                  "close_failure", "close_cancel"])
async def test_failures_keep_cost_no_partial_report(configured, monkeypatch, mode):
    instances = install(monkeypatch, configured, mode)
    kwargs = {"live": True, "expected_plan": runner.digest(configured[3])}
    if mode in {"cancel", "close_cancel"}:
        with pytest.raises(asyncio.CancelledError):
            await runner.execute(**kwargs)
    else:
        assert (await runner.execute(**kwargs))["status"] == "FAILED"
    record = runner.read(configured[2] / "result.json")
    assert record["report"] is None and not record["published"]
    assert record["budget"]["new_attempts"] <= 3
    assert record["budget"]["accounted_cny"] > configured[3]["starting_budget"]["accounted_cny"]
    assert instances[0].closed and "test-secret" not in json.dumps(record)
    if mode == "bad_source":
        assert instances[0].calls == 1 and not (configured[2] / "raw-candidate.json").exists()
    with pytest.raises(ValueError, match="COMPLETE_REPORT_REQUIRED"):
        runner.replay()


async def test_currency_exhaustion_before_http(configured, monkeypatch):
    with runner.SettledBudget(configured[1]).connect() as db:
        db.execute("UPDATE budget SET carry=9990000")
    configured[3]["parent_ledger_sha256"] = runner.sha(configured[1])
    instances = install(monkeypatch, configured)
    result = await runner.execute(live=True, expected_plan=runner.digest(configured[3]))
    assert result["status"] == "FAILED" and instances[0].calls == 0
    assert result["budget"]["new_attempts"] == 1


async def test_tampered_report_rejected_even_if_other_artifacts_unchanged(configured, monkeypatch):
    install(monkeypatch, configured)
    await runner.execute(live=True, expected_plan=runner.digest(configured[3]))
    path = configured[2] / "result.json"
    record = runner.read(path)
    record["report"]["automatic_publication_allowed"] = True
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="REPORT_REPLAY_MISMATCH"):
        runner.replay()


async def test_current_revision_drift_before_second_call(configured, monkeypatch):
    instances = install(monkeypatch, configured)
    plan, original = runner.preflight()
    calls = 0

    def loader():
        nonlocal calls
        calls += 1
        session, revision = original()
        return session, revision + (calls >= 3)

    monkeypatch.setattr(runner, "preflight", lambda: (plan, loader))
    assert (await runner.execute(live=True, expected_plan=runner.digest(plan)))["status"] == "FAILED"
    assert instances[0].calls == 1


def test_real_preflight_is_readonly():
    if os.environ.get("LIVE_BROWSER_EVIDENCE") != "1":
        pytest.skip("Requires private real evidence; no paid calls")
    paths = [runner.PARENT, runner.DIRECTORY / "chapters.sqlite"]
    before = [runner.sha(p) for p in paths]
    plan, _ = runner.preflight()
    assert plan["starting_budget"]["new_attempts"] == 180
    assert plan["limits"]["max_total_attempts"] == 182
    assert max(plan["input_chars"]) < 40000
    assert before == [runner.sha(p) for p in paths]

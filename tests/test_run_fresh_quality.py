import asyncio
import os
import json

import pytest

from scripts import run_fresh_quality as runner

pytest_plugins = ["tests.test_chapter_obligation_binding"]


@pytest.fixture
async def configured(saved, tmp_path, monkeypatch):
    store, session, revision, common, _ = saved
    rubric = runner.read(runner.ROOT / "notes/fixtures/dialogue_quality_rubric_v0.2.json")
    manifest = await runner.inputs.prepare(session, revision, rubric)
    parent = tmp_path / "parent.sqlite"
    budget = runner.SettledBudget(parent)
    budget.create(5164810)
    output = tmp_path / "trial"
    monkeypatch.setattr(runner, "PARENT", parent)
    monkeypatch.setattr(runner, "OUTPUT", output)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-secret")
    plan = {"inputs": manifest, "scene_ids": [r["screenplay_scene_id"] for r in manifest["scenes"]],
            "limits": {**runner.LIMITS, "max_total_attempts": 2}, "starting_budget": budget.status(),
            "input_chars": [1, 1], "parent_ledger_sha256": runner.sha(parent), "implementation_sha256": {}}

    def loader():
        return store.load(project_id=common["project_id"], run_id=common["run_id"],
                          expected_source_sha256=common["source_sha256"])

    async def preflight():
        return plan, loader

    monkeypatch.setattr(runner, "preflight", preflight)
    return store.path, parent, output, plan


def install(monkeypatch, configured, mode=None):
    instances = []
    rubric = configured[3]["inputs"]["rubric"]

    class Fake:
        def __init__(self, budget, key):
            self.budget, self.calls, self.closed = budget, 0, False
            instances.append(self)

        async def generate_json(self, **kwargs):
            n = self.budget.reserve(model="deepseek-flash", messages=kwargs["messages"], response_format={})
            if mode == "cancel":
                raise asyncio.CancelledError
            if mode == "failure":
                raise RuntimeError("test-secret")
            if mode == "repair" and self.calls == 0:
                m = self.budget.reserve(model="deepseek-flash", messages=[], response_format={})
                self.budget.settle(m, 10, 10)
            self.calls += 1
            request = json.loads(kwargs["messages"][1]["content"])
            evidence = [{"line_id": l["line_id"], "quote": l["text"]} for l in request["lines"]]
            if mode == "bad_quote":
                evidence[0]["quote"] = "不存在的引用"
            raw = {"dimensions": {k: {"score": None, "reason": "合成响应缺少判断依据",
                   "suggestion": "需复核", "evidence": evidence} for k in rubric["dimensions"]},
                   "constraints": {k: {"result": "UNCERTAIN", "reason": "合成响应无法判断", "evidence": evidence}
                                   for k in rubric["hard_constraints"]}}
            self.budget.settle(n, 100, 50)
            return kwargs["response_model"].model_validate(raw)

        async def close(self):
            self.closed = True
            if mode == "close_failure":
                raise RuntimeError("test-secret")
            if mode == "close_cancel":
                raise asyncio.CancelledError

    monkeypatch.setattr(runner, "CapacityProvider", Fake)
    return instances


async def test_dryrun_and_wrong_plan_never_call(configured, monkeypatch):
    providers = install(monkeypatch, configured)
    assert (await runner.execute())["model_calls"] == 0
    with pytest.raises(ValueError, match="EXACT_PLAN_HASH_REQUIRED"):
        await runner.execute(live=True, expected_plan="wrong")
    assert not providers and not configured[2].exists()


@pytest.mark.skipif(os.name == 'nt', reason='POSIX private-file mode bits not expressible on Windows')
async def test_success_replay_and_no_reuse(configured, monkeypatch):
    providers = install(monkeypatch, configured)
    before = [runner.sha(p) for p in configured[:2]]
    result = await runner.execute(live=True, expected_plan=runner.digest(configured[3]))
    assert result["status"] == "SAVED_NOT_ACCEPTED"
    assert (await runner.replay())["model_calls"] == 0
    assert providers[0].calls == 2 and providers[0].closed
    assert before == [runner.sha(p) for p in configured[:2]]
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in configured[2].iterdir())
    with pytest.raises(FileExistsError):
        await runner.execute(live=True, expected_plan=runner.digest(configured[3]))


@pytest.mark.parametrize("mode", ["cancel", "failure", "bad_quote", "repair", "close_failure", "close_cancel"])
async def test_failures_no_partial_report_or_free_retry(configured, monkeypatch, mode):
    providers = install(monkeypatch, configured, mode)
    if mode in {"cancel", "close_cancel"}:
        with pytest.raises(asyncio.CancelledError):
            await runner.execute(live=True, expected_plan=runner.digest(configured[3]))
    else:
        assert (await runner.execute(live=True, expected_plan=runner.digest(configured[3])))["status"] == "FAILED"
    record = runner.read(configured[2] / "result.json")
    assert record["report"] is None and not record["published"]
    assert record["budget"]["accounted_cny"] > configured[3]["starting_budget"]["accounted_cny"]
    assert record["budget"]["new_attempts"] <= 2 and providers[0].closed
    assert "test-secret" not in json.dumps(record)
    with pytest.raises(ValueError, match="COMPLETE_REPORT_REQUIRED"):
        await runner.replay()


async def test_tampered_saved_report_rejected(configured, monkeypatch):
    install(monkeypatch, configured)
    await runner.execute(live=True, expected_plan=runner.digest(configured[3]))
    path = configured[2] / "result.json"
    record = runner.read(path)
    record["report"]["automatic_publication_allowed"] = True
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="REPORT_REPLAY_MISMATCH"):
        await runner.replay()


async def test_currency_exhaustion_prevents_http(configured, monkeypatch):
    with runner.SettledBudget(configured[1]).connect() as db:
        db.execute("UPDATE budget SET carry=9990000")
    configured[3]["parent_ledger_sha256"] = runner.sha(configured[1])
    providers = install(monkeypatch, configured)
    result = await runner.execute(live=True, expected_plan=runner.digest(configured[3]))
    assert result["status"] == "FAILED" and providers[0].calls == 0


async def test_revision_drift_stops_next_call(configured, monkeypatch):
    providers = install(monkeypatch, configured)
    plan, original = await runner.preflight()
    calls = 0

    def loader():
        nonlocal calls
        calls += 1
        session, revision = original()
        return session, revision + (calls >= 3)

    async def preflight():
        return plan, loader

    monkeypatch.setattr(runner, "preflight", preflight)
    result = await runner.execute(live=True, expected_plan=runner.digest(plan))
    assert result["status"] == "FAILED" and providers[0].calls == 1

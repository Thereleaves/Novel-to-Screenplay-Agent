import hashlib

import pytest

from scripts.retest_borrowed_recipient import OneRequestBudget, check_hashes
from scripts.run_capacity_200k import SettledBudget


def test_one_request_limit_precedes_ledger_or_network(tmp_path, monkeypatch):
    budget = OneRequestBudget(tmp_path / "missing.sqlite")
    monkeypatch.setattr(budget, "status", lambda: {"new_attempts": 143})
    with pytest.raises(ValueError, match="ONE_REQUEST_LIMIT"):
        budget.reserve(model="deepseek-flash", messages=[], response_format=None)
    assert not budget.path.exists()


def test_budget_keeps_cumulative_cap(tmp_path):
    budget = OneRequestBudget(tmp_path / "budget.sqlite")
    budget.create(9_999_999)
    with pytest.raises(ValueError, match="CURRENCY_BUDGET_EXHAUSTED"):
        budget.reserve(model="deepseek-flash", messages=[], response_format=None)
    assert budget.status()["accounted_cny"] == 9.999999


def test_one_reservation_uses_existing_budget_rules(tmp_path, monkeypatch):
    budget = OneRequestBudget(tmp_path / "missing.sqlite")
    monkeypatch.setattr(budget, "status", lambda: {"new_attempts": 142})
    monkeypatch.setattr(SettledBudget, "reserve", lambda self, **kwargs: 143)
    assert budget.reserve(model="deepseek-flash", messages=[], response_format=None) == 143


def test_evidence_hash_mismatch_fails_closed(tmp_path):
    path = tmp_path / "receipt.json"
    path.write_text("original")
    hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()}
    check_hashes(tmp_path, hashes)
    path.write_text("changed")
    with pytest.raises(ValueError, match="FROZEN_EVIDENCE_CHANGED"):
        check_hashes(tmp_path, hashes)


@pytest.mark.asyncio
async def test_scoped_context_reaches_provider_and_leaves_source_unchanged():
    from copy import deepcopy

    from packages.agent.single_scene_execution import execute_single_scene
    from scripts.retest_borrowed_recipient_scoped import scoped_context
    from tests.agent.test_vs1b import RecordingFakeProvider, _inputs, _raw

    state, story, spans = _inputs()
    state.structure_artifact_id = "structure:demo:1"
    extra = story.scenes[0].model_copy(update={"id": "scene:demo:0002"}, deep=True)
    story.scenes.append(extra)
    inputs = {"state": state.model_dump(mode="json")}
    before = deepcopy((inputs, story, spans))
    scoped, selected, ready = scoped_context(inputs, story, spans)
    assert len(scoped.scenes) == 1
    assert all(d.scene_id == scoped.scenes[0].id for d in scoped.dialogues)
    provider = RecordingFakeProvider(_raw())
    result = await execute_single_scene(provider, scoped, selected, state=ready,
        structure_artifact_id=state.structure_artifact_id,
        scene_id=scoped.scenes[0].id, target_format="short_drama")
    assert len(provider.calls) == 1
    assert result.outcome == "READY_TO_PUBLISH"
    assert (inputs, story, spans) == before

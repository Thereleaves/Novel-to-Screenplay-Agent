"""Generation-only acceptance is bounded and never resumes old failed runs."""
import asyncio
import os
import json
from types import SimpleNamespace

import pytest

from packages.infra.bounded_llm import RequestBudget
from scripts import check_saved_chapter_generation as probe
from scripts import diagnose_saved_scene as diagnostic
from tests.agent.test_multi_scene_execution import Provider as SceneProvider
from tests.agent.test_multi_scene_execution import setup
from tests.agent.test_vs1b import _raw
from tests.test_scene_diagnostic import (
    saved,  # noqa: F401 -- Reuse isolated read-only checkpoint fixture.
)


class Provider(SceneProvider):
    def __init__(self, budget, **kwargs):
        super().__init__(**kwargs)
        self.budget = budget
        self.logger = SimpleNamespace(records=[])
        self.closed = False

    async def generate_json(self, **kwargs):
        self.budget.reserve(kwargs["messages"])
        return await super().generate_json(**kwargs)

    async def close(self):
        self.closed = True


def full_inputs():
    story, spans, state = setup()
    return {"state": state.model_dump(mode="json"), "structure": story.model_dump(mode="json"),
        "spans": [s.model_dump(mode="json") for s in spans], "target_format": "short_drama"}


@pytest.mark.asyncio
@pytest.mark.parametrize("fail_at", [None, 1, 2])
@pytest.mark.skipif(os.name == 'nt', reason='POSIX private-file mode bits not expressible on Windows')
async def test_real_pipeline_success_failure_and_private_prefix(tmp_path, fail_at):
    budget = RequestBudget(tmp_path / "budget.sqlite", **probe.LIMITS)
    provider = Provider(budget, fail_at=fail_at)
    result = await probe.run_once(provider, tmp_path, full_inputs(), {"fixed": True}, budget)
    assert provider.closed and len(provider.calls) == (fail_at or 2)
    assert result["published"] is False and result["readback_verified"]
    data = json.loads((tmp_path / "result.json").read_text())
    if fail_at:
        assert result["status"] == "FAILED" and data["candidate"] is None
        assert result["complete_candidate_saved"] is False
        assert result["private_verified_prefix"] == fail_at - 1
    else:
        assert result["status"] == "READY_CANDIDATE_NEEDS_CONTENT_REVIEW"
        assert len(data["candidate"]["screenplay"]["scenes"]) == 2
        assert result["private_verified_prefix"] == 2 and result["complete_candidate_saved"]
    for file in tmp_path.glob("*.json"):
        assert file.stat().st_mode & 0o777 == 0o600
        assert "PRIVATE_PROVIDER_CONTENT" not in file.read_text()


@pytest.mark.asyncio
async def test_budget_exhaustion_keeps_only_unpublished_prefix(tmp_path):
    limits = {**probe.LIMITS, "max_requests": 1}
    budget = RequestBudget(tmp_path / "budget.sqlite", **limits)
    provider = Provider(budget)
    result = await probe.run_once(provider, tmp_path, full_inputs(), {}, budget)
    assert result["status"] == "FAILED" and result["private_verified_prefix"] == 1
    assert result["budget"]["reserved_requests"] == 1 and len(provider.calls) == 1
    assert json.loads((tmp_path / "result.json").read_text())["candidate"] is None


@pytest.mark.asyncio
async def test_cancelled_call_leaves_incomplete_receipt_without_candidate(tmp_path):
    budget = RequestBudget(tmp_path / "budget.sqlite", **probe.LIMITS)
    provider = Provider(budget, fail_at=1, failure=asyncio.CancelledError())
    with pytest.raises(asyncio.CancelledError):
        await probe.run_once(provider, tmp_path, full_inputs(), {}, budget)
    assert provider.closed
    receipt = json.loads((tmp_path / "receipt.json").read_text())
    assert receipt["status"] == "INCOMPLETE" and not receipt["complete_candidate_saved"]
    assert not (tmp_path / "result.json").exists()


@pytest.fixture
def prepared(saved, monkeypatch):  # noqa: F811 -- Pytest imported fixture.
    report, old_dir, _, _ = saved
    root = diagnostic.ROOT
    monkeypatch.setattr(probe, "ROOT", root)
    monkeypatch.setattr(probe, "ChapterCheckpointStore", diagnostic.ChapterCheckpointStore)
    gate_dir = root / "single-pass"
    gate_dir.mkdir()
    inputs = diagnostic.read_inputs(report)
    plan = {"input_sha256": probe.digest(inputs),
            "prompt_version": f"{probe.prompt.PROMPT_ID}@{probe.prompt.PROMPT_VERSION}"}
    diagnostic.write_private(gate_dir / "inputs.json", inputs)
    diagnostic.write_private(gate_dir / "plan.json", plan)
    diagnostic.write_private(gate_dir / "capture.json", {
        "status": "STRUCTURED_RESPONSE_CAPTURED_NOT_ACCEPTED", "plan_sha256": probe.digest(plan)})
    diagnostic.write_private(gate_dir / "structured-diagnose-001.json", {
        "status": "UNNORMALIZED_MODEL_OUTPUT", "stage": "ADAPT_SCENE", "published": False,
        "prompt_version": plan["prompt_version"], "response": _raw().model_dump()})
    for name in ("packages/agent/screenplay_normalization.py", "scripts/check_segmented_chapter.py",
                 "scripts/diagnose_saved_scene.py", "scripts/check_saved_chapter_generation.py"):
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("SYNTHETIC_HASH_PLACEHOLDER")
    monkeypatch.setattr(probe, "__file__", str(root / "scripts/check_saved_chapter_generation.py"))
    gate_report = root / "single-report.json"
    diagnostic.write_private(gate_report, {
        "status": "PASSED_FIXED_SCENE_ENGINEERING_REVIEW_NOT_HUMAN_SIGNOFF",
        "evidence_directory": "single-pass", "frozen_sha256": {
            p.name: probe.file_hash(p) for p in gate_dir.iterdir()}})
    directory = root / "data/real_acceptance/full"
    directory.parent.mkdir(parents=True)
    return report, gate_report, directory, old_dir


def test_prepare_freezes_new_run_without_mutating_old_evidence(prepared):
    report, gate, directory, old = prepared
    before = {p.name: p.read_bytes() for p in old.iterdir()}
    inputs, plan = probe.prepare(report, gate, directory)
    assert inputs["state"]["run_id"] != inputs["old_run_id"]
    assert inputs["state"]["lifecycle_status"] == "PENDING"
    assert plan["execution_plan"]["status"] == "READY" and plan["limits"] == probe.LIMITS
    assert "resume_candidates" not in inputs and not directory.exists()
    assert {p.name: p.read_bytes() for p in old.iterdir()} == before


def test_prepare_explicit_unpublished_candidate_requires_matching_single_gate(prepared, saved):  # noqa: F811
    report, gate, directory, old = prepared
    _, _, result, payload = saved
    result.update(outcome="READY_CANDIDATE", candidate={"saved": True}, failed_scene_id=None)
    data = json.loads(report.read_text())
    data["execution"] = {"published": False}
    report.write_text(json.dumps(data))
    scene_id = payload["snapshot"]["accepted_structure"]["scenes"][0]["id"]
    before = {p.name: p.read_bytes() for p in old.iterdir()}
    with pytest.raises(ValueError, match="FAILED_UNPUBLISHED"):
        probe.prepare(report, gate, directory)
    inputs, plan = probe.prepare(report, gate, directory, scene_id=scene_id)
    assert inputs["state"]["run_id"] != inputs["old_run_id"]
    assert plan["execution_plan"]["status"] == "READY"
    assert before == {p.name: p.read_bytes() for p in old.iterdir()}


@pytest.mark.parametrize("damage", ["gate_failed", "gate_bytes", "old_bytes", "current_prompt"])
def test_prepare_rejects_stale_or_failed_gate(prepared, damage, monkeypatch):
    report, gate, directory, old = prepared
    if damage == "gate_failed":
        data = json.loads(gate.read_text())
        data["status"] = "FAILED"
        gate.write_text(json.dumps(data))
    elif damage == "gate_bytes":
        (probe.ROOT / "single-pass/inputs.json").write_text("changed")
    elif damage == "old_bytes":
        (old / "chapters.sqlite").write_text("changed")
    else:
        monkeypatch.setattr(probe.prompt, "PROMPT_VERSION", "NEW_UNTESTED_VERSION")
    with pytest.raises(ValueError, match="GATE|EVIDENCE_CHANGED"):
        probe.prepare(report, gate, directory)
    assert not directory.exists()


@pytest.mark.asyncio
async def test_execute_refuses_changed_plan_missing_key_or_existing_directory(prepared, monkeypatch):
    report, gate, directory, _ = prepared
    _, plan = probe.prepare(report, gate, directory)
    frozen = probe.ROOT / "full-plan.json"
    frozen.write_text("{}")
    with pytest.raises(ValueError, match="FROZEN_CHAPTER_PLAN_CHANGED"):
        await probe.execute(report, gate, directory, frozen)
    frozen.write_text(json.dumps(plan))
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    with pytest.raises(ValueError, match="REAL_MODEL_KEY_REQUIRED"):
        await probe.execute(report, gate, directory, frozen)
    assert not directory.exists()
    monkeypatch.setenv("DEEPSEEK_API_KEY", "SYNTHETIC_NOT_REAL")
    directory.mkdir()
    with pytest.raises(FileExistsError):
        await probe.execute(report, gate, directory, frozen)


@pytest.mark.asyncio
async def test_offline_replay_binds_raw_data_and_never_constructs_network_client(prepared, monkeypatch):
    _, _, _, _ = prepared
    original = probe.ROOT / "data/real_acceptance/recorded"
    original.mkdir()
    inputs = full_inputs()
    prompt_path = probe.ROOT / "packages/prompts/screenplay_generate_v0_1.py"
    prompt_path.parent.mkdir(parents=True)
    prompt_path.write_text("SYNTHETIC_PROMPT_HASH")
    plan = {"input_sha256": probe.digest(inputs), "execution_plan": {"scenes": [{}, {}]},
        "implementation_sha256": {"packages/prompts/screenplay_generate_v0_1.py": probe.file_hash(prompt_path)},
        "prompt_version": f"{probe.prompt.PROMPT_ID}@{probe.prompt.PROMPT_VERSION}"}
    probe.write_private(original / "inputs.json", inputs)
    probe.write_private(original / "plan.json", plan)
    class DuplicatedEvidence(Provider):
        async def generate_json(self, **kwargs):
            raw = await super().generate_json(**kwargs)
            if len(self.calls) == 2:
                raw.blocks[1].source_span_ids *= 2
            return raw
    await probe.run_once(DuplicatedEvidence(RequestBudget(original / "budget.sqlite", **probe.LIMITS)),
                         original, inputs, plan, RequestBudget(original / "budget.sqlite", **probe.LIMITS))
    report = probe.ROOT / "replay-source.json"
    probe.write_private(report, {"evidence_directory": str(original.relative_to(probe.ROOT)),
        "frozen_sha256": {p.name: probe.file_hash(p) for p in original.iterdir()}})
    before = {p.name: p.read_bytes() for p in original.iterdir()}
    target = original.parent / "offline"
    _, replay_plan, _ = probe.prepare_replay(report, target)
    frozen = probe.ROOT / "offline-plan.json"
    probe.write_private(frozen, replay_plan)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    def forbidden(**kwargs):
        raise AssertionError("NO_NETWORK_CLIENT_IN_OFFLINE_REPLAY")
    monkeypatch.setattr(probe, "BoundedDeepSeekProvider", forbidden)
    summary = await probe.execute_replay(report, target, frozen)
    assert summary["model_calls"] == 0 and summary["replayed_responses"] == 2
    assert summary["status"] == "READY_CANDIDATE_NEEDS_CONTENT_REVIEW"
    assert summary["normalization_receipts"] == [{"scene_id": "scene:demo:0002",
        "response_call": 1, "block_ordinal": 2, "removed_count": 1}]
    assert {p.name: p.read_bytes() for p in original.iterdir()} == before
    with pytest.raises(FileExistsError):
        await probe.execute_replay(report, target, frozen)
    (original / "structured-generate-002.json").write_text("tampered")
    with pytest.raises(ValueError, match="REPLAY_SOURCE_EVIDENCE_CHANGED"):
        probe.prepare_replay(report, original.parent / "tampered-replay")


@pytest.mark.asyncio
async def test_replay_does_not_substitute_wrong_scene_or_provide_extra_repair():
    from packages.agent.screenplay_normalization import RawScreenplayScene, prepare_adapt_scene
    from tests.agent.test_vs1b import _inputs
    state, story, spans = _inputs()
    messages = prepare_adapt_scene(state, scene=story.scenes[0], structure=story,
        source_spans=spans, target_format="short_drama").messages
    provider = probe.RecordedResponseReplay([{"response": _raw().model_dump(),
        "prompt_version": "frozen", "stage": "ADAPT_SCENE"}])
    kwargs = {"messages": messages, "response_model": RawScreenplayScene,
              "prompt_version": "different", "stage": "ADAPT_SCENE"}
    with pytest.raises(ValueError, match="REPLAY_CALL_BINDING_MISMATCH"):
        await provider.generate_json(**kwargs)
    assert provider.calls == 0
    kwargs["prompt_version"] = "frozen"
    assert (await provider.generate_json(**kwargs)).source_scene_id == story.scenes[0].id
    with pytest.raises(ValueError, match="NO_ADDITIONAL_REPLAY_RESPONSES"):
        await provider.generate_json(**kwargs)

"""Isolated diagnostics cannot retry, mutate an old run, or publish a scene."""
import asyncio
import os
import json
from types import SimpleNamespace

import pytest

from packages.infra.bounded_llm import RequestBudget
from scripts import diagnose_saved_scene as probe
from tests.agent.test_vs1b import _inputs, _raw


class Provider:
    def __init__(self, budget, outcome=None):
        self.budget = budget
        self.outcome = outcome or _raw()
        self.calls = 0
        self.closed = False
        self.logger = SimpleNamespace(records=[])

    async def generate_json(self, **kwargs):
        self.budget.reserve(kwargs["messages"])
        self.calls += 1
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return self.outcome

    async def close(self):
        self.closed = True


@pytest.mark.asyncio
@pytest.mark.parametrize("outcome", [None, ValueError("SECRET_ERROR_BODY"), asyncio.CancelledError()])
@pytest.mark.skipif(os.name == 'nt', reason='POSIX private-file mode bits not expressible on Windows')
async def test_capture_is_once_private_and_preserves_failure(tmp_path, outcome):
    budget = RequestBudget(tmp_path / "budget.sqlite", **probe.LIMITS)
    provider = Provider(budget, outcome)
    args = (provider, tmp_path, {"messages": [{"role": "user", "content": "SECRET_PROMPT"}]},
            {"prompt_version": "test"}, budget)
    if isinstance(outcome, asyncio.CancelledError):
        with pytest.raises(asyncio.CancelledError):
            await probe.capture_once(*args)
    else:
        await probe.capture_once(*args)
    receipt = json.loads((tmp_path / "capture.json").read_text())
    assert provider.closed and provider.calls == 1
    assert receipt["budget"]["reserved_requests"] == 1 and receipt["published"] is False
    assert receipt["status"] == ("INCOMPLETE" if isinstance(outcome, asyncio.CancelledError) else
        "FAILED_NO_STRUCTURED_RESPONSE" if outcome else "STRUCTURED_RESPONSE_CAPTURED_NOT_ACCEPTED")
    for path in tmp_path.glob("*.json"):
        assert "SECRET" not in path.read_text() and path.stat().st_mode & 0o777 == 0o600
    original = (tmp_path / "capture.json").read_bytes()
    with pytest.raises(FileExistsError):
        await probe.capture_once(*args)
    assert provider.calls == 1 and (tmp_path / "capture.json").read_bytes() == original


@pytest.fixture
def saved(tmp_path, monkeypatch):
    state, story, spans = _inputs()
    snapshot = {"accepted_structure": story.model_dump(mode="json")}
    payload = {"snapshot": snapshot, "state": state.model_dump(mode="json"),
        "spans": [s.model_dump(mode="json") for s in spans],
        "generation": {"binding": {"structure_artifact_id": "structure:demo:1", "target_format": "short_drama"}}}
    result = {"outcome": "FAILED", "candidate": None, "failed_scene_id": story.scenes[0].id}
    session = SimpleNamespace(checkpoint=lambda: {"payload": payload}, generation_result=lambda: result)
    directory = tmp_path / "old"
    directory.mkdir()
    (directory / "chapters.sqlite").write_text("SYNTHETIC_SQLITE_PLACEHOLDER")
    (directory / "manifest.json").write_text(json.dumps({"project_id": state.project_id,
        "run_id": state.run_id, "source_sha256": "a" * 64}))
    (directory / "provider-profile.json").write_text(json.dumps({"provider": "fake"}))
    report = tmp_path / "report.json"
    report.write_text(json.dumps({"evidence_directory": "old", "frozen_sha256": {
        p.name: probe.file_hash(p) for p in directory.iterdir()}}))
    def store(path, *, read_only):
        assert read_only is True and path == directory / "chapters.sqlite"
        return SimpleNamespace(load=lambda **kwargs: (session, 13))
    monkeypatch.setattr(probe, "ROOT", tmp_path)
    monkeypatch.setattr(probe, "ChapterCheckpointStore", store)
    return report, directory, result, payload


def test_inputs_read_only_and_same_message_preparation(saved):
    report, directory, _, payload = saved
    before = {p.name: p.read_bytes() for p in directory.iterdir()}
    inputs = probe.read_inputs(report)
    assert inputs["revision"] == 13 and inputs["structure"] == payload["snapshot"]["accepted_structure"]
    assert inputs["spans"] == payload["spans"] and inputs["messages"]
    assert {p.name: p.read_bytes() for p in directory.iterdir()} == before
    (directory / "chapters.sqlite").write_text("changed")
    with pytest.raises(ValueError, match="OLD_EVIDENCE_CHANGED"):
        probe.read_inputs(report)


def ready_candidate(saved):
    report, directory, result, payload = saved
    result.update(outcome="READY_CANDIDATE", candidate={"saved": True}, failed_scene_id=None)
    data = json.loads(report.read_text())
    data["execution"] = {"published": False}
    report.write_text(json.dumps(data))
    return report, directory, result, payload


def test_explicit_candidate_selection_does_not_relax_default_failure_guard(saved):
    report, directory, _, payload = ready_candidate(saved)
    before = {p.name: p.read_bytes() for p in directory.iterdir()}
    scene_id = payload["snapshot"]["accepted_structure"]["scenes"][0]["id"]
    with pytest.raises(ValueError, match="FAILED_UNPUBLISHED"):
        probe.read_inputs(report)
    inputs = probe.read_inputs(report, scene_id=scene_id)
    assert inputs["scene_id"] == scene_id and inputs["spans"] == payload["spans"]
    assert before == {p.name: p.read_bytes() for p in directory.iterdir()}


@pytest.mark.parametrize("damage", ["published", "missing_publication", "failed", "no_candidate", "wrong_scene", "review"])
def test_explicit_candidate_selection_rejects_unapproved_context(saved, damage):
    report, _, result, payload = ready_candidate(saved)
    scene_id = payload["snapshot"]["accepted_structure"]["scenes"][0]["id"]
    data = json.loads(report.read_text())
    if damage == "published":
        data["execution"]["published"] = True
    elif damage == "missing_publication":
        data.pop("execution")
    elif damage == "failed":
        result["outcome"] = "FAILED"
    elif damage == "no_candidate":
        result["candidate"] = None
    elif damage == "wrong_scene":
        scene_id = "scene:other:9999"
    else:
        payload["snapshot"]["accepted_structure"]["dialogues"][0]["review_status"] = "PENDING"
    report.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="REQUIRED|NOT_FOUND|UNRESOLVED_REVIEW"):
        probe.read_inputs(report, scene_id=scene_id)


def test_narrative_manifest_profile_is_frozen_without_network(saved):
    report, directory, _, payload = ready_candidate(saved)
    (directory / "provider-profile.json").unlink()
    path = directory / "manifest.json"
    manifest = json.loads(path.read_text())
    manifest.update(model={"base_url": "https://api.deepseek.com", "fast_model": "deepseek-chat",
                           "quality_model": "deepseek-chat"}, limits={"max_output_tokens": 8192})
    path.write_text(json.dumps(manifest))
    data = json.loads(report.read_text())
    data["frozen_sha256"] = {p.name: probe.file_hash(p) for p in directory.iterdir()}
    report.write_text(json.dumps(data))
    scene_id = payload["snapshot"]["accepted_structure"]["scenes"][0]["id"]
    profile = probe.read_inputs(report, scene_id=scene_id)["provider_profile"]
    assert profile["max_output_tokens"] == 8192 and profile["stream"] is False
    assert profile["endpoint_sha256"] == "a34e2a4708ed1c61008a151688838dcf1c44d4e7f08054633e72ba7c0b16cfc1"
    (directory / "provider-profile.json").write_text("{}")
    with pytest.raises(ValueError, match="PROVIDER_PROFILE_NOT_FROZEN"):
        probe.read_inputs(report, scene_id=scene_id)


@pytest.mark.parametrize("missing", ["manifest.json", "chapters.sqlite"])
def test_read_inputs_rejects_unfrozen_required_files(saved, missing):
    report, _, _, _ = saved
    data = json.loads(report.read_text())
    data["frozen_sha256"].pop(missing)
    report.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="REQUIRED_INPUTS_NOT_FROZEN"):
        probe.read_inputs(report)


@pytest.mark.parametrize("mutation", ["not_failed", "published", "review_pending"])
def test_invalid_context_has_no_model(saved, mutation):
    report, _, result, payload = saved
    if mutation == "not_failed":
        result["outcome"] = "READY_CANDIDATE"
    elif mutation == "published":
        result["candidate"] = {}
    else:
        payload["snapshot"]["accepted_structure"]["dialogues"][0]["review_status"] = "PENDING"
    with pytest.raises(ValueError, match="FAILED_UNPUBLISHED|UNRESOLVED_REVIEW"):
        probe.read_inputs(report)


@pytest.mark.asyncio
@pytest.mark.skipif(os.name == 'nt', reason='POSIX private-file mode bits not expressible on Windows')
async def test_preflight_and_existing_directory_block_paid_calls(saved, monkeypatch):
    report, _, _, _ = saved
    inputs = probe.read_inputs(report)
    directory = probe.ROOT / "data/real_acceptance/probe"
    directory.parent.mkdir(parents=True)
    plan_path = probe.ROOT / "plan.json"
    monkeypatch.setattr(probe, "plan_for", lambda *args: {"fixed": True})
    plan_path.write_text(json.dumps({"fixed": False}))
    with pytest.raises(ValueError, match="FROZEN_DIAGNOSTIC_PLAN_CHANGED"):
        await probe.execute(report, directory, plan_path)
    assert not directory.exists()
    plan_path.write_text(json.dumps({"fixed": True}))
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    with pytest.raises(ValueError, match="REAL_MODEL_KEY_REQUIRED"):
        await probe.execute(report, directory, plan_path)
    assert not directory.exists()
    monkeypatch.setenv("DEEPSEEK_API_KEY", "TEST_NOT_REAL")
    def factory(**kwargs):
        provider = Provider(kwargs["budget"])
        provider.scene_resume_identity = lambda: {"provider": "different"}
        return provider
    monkeypatch.setattr(probe, "BoundedDeepSeekProvider", factory)
    with pytest.raises(ValueError, match="FROZEN_PROVIDER_PROFILE_CHANGED"):
        await probe.execute(report, directory, plan_path)
    assert directory.stat().st_mode & 0o777 == 0o700
    assert RequestBudget(directory / "budget.sqlite", **probe.LIMITS).status()["reserved_requests"] == 0
    assert json.loads((directory / "inputs.json").read_text()) == inputs
    with pytest.raises(FileExistsError):
        await probe.execute(report, directory, plan_path)


@pytest.fixture
def captured(saved):
    report, _, _, _ = saved
    inputs = probe.read_inputs(report)
    directory = probe.ROOT / "capture"
    directory.mkdir()
    plan = {"input_sha256": probe.digest(inputs), "prompt_version": "old-version"}
    probe.write_private(directory / "inputs.json", inputs)
    probe.write_private(directory / "plan.json", plan)
    probe.write_private(directory / "capture.json", {
        "status": "STRUCTURED_RESPONSE_CAPTURED_NOT_ACCEPTED", "plan_sha256": probe.digest(plan)})
    raw = _raw()
    raw.blocks[0].source_span_ids = []
    probe.write_private(directory / "structured-diagnose-001.json", {"response": raw.model_dump(),
        "prompt_version": "old-version", "stage": "ADAPT_SCENE", "published": False,
        "status": "UNNORMALIZED_MODEL_OUTPUT"})
    normalizer = probe.ROOT / "packages/agent/screenplay_normalization.py"
    normalizer.parent.mkdir(parents=True)
    normalizer.write_text("SYNTHETIC_HASH_PLACEHOLDER")
    return directory


def test_offline_replay_preserves_raw_and_has_no_model_or_repair(captured, monkeypatch):
    def forbidden(**kwargs):
        raise AssertionError("REPLAY_MUST_NOT_CONSTRUCT_PROVIDER")
    monkeypatch.setattr(probe, "BoundedDeepSeekProvider", forbidden)
    before = {p.name: p.read_bytes() for p in captured.iterdir()}
    result = probe.replay(captured)
    assert result["error_code"] == "VS1B_BLOCK_EVIDENCE_REQUIRED" and result["block_ordinal"] == 1
    assert result["model_calls"] == 0 and result["complete_chapter_candidate"] is None
    assert {p.name: p.read_bytes() for p in captured.iterdir()} == before


@pytest.mark.parametrize("target", ["inputs.json", "plan.json", "capture.json", "structured-diagnose-001.json"])
def test_replay_rejects_mismatched_provenance(captured, target):
    path = captured / target
    data = json.loads(path.read_text())
    if target == "inputs.json":
        data["revision"] += 1
    elif target == "plan.json":
        data["prompt_version"] = "changed"
    elif target == "capture.json":
        data["status"] = "INCOMPLETE"
    else:
        data["prompt_version"] = "changed"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="BINDING_INVALID"):
        probe.replay(captured)


def test_synthetic_supported_title_replay_derives_and_verifies(captured):
    path = captured / "structured-diagnose-001.json"
    data = json.loads(path.read_text())
    heading = data["response"]["blocks"][0]
    heading.update(transformation_type="ADDITION", rationale="SYNTHETIC accepted metadata formatting")
    path.write_text(json.dumps(data))
    result = probe.replay(captured)
    assert result["status"] == "LOCAL_VERIFY_PASSED"
    assert result["published"] is False and result["model_calls"] == 0


@pytest.mark.asyncio
async def test_safe_error_detail_reaches_single_scene_failure():
    from packages.agent.single_scene_execution import execute_single_scene
    from tests.agent.test_vs1b import RecordingFakeProvider
    state, story, spans = _inputs()
    state.structure_artifact_id = "structure:demo:1"
    raw = _raw()
    raw.blocks[0].source_span_ids = []
    provider = RecordingFakeProvider(raw)
    result = await execute_single_scene(provider, story, spans, state=state,
        structure_artifact_id=state.structure_artifact_id, scene_id=story.scenes[0].id,
        target_format="short_drama")
    assert result.outcome == "FAILED" and result.candidate is None and len(provider.calls) == 1
    error = result.state.errors[-1]
    assert error.code == "VS1B_BLOCK_EVIDENCE_REQUIRED"
    assert error.detail["block_ordinal"] == 1 and "private" not in error.model_dump_json()

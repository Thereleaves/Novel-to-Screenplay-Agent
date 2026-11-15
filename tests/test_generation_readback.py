"""Synthetic online-file envelopes; these are not real model acceptance claims."""
from dataclasses import asdict

import pytest
from fastapi.testclient import TestClient

from packages.agent.multi_scene_plan import build_multi_scene_plan
from packages.agent.state import AgentState
from packages.domain import SourceSpan, StoryStructure
from scripts import check_saved_chapter_generation as generate
from scripts import serve_generation_readback as reader
from tests.test_replay_readback import NoCostBudget, hashes, write
from tests.test_saved_chapter_generation import Provider, full_inputs


@pytest.fixture
async def evidence(tmp_path):
    directory = tmp_path / "data/real_acceptance/online-file"
    parent = directory.with_name("parent")
    gate = directory.with_name("gate")
    for d in (directory, parent, gate):
        d.mkdir(parents=True)
    (parent / "browser").mkdir()
    write(parent / "browser/fixture.json", {"synthetic": True})
    parent_report = tmp_path / "parent.json"
    write(parent_report, {"evidence_directory": str(parent.relative_to(tmp_path)),
        "frozen_sha256": {"browser/fixture.json": reader.file_hash(parent / "browser/fixture.json")}})
    prompt = f"{generate.prompt.PROMPT_ID}@{generate.prompt.PROMPT_VERSION}"
    write(gate / "plan.json", {"prompt_version": prompt})
    gate_report = tmp_path / "gate.json"
    write(gate_report, {"status": "PASSED_FIXED_SCENE_ENGINEERING_REVIEW_NOT_HUMAN_SIGNOFF",
        "evidence_directory": str(gate.relative_to(tmp_path)), "frozen_sha256": hashes(gate)})
    inputs = full_inputs()
    inputs["state"]["run_id"] = "run:demo:online-file"
    inputs["old_run_id"] = "run:demo:parent"
    plan = {"version": "accepted-chapter-generation-v1", "directory": str(directory.relative_to(tmp_path)),
        "published": False, "input_sha256": reader.digest(inputs), "prompt_version": prompt,
        "prior_result_sha256": reader.file_hash(parent_report), "gate_report_sha256": reader.file_hash(gate_report),
        "limits": {"max_requests": 3}, "execution_plan": asdict(build_multi_scene_plan(
            StoryStructure.model_validate(inputs["structure"]), [SourceSpan.model_validate(s) for s in inputs["spans"]],
            state=AgentState.model_validate(inputs["state"]),
            structure_artifact_id=inputs["state"]["structure_artifact_id"]))}
    write(directory / "inputs.json", inputs); write(directory / "plan.json", plan)
    receipt = await generate.run_once(Provider(NoCostBudget()), directory, inputs, plan, NoCostBudget())
    assert receipt["status"] == "READY_CANDIDATE_NEEDS_CONTENT_REVIEW"
    # Synthetic records for exercising the reader; the fixture never calls a model.
    receipt["provider_calls"] = [{"stage": "ADAPT_SCENE", "ok": True, "prompt_version": prompt}] * 2
    receipt["budget"] = {"reserved_requests": 2}
    write(directory / "receipt.json", receipt)
    report = tmp_path / "report.json"
    write(report, {"status": reader.STATUS, "published": False, "human_signoff": False,
        "evidence_directory": str(directory.relative_to(tmp_path)), "frozen_sha256": hashes(directory),
        "gate_result": "gate.json", "prior_evidence_checked": [
            {"report": "parent.json", "sha256": reader.file_hash(parent_report)}]})
    return tmp_path, report, directory, parent, gate


@pytest.mark.asyncio
async def test_online_file_readback_revalidates_without_writes_or_model(evidence, monkeypatch):
    root, report, directory, _, _ = evidence
    before = {str(p): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    view = await reader.load_view(report, root=root)
    assert "replay_source" not in view and view["snapshot"]["status"] == "SAVED_GENERATION"
    source = view["generation_source"]
    assert source["original_http_requests"] == source["response_count"] == 2
    assert source["model_calls"] == 0 and source["checkpoint_persisted"] is False
    assert source["human_signoff"] is False and source["parent_run_id"] == "run:demo:parent"
    assert view["generation_result"] == reader.read_json(directory / "result.json")
    token = "synthetic-local-readback-token-" * 2
    endpoint = "/experimental/chapters/generation-view"
    client = TestClient(reader.create_app(view, token, endpoint=endpoint))
    assert client.get(endpoint).status_code == 401
    headers = {"X-Chapter-Token": token}
    response = client.get(endpoint, headers=headers)
    assert response.status_code == 200 and response.json() == view
    assert response.headers["cache-control"] == "no-store" and token not in response.text
    view["snapshot"]["run_id"] = "changed"
    assert client.get(endpoint, headers=headers).json()["snapshot"]["run_id"] == "run:demo:online-file"
    for method in ("POST", "PATCH", "PUT", "DELETE"):
        assert client.request(method, endpoint, headers=headers, json={}).status_code == 403
    assert client.get("/experimental/chapters/replay-view", headers=headers).status_code == 404
    assert client.get("/openapi.json").status_code == 404
    assert {str(p): p.read_bytes() for p in root.rglob("*") if p.is_file()} == before


@pytest.mark.asyncio
@pytest.mark.parametrize("damage", ["bytes", "parent", "gate", "published", "human", "missing_scene", "outside",
    "raw", "scene", "rolebook", "warning", "partial", "run", "budget", "provider", "mode", "gate_status"])
async def test_reject_changed_provenance_and_corruption_even_after_container_rehash(evidence, damage):
    root, report, directory, parent, gate = evidence
    data = reader.read_json(report)
    receipt = reader.read_json(directory / "receipt.json")
    if damage == "bytes":
        (directory / "result.json").write_text("changed")
    elif damage == "parent":
        write(parent / "browser/fixture.json", {"changed": True})
    elif damage == "gate":
        write(gate / "plan.json", {"prompt_version": "different"})
    elif damage in {"published", "human"}:
        data["published" if damage == "published" else "human_signoff"] = True
    elif damage == "missing_scene":
        del data["frozen_sha256"]["verified-scene-002.json"]
    elif damage == "outside":
        data["frozen_sha256"]["../parent/browser/fixture.json"] = reader.file_hash(parent / "browser/fixture.json")
    elif damage in {"budget", "provider"}:
        if damage == "budget": receipt["budget"]["reserved_requests"] = 1
        else: receipt["provider_calls"][0]["stage"] = "FAKE"
        write(directory / "receipt.json", receipt); data["frozen_sha256"] = hashes(directory)
    elif damage in {"mode", "run", "gate_status"}:
        plan = reader.read_json(directory / "plan.json")
        if damage == "mode": plan["mode"] = "OFFLINE_REPLAY_REAL_RESPONSES"
        elif damage == "gate_status":
            g = reader.read_json(root / "gate.json"); g["status"] = "FAILED"; write(root / "gate.json", g)
            plan["gate_report_sha256"] = reader.file_hash(root / "gate.json")
        else:
            inputs = reader.read_json(directory / "inputs.json"); inputs["state"]["run_id"] = inputs["old_run_id"]
            write(directory / "inputs.json", inputs); plan["input_sha256"] = reader.digest(inputs)
        write(directory / "plan.json", plan); receipt["plan_sha256"] = reader.digest(plan)
        write(directory / "receipt.json", receipt); data["frozen_sha256"] = hashes(directory)
    else:
        name = "structured-generate-002.json" if damage == "raw" else "result.json"
        value = reader.read_json(directory / name)
        if damage == "raw": value["response"]["blocks"][0]["rationale"] = "Different raw metadata"
        elif damage == "scene": value["candidate"]["screenplay"]["scenes"][0]["blocks"][0]["rationale"] = "Changed"
        elif damage == "rolebook": value["candidate"]["rolebooks"][0]["scenes"][0]["core"]["lines"][0]["text"] = "Wrong"
        elif damage == "warning": value["candidate"]["validation"]["issues"] = []
        else: value["candidate"]["screenplay"]["scenes"].pop()
        write(directory / name, value)
        receipt["result_sha256"] = reader.file_hash(directory / "result.json")
        write(directory / "receipt.json", receipt); data["frozen_sha256"] = hashes(directory)
    write(report, data)
    with pytest.raises((ValueError, KeyError)):
        await reader.load_view(report, root=root)


def test_parent_nested_paths_cannot_escape(tmp_path):
    directory = tmp_path / "data/real_acceptance/parent"
    directory.mkdir(parents=True)
    outside = tmp_path / "outside.json"; write(outside, {"secret": "synthetic"})
    report = tmp_path / "report.json"
    write(report, {"evidence_directory": str(directory.relative_to(tmp_path)),
        "frozen_sha256": {"../../../outside.json": reader.file_hash(outside)}})
    with pytest.raises(ValueError, match="INVALID_PARENT_FROZEN_PATH"):
        reader.bound_report(tmp_path, "report.json", reader.file_hash(report))


def test_unknown_route_cannot_reuse_authenticated_app():
    with pytest.raises(ValueError, match="UNKNOWN_READ_ONLY_ENDPOINT"):
        reader.create_app({}, "x" * 32, endpoint="/api/write")

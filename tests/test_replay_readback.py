"""Synthetic frozen fixtures only; never real model calls or human signoff."""
import json
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from scripts import check_saved_chapter_generation as generate
from scripts import serve_replay_readback as reader
from tests.test_saved_chapter_generation import Provider, full_inputs


class NoCostBudget:
    def reserve(self, messages):
        pass

    def status(self):
        return {"max_requests": 0, "reserved_requests": 0}


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")


def hashes(directory):
    return {p.name: reader.file_hash(p) for p in directory.iterdir() if p.is_file()}


@pytest.fixture
async def evidence(tmp_path):
    parent = tmp_path / "data/real_acceptance/online"
    replay = parent.with_name("offline")
    parent.mkdir(parents=True); replay.mkdir()
    inputs = full_inputs()
    inputs["state"]["run_id"] = "run:demo:online"
    write(parent / "inputs.json", inputs)
    await generate.run_once(Provider(NoCostBudget()), parent, inputs, {}, NoCostBudget())
    # Model an old failed online receipt with captured responses, not real evidence.
    failed = reader.read_json(parent / "result.json")
    failed.update(outcome="FAILED", candidate=None, failed_scene_id="scene:demo:0002",
                  error_code="VS1B_NORMALIZATION_FAILED", verified_scene_ids=["scene:demo:0001"])
    write(parent / "result.json", failed)
    parent_report = tmp_path / "parent.json"
    write(parent_report, {"status": "FAILED_ONLINE_GENERATION_NO_COMPLETE_CANDIDATE",
        "evidence_directory": str(parent.relative_to(tmp_path)), "frozen_sha256": hashes(parent)})
    responses = [reader.read_json(parent / f"structured-generate-{n:03d}.json") for n in (1, 2)]
    inputs = deepcopy(inputs)
    inputs["state"]["run_id"] = "run:demo:offline"
    plan = {"mode": "OFFLINE_REPLAY_REAL_RESPONSES", "max_http_requests": 0, "published": False,
        "input_sha256": reader.digest(inputs), "source_report_sha256": reader.file_hash(parent_report),
        "source_evidence_directory": str(parent.relative_to(tmp_path)),
        "captured_responses_sha256": reader.digest(responses)}
    write(replay / "inputs.json", inputs); write(replay / "plan.json", plan)
    receipt = await generate.run_once(generate.RecordedResponseReplay(responses), replay, inputs, plan, NoCostBudget())
    assert receipt["status"] == "READY_CANDIDATE_NEEDS_CONTENT_REVIEW"
    write(replay / "replay-summary.json", {"mode": plan["mode"], "model_calls": 0, "published": False,
        "replayed_responses": 2, "generation_receipt_sha256": reader.file_hash(replay / "receipt.json")})
    report = tmp_path / "replay.json"
    write(report, {"status": "PASSED_FIXED_FIXTURE_OFFLINE_ENGINEERING_REVIEW_NOT_ONLINE_OR_HUMAN_SIGNOFF",
        "evidence_directory": str(replay.relative_to(tmp_path)), "published": False, "human_signoff": False,
        "frozen_sha256": hashes(replay), "prior_evidence_checked": [
            {"report": "parent.json", "sha256": reader.file_hash(parent_report)}]})
    return tmp_path, report, replay, parent


@pytest.mark.asyncio
async def test_validated_read_only_view_keeps_files_and_does_not_call_model(evidence, monkeypatch):
    root, report, directory, parent = evidence
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    view = await reader.load_view(report, root=root)
    assert view["snapshot"]["status"] == "OFFLINE_REPLAY"
    assert view["snapshot"]["run_id"] == "run:demo:offline"
    assert view["replay_source"]["original_run_id"] == "run:demo:online"
    assert view["replay_source"]["checkpoint_persisted"] is False
    assert view["generation_result"] == reader.read_json(directory / "result.json")
    token = "synthetic-access-token-" * 3
    client = TestClient(reader.create_app(view, token))
    endpoint = "/experimental/chapters/replay-view"
    assert client.get(endpoint).status_code == 401
    assert client.get(endpoint, headers={"X-Chapter-Token": "bad"}).status_code == 401
    response = client.get(endpoint, headers={"X-Chapter-Token": token})
    assert response.status_code == 200 and response.json() == view
    assert response.headers["cache-control"] == "no-store"
    assert token not in response.text
    # App retains its validated value even if its caller mutates the input dict.
    view["snapshot"]["run_id"] = "changed"
    assert client.get(endpoint, headers={"X-Chapter-Token": token}).json()["snapshot"]["run_id"] == "run:demo:offline"
    for path in (endpoint, "/experimental/chapters/p/r/commands", "/experimental/chapters/p/r/source-text"):
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            assert client.request(method, path, headers={"X-Chapter-Token": token}, json={}).status_code == 403
    assert client.get("/openapi.json").status_code == 404
    assert {p: p.read_bytes() for p in root.rglob("*") if p.is_file()} == before
    assert reader.read_json(parent / "result.json")["outcome"] == "FAILED"


@pytest.mark.asyncio
@pytest.mark.parametrize("damage", ["bytes", "missing_scene", "parent", "published", "human", "outside", "run", "rolebook", "warnings", "raw", "partial"])
async def test_reader_fails_closed_for_changed_or_incomplete_bindings(evidence, damage):
    root, report, directory, parent = evidence
    data = reader.read_json(report)
    if damage == "bytes":
        (directory / "result.json").write_text("changed")
    elif damage == "parent":
        (parent / "result.json").write_text("changed")
    elif damage == "missing_scene":
        del data["frozen_sha256"]["verified-scene-002.json"]
    elif damage in {"published", "human"}:
        data["published" if damage == "published" else "human_signoff"] = True
    elif damage == "outside":
        data["frozen_sha256"]["../online/inputs.json"] = reader.file_hash(parent / "inputs.json")
    else:
        name = "inputs.json" if damage == "run" else "structured-generate-002.json" if damage == "raw" else "result.json"
        value = reader.read_json(directory / name)
        if damage == "run":
            value["state"]["run_id"] = "run:demo:online"
        elif damage == "raw":
            value["response"]["blocks"][1]["text"] = "not the original response"
        elif damage == "rolebook":
            value["candidate"]["rolebooks"][0]["scenes"][0]["core"]["lines"][0]["text"] = "wrong"
        elif damage == "warnings":
            value["candidate"]["validation"]["issues"] = []
        else:
            value["candidate"]["screenplay"]["scenes"].pop()
        write(directory / name, value)
        # Rehashing only the artifact does not repair its other frozen bindings.
        data["frozen_sha256"][name] = reader.file_hash(directory / name)
    write(report, data)
    with pytest.raises((ValueError, KeyError)):
        await reader.load_view(report, root=root)


def test_server_requires_strong_printable_token():
    for token in ("", "short", "中" * 33, "x" * 32 + "\n"):
        with pytest.raises(ValueError, match="STRONG_TOKEN"):
            reader.create_app({}, token)


@pytest.mark.asyncio
@pytest.mark.parametrize("damage", ["rolebook", "warnings", "scene"])
async def test_rebuild_rejects_semantic_corruption_even_after_container_hashes_are_updated(evidence, damage):
    root, report, directory, _ = evidence
    result = reader.read_json(directory / "result.json")
    if damage == "rolebook":
        result["candidate"]["rolebooks"][0]["scenes"][0]["core"]["lines"][0]["text"] = "wrong"
    elif damage == "warnings":
        result["candidate"]["validation"]["issues"] = []
    else:
        result["candidate"]["screenplay"]["scenes"][0]["blocks"][1]["text"] = "wrong"
    write(directory / "result.json", result)
    receipt = reader.read_json(directory / "receipt.json")
    receipt["result_sha256"] = reader.file_hash(directory / "result.json")
    write(directory / "receipt.json", receipt)
    summary = reader.read_json(directory / "replay-summary.json")
    summary["generation_receipt_sha256"] = reader.file_hash(directory / "receipt.json")
    write(directory / "replay-summary.json", summary)
    data = reader.read_json(report); data["frozen_sha256"] = hashes(directory); write(report, data)
    with pytest.raises(ValueError, match="CANDIDATE_REVALIDATION"):
        await reader.load_view(report, root=root)

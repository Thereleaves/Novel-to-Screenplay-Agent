"""Opt-in frozen real evidence checks; never invokes a provider or writes originals."""
import os
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from scripts import serve_reviewed_candidate as reader
from tests.test_replay_readback import write


@pytest.fixture
def evidence(tmp_path):
    supplied = os.environ.get("REVIEWED_CANDIDATE_REPORT")
    if not supplied:
        pytest.skip("requires local frozen real evidence")
    report = Path(supplied)
    data = reader.read_json(report)
    for relative in (data["evidence_directory"], data["first_scene_trial"]):
        shutil.copytree(reader.ROOT / relative, tmp_path / relative)
    target = tmp_path / "report.json"
    shutil.copyfile(report, target)
    return tmp_path, target, tmp_path / data["evidence_directory"]


@pytest.mark.asyncio
async def test_real_candidate_readonly_api(evidence, monkeypatch):
    root, report, _ = evidence
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    before = {str(p): reader.file_hash(p) for p in root.rglob("*") if p.is_file()}
    view = await reader.load_view(report, root=root)
    assert len(view["generation_result"]["candidate"]["screenplay"]["scenes"]) == 5
    assert len(view["generation_result"]["candidate"]["rolebooks"]) == 3
    assert view["model_calls"] == 0 and view["published"] is False
    assert view["checkpoint_persisted"] is False
    assert "parent_run_id" not in view
    token = "test-only-not-a-production-token-123456"
    endpoint = "/experimental/chapters/generation-view"
    with TestClient(reader.create_app(view, token, endpoint=endpoint)) as client:
        assert client.get(endpoint).status_code == 401
        assert client.get(endpoint, headers={"X-Chapter-Token": "wrong"}).status_code == 401
        headers = {"X-Chapter-Token": token}
        response = client.get(endpoint, headers=headers)
        assert response.status_code == 200 and response.json() == view
        assert response.headers["cache-control"] == "no-store"
        assert token not in response.text
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            assert client.request(method, endpoint, headers=headers).status_code == 403
        assert client.get("/openapi.json").status_code == 404
    assert before == {str(p): reader.file_hash(p) for p in root.rglob("*") if p.is_file()}


@pytest.mark.asyncio
@pytest.mark.parametrize("damage", ["bytes", "review", "result", "published", "human", "prefix"])
async def test_damaged_candidate_refused(evidence, damage):
    root, report, directory = evidence
    data = reader.read_json(report)
    if damage in {"published", "human"}:
        data["published" if damage == "published" else "human_signoff"] = True
    elif damage == "bytes":
        write(directory / "result.json", {"corrupt": True})
    elif damage == "prefix":
        write(root / data["first_scene_trial"] / "scene-01.json", {"corrupt": True})
    else:
        name = "review-01.json" if damage == "review" else "result.json"
        value = reader.read_json(directory / name)
        if damage == "review":
            value["decisions"] = []
        else:
            value["candidate"]["screenplay"]["scenes"][0]["blocks"][0]["text"] = "tampered"
        write(directory / name, value)
        data["frozen_sha256"][name] = reader.file_hash(directory / name)
    write(report, data)
    with pytest.raises((ValueError, KeyError)):
        await reader.load_view(report, root=root)

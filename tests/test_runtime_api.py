"""A/C Runtime 契约 HTTP 接口测试（成员 C）。

覆盖五个端点：结构快照、原文证据 spans、接受台词复核（重放/409/422 语义）、
显式 resume（202/409）、当前有效产物 results。
"""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from apps.api.config import settings
from apps.api.deps import get_db
from apps.api.main import app
from apps.api.routers import runtime
from packages.agent import AgentState
from packages.storage.artifacts import save_artifact
from packages.storage.db import Base
from packages.storage.models import AgentRun, SourceDocument
from tests.test_review_acceptance_storage import (
    DECISION_ID,
    REVIEW_ID,
    _seed,
)


@pytest.fixture
def runtime_env(tmp_path, monkeypatch):
    """独立引擎 + FastClient 覆盖 + 预置 REVIEW run 与 structure/source artifacts。"""
    engine = create_engine(f"sqlite:///{tmp_path / 'runtime.db'}")
    Base.metadata.create_all(engine)
    data_dir = tmp_path / "artifacts"
    # 后台执行线程使用全局 get_session() 工厂；把全局引擎指向本测试的临时库，
    # 使生产链（resume 派发 → 后台 Session）与请求级 override 使用同一数据库。
    # 注意：TestClient 的 lifespan 会用 settings.database_url 再次 init_db，
    # 因此必须 monkeypatch settings 的 database_url，否则后台线程与请求会
    # 各自连接不同的数据库文件。
    db_url = f"sqlite:///{(tmp_path / 'runtime.db').as_posix()}"
    patched = replace(settings, project_data_dir=str(data_dir), database_url=db_url)
    # main.py 与 runtime.py 都是 from-import 绑定；两个命名空间都要 patch，
    # 否则 TestClient lifespan 会用旧 settings 把全局引擎重置回 conftest 的 test.db
    monkeypatch.setattr(runtime, "settings", patched)
    import apps.api.main as api_main

    monkeypatch.setattr(api_main, "settings", patched)
    # lifespan 每次进入都会 init_db(settings.database_url)，把全局引擎重置到
    # conftest 的 test.db，导致后台线程与请求各连一个库。测试里禁止 lifespan
    # 重复初始化：数据库由本 fixture 统一初始化一次。
    monkeypatch.setattr(api_main, "init_db", lambda _url: None)
    from packages.storage import db as storage_db

    storage_db.init_db(db_url)
    state, structure = _seed(engine, tmp_path)
    with Session(engine) as session:
        session.add(SourceDocument(
            id="source:proj_demo:001",
            project_id="proj_demo",
            filename="demo.txt",
            sha256="x" * 64,
            text_path=str(tmp_path / "src" / "normalized.txt"),
            version=1,
        ))
        session.commit()
    # 源文档文件：normalized.txt + spans.json（按 sources.py 的命名规则）
    src_dir = tmp_path / "src"
    src_dir.mkdir(parents=True, exist_ok=True)
    (src_dir / "normalized.txt").write_text("巷口相遇。\n\n你来了。", encoding="utf-8")
    spans = [{"id": "src:doc:0:0", "document_id": "doc", "chapter_index": 0,
              "paragraph_index": 0, "original_text": "你来了。", "normalized_text": "你来了。"}]
    (src_dir / "spans.json").write_text(json.dumps(spans, ensure_ascii=False), encoding="utf-8")

    # 真实 structure artifact v1（save_artifact 会分配 v1 并写文件，覆盖 seed 索引行的引用一致性）
    with Session(engine) as session:
        from packages.storage.models import Artifact

        seeded = session.get(Artifact, "structure:proj_demo:v1")
        session.delete(seeded)
        session.commit()
        artifact = save_artifact(
            session, project_id="proj_demo", artifact_type="structure",
            data=structure, data_dir=data_dir,
        )
        assert artifact.id == "structure:proj_demo:v1"

    def override_db():
        session = Session(engine)
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_db
    yield {"engine": engine, "data_dir": data_dir, "state": state, "structure": structure}
    # 共享环境的收尾必须先于数据库释放和 monkeypatch 恢复，防止跨用例线程串扰。
    from apps.api import single_scene_runner

    assert single_scene_runner.drain_jobs(timeout=10.0), "background job did not settle"
    app.dependency_overrides.pop(get_db, None)
    engine.dispose()


def test_get_run_structure_snapshot(runtime_env):
    with TestClient(app) as client:
        resp = client.get("/api/runs/run:proj_demo:0001/structure")
    assert resp.status_code == 200
    body = resp.json()
    assert body["artifact_id"] == "structure:proj_demo:v1"
    assert body["version"] == 1
    assert body["structure"]["schema_version"] == "0.1"
    assert body["run_status"]["phase"] == "REVIEW"
    assert body["run_status"]["review_required"] is True


def test_get_run_structure_unknown_run_404(runtime_env):
    with TestClient(app) as client:
        resp = client.get("/api/runs/run:missing/structure")
    assert resp.status_code == 404
    assert resp.json()["detail"]["code"] == "RUN_NOT_FOUND"


def test_get_source_spans_validates_ownership(runtime_env):
    with TestClient(app) as client:
        ok = client.get("/api/projects/proj_demo/sources/source:proj_demo:001/spans")
        cross = client.get("/api/projects/proj_other/sources/source:proj_demo:001/spans")
    assert ok.status_code == 200
    assert ok.json()["spans"][0]["id"] == "src:doc:0:0"
    assert cross.status_code == 404
    assert cross.json()["detail"]["code"] == "PROJECT_NOT_FOUND"


def test_accept_review_confirms_and_updates_state(runtime_env):
    env = runtime_env
    payload = {
        "decision_id": DECISION_ID,
        "expected_structure_artifact_id": "structure:proj_demo:v1",
        "expected_speaker_id": "char:proj_demo:0002",
        "action": "CONFIRM",
    }
    with TestClient(app) as client:
        resp = client.post(f"/api/runs/run:proj_demo:0001/reviews/{REVIEW_ID}/accept", json=payload)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["replayed"] is False
    assert body["structure_artifact_id"] == "structure:proj_demo:v2"
    assert body["run_status"]["phase"] == "ADAPT"
    assert body["run_status"]["review_required"] is False

    # checkpoint 持久化 + 新结构 APPROVED
    with Session(env["engine"]) as session:
        row = session.get(AgentRun, "run:proj_demo:0001")
        state = AgentState.model_validate_json(row.checkpoint)
        assert state.structure_artifact_id == "structure:proj_demo:v2"
        from packages.storage.models import Artifact

        artifact = session.get(Artifact, "structure:proj_demo:v2")
        assert artifact is not None
        payload_json = json.loads(Path(artifact.path).read_text(encoding="utf-8"))
        assert payload_json["dialogues"][0]["review_status"] == "APPROVED"


def test_accept_review_replays_identical_request(runtime_env):
    payload = {
        "decision_id": DECISION_ID,
        "expected_structure_artifact_id": "structure:proj_demo:v1",
        "expected_speaker_id": "char:proj_demo:0002",
        "action": "CONFIRM",
    }
    with TestClient(app) as client:
        first = client.post(f"/api/runs/run:proj_demo:0001/reviews/{REVIEW_ID}/accept", json=payload)
        second = client.post(f"/api/runs/run:proj_demo:0001/reviews/{REVIEW_ID}/accept", json=payload)
    assert first.status_code == 200 and second.status_code == 200
    assert first.json()["replayed"] is False
    assert second.json()["replayed"] is True
    assert second.json()["structure_artifact_id"] == first.json()["structure_artifact_id"]


def test_accept_review_conflicting_body_same_decision_409(runtime_env):
    payload = {
        "decision_id": DECISION_ID,
        "expected_structure_artifact_id": "structure:proj_demo:v1",
        "expected_speaker_id": "char:proj_demo:0002",
        "action": "CONFIRM",
    }
    with TestClient(app) as client:
        client.post(f"/api/runs/run:proj_demo:0001/reviews/{REVIEW_ID}/accept", json=payload)
        conflict = dict(payload, action="REASSIGN_SPEAKER", to_character_id="char:proj_demo:0001")
        resp = client.post(f"/api/runs/run:proj_demo:0001/reviews/{REVIEW_ID}/accept", json=conflict)
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "DECISION_ID_CONFLICT"


def test_accept_review_stale_version_409(runtime_env):
    payload = {
        "decision_id": DECISION_ID,
        "expected_structure_artifact_id": "structure:proj_demo:v999",
        "expected_speaker_id": "char:proj_demo:0002",
        "action": "CONFIRM",
    }
    with TestClient(app) as client:
        resp = client.post(f"/api/runs/run:proj_demo:0001/reviews/{REVIEW_ID}/accept", json=payload)
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "STALE_STRUCTURE_VERSION"


def test_accept_review_requires_nonempty_structure_version(runtime_env):
    base = {
        "decision_id": DECISION_ID,
        "expected_speaker_id": "char:proj_demo:0002",
        "action": "CONFIRM",
    }
    with TestClient(app) as client:
        missing = client.post(
            f"/api/runs/run:proj_demo:0001/reviews/{REVIEW_ID}/accept", json=base,
        )
        empty = client.post(
            f"/api/runs/run:proj_demo:0001/reviews/{REVIEW_ID}/accept",
            json={**base, "expected_structure_artifact_id": ""},
        )
        whitespace = client.post(
            f"/api/runs/run:proj_demo:0001/reviews/{REVIEW_ID}/accept",
            json={**base, "expected_structure_artifact_id": "   "},
        )
    assert missing.status_code == 422
    assert empty.status_code == 422
    assert whitespace.status_code == 422
    with Session(runtime_env["engine"]) as session:
        assert session.get(AgentRun, "run:proj_demo:0001").checkpoint == runtime_env["state"].model_dump_json()


def test_accept_review_action_validation_422(runtime_env):
    base = {
        "decision_id": DECISION_ID,
        "expected_structure_artifact_id": "structure:proj_demo:v1",
        "expected_speaker_id": "char:proj_demo:0002",
    }
    with TestClient(app) as client:
        bad_action = client.post(
            f"/api/runs/run:proj_demo:0001/reviews/{REVIEW_ID}/accept",
            json=dict(base, action="DELETE_LINE"),
        )
        confirm_with_target = client.post(
            f"/api/runs/run:proj_demo:0001/reviews/{REVIEW_ID}/accept",
            json=dict(base, action="CONFIRM", to_character_id="char:proj_demo:0001"),
        )
        reassign_without_target = client.post(
            f"/api/runs/run:proj_demo:0001/reviews/{REVIEW_ID}/accept",
            json=dict(base, action="REASSIGN_SPEAKER"),
        )
    assert bad_action.status_code == 422
    assert bad_action.json()["detail"]["code"] == "INVALID_ACTION"
    assert confirm_with_target.status_code == 422
    assert confirm_with_target.json()["detail"]["code"] == "CONFIRM_FORBIDS_TARGET"
    assert reassign_without_target.status_code == 422
    assert reassign_without_target.json()["detail"]["code"] == "REASSIGN_REQUIRES_TARGET"


def test_resume_rejects_pending_reviews_and_wrong_phase(runtime_env):
    with TestClient(app) as client:
        resp = client.post("/api/runs/run:proj_demo:0001/resume")
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "REVIEWS_OUTSTANDING"


def test_resume_returns_202_when_adapt_pending(runtime_env, monkeypatch):
    # 这里只验证 HTTP 领取契约；生产派发由注入 fake Provider 的链路测试覆盖。
    from apps.api import single_scene_runner

    monkeypatch.setattr(single_scene_runner, "spawn_execution_job", lambda **_kwargs: True)
    # 先接受唯一 review，进入 ADAPT/PENDING
    payload = {
        "decision_id": DECISION_ID,
        "expected_structure_artifact_id": "structure:proj_demo:v1",
        "expected_speaker_id": "char:proj_demo:0002",
        "action": "CONFIRM",
    }
    with TestClient(app) as client:
        accept = client.post(f"/api/runs/run:proj_demo:0001/reviews/{REVIEW_ID}/accept", json=payload)
        assert accept.status_code == 200
        resume = client.post("/api/runs/run:proj_demo:0001/resume")
    assert resume.status_code == 202
    assert resume.json()["accepted"] is True
    assert resume.json()["run_status"]["phase"] == "ADAPT"
    assert resume.json()["run_status"]["status"] == "RUNNING"


def test_results_empty_until_materialized(runtime_env):
    with TestClient(app) as client:
        resp = client.get("/api/runs/run:proj_demo:0001/results")
    assert resp.status_code == 200
    body = resp.json()
    assert body["screenplay"] is None
    assert body["rolebooks"] == []
    assert body["run_status"]["phase"] == "REVIEW"

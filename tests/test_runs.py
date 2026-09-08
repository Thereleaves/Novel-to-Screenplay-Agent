"""agent_runs 持久化、checkpoint 往返与 RunStatus API 契约测试（成员 C）。"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from apps.api.main import app
from packages.agent import AgentError, AgentState, RunLifecycleStatus
from packages.domain import Phase, Task
from packages.storage import get_session, init_db, load_run, persist_run
from packages.storage.models import AgentRun


@pytest.fixture
def session(tmp_path):
    init_db(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    s = get_session()
    yield s
    s.close()


def make_state(**overrides: object) -> AgentState:
    data: dict[str, object] = {
        "run_id": "run:demo:0001",
        "project_id": "proj_demo",
        "source_artifact_id": "source:proj_demo:v1",
    }
    data.update(overrides)
    return AgentState.model_validate(data)


def test_persist_and_load_run_round_trip(session):
    state = make_state(
        phase=Phase.ANALYZE,
        task=Task.ATTRIBUTE_DIALOGUE,
        lifecycle_status=RunLifecycleStatus.RUNNING,
        progress=0.5,
    )
    persist_run(session, state)

    row = session.get(AgentRun, state.run_id)
    assert row.phase == "ANALYZE"
    assert row.task == "ATTRIBUTE_DIALOGUE"
    assert row.status == "RUNNING"
    assert row.error == ""

    restored = load_run(session, state.run_id)
    assert restored == state


def test_checkpoint_json_round_trip_preserves_state(session):
    state = make_state(
        phase=Phase.VERIFY,
        lifecycle_status=RunLifecycleStatus.RUNNING,
        retry_count={"adapt_scene": 1},
        prompt_versions={"adapt_scene": "0.1.0"},
        pending_review_ids=["review:1"],
    )
    persist_run(session, state)

    restored = load_run(session, state.run_id)
    assert restored == state
    assert restored.retry_count == {"adapt_scene": 1}
    assert restored.prompt_versions == {"adapt_scene": "0.1.0"}


def test_error_column_stores_latest_agent_error_json(session):
    error = AgentError(
        code="PROVIDER_UNAVAILABLE",
        message="Provider unavailable.",
        phase=Phase.ANALYZE,
        retryable=False,
    )
    state = make_state(lifecycle_status=RunLifecycleStatus.FAILED, errors=[error])
    persist_run(session, state)

    row = session.get(AgentRun, state.run_id)
    assert row.status == "FAILED"
    assert AgentError.model_validate_json(row.error) == error


def test_load_missing_run_raises_key_error(session):
    with pytest.raises(KeyError):
        load_run(session, "run:nope")


def test_run_status_api_contract():
    with TestClient(app) as client:
        pid = client.post("/api/projects", json={"name": "运行契约"}).json()["id"]
        client.post(
            f"/api/projects/{pid}/sources",
            data={"text": "第一章 初遇\n\n林澈和苏晚在巷口相遇。", "filename": "ch1.txt"},
        )

        resp = client.post(f"/api/projects/{pid}/runs/analyze")
        assert resp.status_code == 201
        body = resp.json()

        # 契约：RunStatus 字段集固定，不额外夹带 DB 内部字段
        assert set(body.keys()) == {
            "run_id",
            "project_id",
            "phase",
            "task",
            "status",
            "progress",
            "review_required",
            "result_artifact_id",
            "error",
        }
        assert body["project_id"] == pid
        assert body["phase"] == "ANALYZE"
        assert body["status"] == "RUNNING"
        assert body["task"] is None
        assert body["review_required"] is False
        assert body["error"] is None
        assert body["result_artifact_id"] == f"src:{pid}:001"
        assert body["run_id"].startswith(f"run:{pid}:")

        # GET 契约：返回同一 RunStatus
        got = client.get(f"/api/runs/{body['run_id']}")
        assert got.status_code == 200
        assert got.json() == body


def test_analyze_run_requires_source():
    with TestClient(app) as client:
        pid = client.post("/api/projects", json={"name": "无源文档"}).json()["id"]
        resp = client.post(f"/api/projects/{pid}/runs/analyze")
        assert resp.status_code == 409


def test_analyze_run_unknown_project_404():
    with TestClient(app) as client:
        resp = client.post("/api/projects/nope/runs/analyze")
        assert resp.status_code == 404


def test_get_run_unknown_404():
    with TestClient(app) as client:
        resp = client.get("/api/runs/run:missing")
        assert resp.status_code == 404

"""Runtime 接口 OpenAPI 响应契约测试（C/D Issue 验收标准）。

验收点：
- 五个成功响应的 schema 均非空且为具名模型（不得是 ``{}``）；
- schema 引用共享契约类型（StoryStructure / SourceSpan / RunStatus）；
- 真实响应可通过声明模型校验（字段集与声明一致）；
- ``POST /resume`` 保持 202 状态码。
"""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from apps.api import single_scene_runner
from apps.api.main import app
from apps.api.routers.runtime import (
    AcceptReviewResponse,
    ResumeAcceptedResponse,
    RunResultsResponse,
    SourceSpansResponse,
    StructureSnapshotResponse,
)
from packages.storage.artifacts import save_artifact
from tests.test_runtime_api import runtime_env  # noqa: F401  复用 fixture


@pytest.fixture(autouse=True)
def _no_production_dispatch(monkeypatch):
    """本文件只检验 HTTP/OpenAPI schema，显式注入不执行的派发器。

    生产后台派发与原子发布由
    ``tests/integration/test_single_scene_runtime_chain.py`` 与
    ``test_single_scene_claim_and_error_safety.py`` 覆盖（真实执行）。此处屏蔽
    是为了让 202 断言只依赖 HTTP 契约，不依赖后台线程时序——修复全量运行中
    该用例偶发 409 的根因（后台任务跨用例存活）。
    """
    monkeypatch.setattr(
        single_scene_runner, "spawn_execution_job", lambda **_kwargs: True
    )


def test_five_endpoints_declare_non_empty_success_schemas():
    spec = app.openapi()
    expectations = {
        ("get", "/api/runs/{run_id}/structure"): "StructureSnapshotResponse",
        ("get", "/api/projects/{project_id}/sources/{source_id}/spans"): "SourceSpansResponse",
        ("post", "/api/runs/{run_id}/reviews/{review_id}/accept"): "AcceptReviewResponse",
        ("post", "/api/runs/{run_id}/resume"): "ResumeAcceptedResponse",
        ("get", "/api/runs/{run_id}/results"): "RunResultsResponse",
    }
    schemas = spec["components"]["schemas"]
    for (method, path), model_name in expectations.items():
        operation = spec["paths"][path][method]
        status_code = "202" if path.endswith("/resume") else "200"
        schema = operation["responses"][status_code]["content"]["application/json"]["schema"]
        assert schema == {"$ref": f"#/components/schemas/{model_name}"}, path
        assert schemas[model_name].get("properties"), f"{model_name} must not be empty"
        # schema 名不得为空对象（Issue 问题陈述中的原始缺陷）
        assert schemas[model_name]["properties"] != {}, path


def test_response_schemas_reference_shared_contract_types():
    schemas = app.openapi()["components"]["schemas"]
    assert "StoryStructure" in schemas
    assert "SourceSpan" in schemas
    assert "RunStatus" in schemas
    flat_structure = json.dumps(schemas["StructureSnapshotResponse"])
    assert "StoryStructure" in flat_structure
    assert "RunStatus" in flat_structure
    flat_spans = json.dumps(schemas["SourceSpansResponse"])
    assert "SourceSpan" in flat_spans
    # results 的产物包装声明明确字段，不用 Any 掩盖
    envelope = schemas["ArtifactEnvelope"]
    assert set(envelope["properties"]) == {
        "artifact_id", "type", "version", "schema_version", "content",
    }


def test_resume_keeps_202_status(runtime_env):  # noqa: F811
    payload = {
        "decision_id": "decision:proj_demo:0042",
        "expected_structure_artifact_id": "structure:proj_demo:v1",
        "expected_speaker_id": "char:proj_demo:0002",
        "action": "CONFIRM",
    }
    with TestClient(app) as client:
        accept = client.post(
            "/api/runs/run:proj_demo:0001/reviews/line:scene:proj_demo:0001:0002/accept",
            json=payload,
        )
        assert accept.status_code == 200
        resume = client.post("/api/runs/run:proj_demo:0001/resume")
    assert resume.status_code == 202
    body = ResumeAcceptedResponse.model_validate(resume.json())
    assert body.accepted is True


def test_real_responses_validate_through_declared_models(runtime_env):  # noqa: F811
    with TestClient(app) as client:
        structure = client.get("/api/runs/run:proj_demo:0001/structure")
        spans = client.get("/api/projects/proj_demo/sources/source:proj_demo:001/spans")
        results = client.get("/api/runs/run:proj_demo:0001/results")

    StructureSnapshotResponse.model_validate(structure.json())
    SourceSpansResponse.model_validate(spans.json())
    RunResultsResponse.model_validate(results.json())
    # 未就绪语义：screenplay/validation 为 null，rolebooks 为空列表
    results_body = results.json()
    assert results_body["screenplay"] is None
    assert results_body["rolebooks"] == []
    assert results_body["validation"] is None


def test_accept_response_validates_through_declared_model(runtime_env):  # noqa: F811
    payload = {
        "decision_id": "decision:proj_demo:0007",
        "expected_structure_artifact_id": "structure:proj_demo:v1",
        "expected_speaker_id": "char:proj_demo:0002",
        "action": "CONFIRM",
    }
    with TestClient(app) as client:
        resp = client.post(
            "/api/runs/run:proj_demo:0001/reviews/line:scene:proj_demo:0001:0002/accept",
            json=payload,
        )
    assert resp.status_code == 200
    body = AcceptReviewResponse.model_validate(resp.json())
    assert body.replayed is False
    assert body.structure_artifact_id == "structure:proj_demo:v2"


def test_materialized_screenplay_content_is_model_validated(runtime_env, tmp_path):  # noqa: F811
    """物化产物内容必须通过其 Domain 类型校验，坏内容返回 500 而非静默透传。"""
    env = runtime_env
    engine = env["engine"]
    with Session(engine) as session:
        bad = save_artifact(
            session, project_id="proj_demo", artifact_type="screenplay",
            data={"not": "a canonical screenplay"}, data_dir=env["data_dir"],
        )
        from packages.agent import AgentState
        from packages.storage.models import AgentRun

        run_row = session.get(AgentRun, "run:proj_demo:0001")
        state = AgentState.model_validate_json(run_row.checkpoint)
        updated = state.model_copy(
            deep=True, update={"screenplay_artifact_id": bad.id}
        )
        run_row.checkpoint = updated.model_dump_json()
        session.commit()

    with TestClient(app) as client:
        resp = client.get("/api/runs/run:proj_demo:0001/results")
    assert resp.status_code == 500
    assert resp.json()["detail"]["code"] == "ARTIFACT_CONTENT_INVALID"

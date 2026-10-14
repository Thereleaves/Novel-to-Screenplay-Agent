"""单场景领取一致性与异常脱敏回归（成员 C，PR #40 必修一/二/三）。

对照 A 的 `C_PR40_FIX_GUIDANCE_2026-10-09.md`：

- 领取一致性：resume 只读一次 checkpoint 原串并以其为 CAS 基线；读取与条件
  更新之间注入的新复核不得被覆盖，且不得派发任务或调用模型。
- 异常脱敏：Provider 工厂失败、输入解析失败、失败清理自身失败时，合成敏感
  标记不得出现在日志、持久化 checkpoint 或 HTTP 错误里；无半套产物。
- 收尾：派发失败/被拒时条件化还原，run 不永久停在 RUNNING；取消完成可行
  的条件化清理并继续传播。

测试使用 synthetic 素材、test-only fake Provider 与临时数据库；无真实模型调用。
"""
from __future__ import annotations

import asyncio
import json
import logging
import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from apps.api import single_scene_runner
from apps.api.main import app
from packages.agent import AgentError, AgentState, RunLifecycleStatus
from packages.agent.single_scene_execution import SingleSceneExecutionResult
from packages.domain import Phase, ValidationIssue, ValidationSeverity
from packages.storage import single_scene_runtime as storage_rt
from packages.storage.models import AgentRun, Artifact, Project, SourceDocument
from packages.storage.runs import load_run
from tests.integration.test_runtime_single_scene_acceptance import (  # noqa: F401
    _raw_scene,
    joint_env,
)
from tests.integration.test_single_scene_runtime_chain import (
    RUN_ID,
    CountingFakeProvider,
    GatedFakeProvider,
    _accept_review,
    _resume_via_http,
    _wait_for_job_settled,
)
from tests.test_runtime_api import runtime_env  # noqa: F401

# 合成敏感标记：任何路径（日志 / 持久化 / HTTP）都不允许出现它。
MARKER = "SENSITIVE-CANARY-9f3c1d"


@pytest.fixture(autouse=True)
def _isolate_and_drain_runner():
    """独立注册表，并在恢复 Provider/数据库之前等待本用例的后台任务结束。

    仅清空字典不够：线程仍可能继续访问下一用例的数据库配置。
    """
    single_scene_runner._ACTIVE_JOBS.clear()
    single_scene_runner.set_dispatcher(None)
    original_factory = single_scene_runner._default_provider_factory
    yield
    assert single_scene_runner.drain_jobs(timeout=10.0), "background job did not settle"
    single_scene_runner._ACTIVE_JOBS.clear()
    single_scene_runner.set_dispatcher(None)
    single_scene_runner._default_provider_factory = original_factory


def _checkpoint_blob(env) -> str:
    with Session(env["engine"]) as session:
        return session.get(AgentRun, RUN_ID).checkpoint


def _assert_no_marker(env, caplog) -> None:
    """日志与持久化 checkpoint 都不含敏感标记。"""
    assert MARKER not in caplog.text
    assert MARKER not in _checkpoint_blob(env)


def _artifact_ids(env, *types) -> list[str]:
    with Session(env["engine"]) as session:
        rows = session.scalars(
            select(Artifact).where(
                Artifact.project_id == "proj_demo", Artifact.type.in_(types)
            )
        ).all()
    return [row.id for row in rows]


# ---------------------------- 必修一：领取一致性 ----------------------------


def test_review_arriving_between_read_and_claim_is_not_overwritten(
    joint_env, monkeypatch  # noqa: F811
):
    """读取与领取之间写入新复核：请求据同一快照拒绝，不覆盖、不派发、零调用。

    注入点在"读取 checkpoint 原串"之前（第二个 Session 提交新复核），随即由
    被 patch 的读取函数返回改写后的真实值——模拟旧实现"先读 state、再读
    最新版本"之间的时序窗口。修复后只有一次读取，因此看到的新复核必然进入
    资格校验并被拒绝，不会被旧 state 构造的 RUNNING 覆盖。
    """
    env = joint_env
    provider = CountingFakeProvider(_raw_scene(env["structure"]))
    injected_review = "line:scene:proj_demo:0001:0009"
    original_load = storage_rt.load_checkpoint_string

    def injecting_load(session, run_id):
        """先由第二个 Session 提交新复核，再返回（改写后的）当前原串。"""
        with Session(env["engine"]) as inner:
            row = inner.get(AgentRun, run_id)
            current = AgentState.model_validate_json(row.checkpoint)
            touched = current.model_copy(
                deep=True, update={"pending_review_ids": [injected_review]}
            )
            row.checkpoint = touched.model_dump_json()
            inner.commit()
        return original_load(session, run_id)

    # router 在函数体内 import，patch 模块属性即生效
    monkeypatch.setattr(storage_rt, "load_checkpoint_string", injecting_load)
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        resp = _resume_via_http(client, provider)

    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "REVIEWS_OUTSTANDING"
    assert provider.calls == 0
    assert not single_scene_runner.is_job_active(RUN_ID)
    with Session(env["engine"]) as session:
        final = load_run(session, RUN_ID)
    assert final.pending_review_ids == [injected_review]
    assert final.lifecycle_status is RunLifecycleStatus.PENDING  # 未被 RUNNING 覆盖
    assert _artifact_ids(env, "screenplay", "rolebook", "validation") == []


def test_claim_rejected_when_checkpoint_changes_after_read(joint_env, monkeypatch):  # noqa: F811
    """读取之后、条件更新之前 checkpoint 被改写：CAS 拒绝，不覆盖新状态。"""
    env = joint_env
    provider = CountingFakeProvider(_raw_scene(env["structure"]))
    injected_review = "line:scene:proj_demo:0001:0009"
    original = storage_rt.conditional_write_checkpoint

    def intercepting(session, *, run_id, expected_checkpoint, state):
        """在 claim 的条件 UPDATE 之前，用第二个 Session 提交新复核。"""
        with Session(env["engine"]) as inner:
            row = inner.get(AgentRun, run_id)
            current = AgentState.model_validate_json(row.checkpoint)
            touched = current.model_copy(
                deep=True, update={"pending_review_ids": [injected_review]}
            )
            row.checkpoint = touched.model_dump_json()
            inner.commit()
        return original(
            session,
            run_id=run_id,
            expected_checkpoint=expected_checkpoint,
            state=state,
        )

    monkeypatch.setattr(storage_rt, "conditional_write_checkpoint", intercepting)
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        resp = _resume_via_http(client, provider)

    # CAS 比对的是读取到的原串：已被改写则拒绝，不派发、不调用模型
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "RESUME_ALREADY_CLAIMED"
    assert provider.calls == 0
    assert not single_scene_runner.is_job_active(RUN_ID)
    with Session(env["engine"]) as session:
        final = load_run(session, RUN_ID)
    assert final.pending_review_ids == [injected_review]
    assert final.lifecycle_status is RunLifecycleStatus.PENDING
    assert _artifact_ids(env, "screenplay", "rolebook", "validation") == []


def test_concurrent_resume_claims_at_most_once(joint_env):  # noqa: F811
    """两个并发 resume：最多一个领取成功，且只有一次逻辑模型调用。"""
    env = joint_env
    gate = threading.Event()
    provider = GatedFakeProvider(_raw_scene(env["structure"]), gate)
    barrier = threading.Barrier(2)
    outcomes: list[int] = []

    def _concurrent_resume() -> None:
        client = TestClient(app)  # 不进入 lifespan，避免重复 init_db
        barrier.wait()
        outcomes.append(client.post(f"/api/runs/{RUN_ID}/resume").status_code)

    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")

    original = single_scene_runner._default_provider_factory
    single_scene_runner._default_provider_factory = lambda: provider
    try:
        threads = [threading.Thread(target=_concurrent_resume) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(15.0)
        gate.set()  # 放行唯一一次模型调用
        _wait_for_job_settled(env)
    finally:
        single_scene_runner._default_provider_factory = original

    assert outcomes.count(202) == 1, outcomes
    assert outcomes.count(409) == 1, outcomes
    assert provider.calls == 1


# ---------------------------- 必修二：异常脱敏 ----------------------------


def test_provider_factory_failure_keeps_marker_out_of_logs_and_state(
    joint_env, caplog  # noqa: F811
):
    """Provider 工厂失败（密钥等敏感上下文）：标记不进日志/checkpoint，无产物。"""
    env = joint_env

    def exploding_factory():
        raise RuntimeError(f"provider factory failed with secret {MARKER}")

    with caplog.at_level(logging.WARNING), TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        original = single_scene_runner._default_provider_factory
        single_scene_runner._default_provider_factory = exploding_factory
        try:
            resp = client.post(f"/api/runs/{RUN_ID}/resume")
        finally:
            single_scene_runner._default_provider_factory = original
        assert resp.status_code == 202
        final = _wait_for_job_settled(env)

    assert final.lifecycle_status is RunLifecycleStatus.FAILED
    assert final.errors[-1].code == "SINGLE_SCENE_EXECUTION_FAILED"
    assert final.errors[-1].message == (
        "Single-scene execution failed; no candidate was published."
    )
    _assert_no_marker(env, caplog)
    assert _artifact_ids(env, "screenplay", "rolebook", "validation") == []


def test_input_parse_failure_keeps_payload_out_of_logs_and_state(
    joint_env, caplog  # noqa: F811
):
    """spans 解析失败（异常载荷含原文片段）：标记不进日志/checkpoint。"""
    env = joint_env
    with Session(env["engine"]) as session:
        source = session.get(SourceDocument, "source:proj_demo:001")
        spans_path = Path(source.text_path).with_name("spans.json")
    # chapter_index 放合成标记：pydantic 的 ValidationError 串会带 input 值
    spans_path.write_text(
        json.dumps([
            {
                "id": "src:doc:0:0",
                "document_id": "doc",
                "chapter_index": MARKER,
                "paragraph_index": 0,
                "original_text": "你来了。",
                "normalized_text": "你来了。",
            }
        ], ensure_ascii=False),
        encoding="utf-8",
    )
    provider = CountingFakeProvider(_raw_scene(env["structure"]))
    with caplog.at_level(logging.WARNING), TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        resp = _resume_via_http(client, provider)
        assert resp.status_code == 202
        final = _wait_for_job_settled(env)

    assert final.lifecycle_status is RunLifecycleStatus.FAILED
    assert final.errors[-1].code == "SINGLE_SCENE_EXECUTION_FAILED"
    _assert_no_marker(env, caplog)
    assert provider.calls == 0  # 输入装载失败，零模型调用
    assert _artifact_ids(env, "screenplay", "rolebook", "validation") == []


def test_failure_cleanup_failure_keeps_marker_out_of_logs(joint_env, caplog, monkeypatch):  # noqa: F811
    """失败清理自身失败：只记录异常类型，不记录异常内容，且不伪造新状态。"""
    env = joint_env
    provider = CountingFakeProvider(RuntimeError("injected provider outage"))

    original = storage_rt.conditional_write_checkpoint

    def exploding_write(session, *, run_id, expected_checkpoint, state):
        # 放行 HTTP 层的 claim（RUNNING），只让失败收尾这一步炸
        if state.lifecycle_status is RunLifecycleStatus.RUNNING:
            return original(
                session,
                run_id=run_id,
                expected_checkpoint=expected_checkpoint,
                state=state,
            )
        raise RuntimeError(f"cleanup exploded near {MARKER}")

    # 注意：runner 在模块级 import 了该函数，必须 patch runner 命名空间
    monkeypatch.setattr(
        single_scene_runner, "conditional_write_checkpoint", exploding_write
    )
    with caplog.at_level(logging.WARNING), TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        resp = _resume_via_http(client, provider)
        assert resp.status_code == 202
        _wait_for_job_settled(env)

    assert "cleanup failed" in caplog.text
    _assert_no_marker(env, caplog)
    # 收尾失败不覆盖已有 checkpoint，也不误报完成
    with Session(env["engine"]) as session:
        stayed = load_run(session, RUN_ID)
    assert stayed.lifecycle_status is RunLifecycleStatus.RUNNING
    assert _artifact_ids(env, "screenplay", "rolebook", "validation") == []


def test_publish_rejects_candidate_with_mismatched_binding(joint_env, monkeypatch):  # noqa: F811
    """发布适配边界：候选与 state 绑定不符 → 整体回滚，无半套产物。"""
    env = joint_env
    provider = CountingFakeProvider(_raw_scene(env["structure"]))
    original = storage_rt.publish_candidate

    def tampered(session, *, candidate, state, claimed_checkpoint, data_dir):
        """把候选改绑到另一个 run，验证发布侧仍会复核绑定。"""
        return original(
            session,
            candidate=candidate.model_copy(update={"run_id": "run:proj_demo:0999"}),
            state=state,
            claimed_checkpoint=claimed_checkpoint,
            data_dir=data_dir,
        )

    # runner 在模块级 import 了该函数，必须 patch runner 命名空间
    monkeypatch.setattr(single_scene_runner, "publish_candidate", tampered)
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        resp = _resume_via_http(client, provider)
        assert resp.status_code == 202
        final = _wait_for_job_settled(env)

    assert final.lifecycle_status is RunLifecycleStatus.FAILED
    assert final.errors[-1].code == "SINGLE_SCENE_EXECUTION_FAILED"
    assert _artifact_ids(env, "screenplay", "rolebook", "validation") == []
    # 回滚时仅清理本次创建的文件：索引无行且磁盘无版本文件
    screenplay_dir = Path(env["data_dir"]) / "proj_demo" / "artifacts" / "screenplay"
    assert list(screenplay_dir.glob("v*.json")) == []


@pytest.mark.parametrize("damage", ["text", "cue", "project", "pending", "completed"])
def test_publish_revalidates_nested_candidate_and_state(joint_env, monkeypatch, damage):  # noqa: F811
    env = joint_env
    provider = CountingFakeProvider(_raw_scene(env["structure"]))
    original = storage_rt.publish_candidate

    def tampered(session, *, candidate, state, **kwargs):
        book = candidate.rolebooks[0]
        if damage == "text":
            book.scenes[0].core.lines[0].text = "ALTERED_ROLEBOOK_TEXT"
        elif damage == "cue":
            book.scenes[0].core.lines[0].cue_anchor = {
                "anchor_type": "INVALID", "text": "ALTERED_CUE"
            }
        elif damage == "project":
            book.project_id = "another_project"
        elif damage == "pending":
            state.pending_review_ids = ["line:scene:proj_demo:0001:0009"]
        else:
            state.lifecycle_status = RunLifecycleStatus.COMPLETED
        return original(session, candidate=candidate, state=state, **kwargs)

    monkeypatch.setattr(single_scene_runner, "publish_candidate", tampered)
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        assert _resume_via_http(client, provider).status_code == 202
        final = _wait_for_job_settled(env)
        results = client.get(f"/api/runs/{RUN_ID}/results").json()
    assert final.lifecycle_status is RunLifecycleStatus.FAILED
    assert results["screenplay"] is None
    assert results["rolebooks"] == []
    assert results["validation"] is None
    assert _artifact_ids(env, "screenplay", "rolebook", "validation") == []
    for kind in ("screenplay", "rolebook", "validation"):
        assert list((Path(env["data_dir"]) / "proj_demo" / "artifacts" / kind).glob("v*.json")) == []


@pytest.mark.parametrize("target_format", ["short_drama", "话剧"])
def test_runner_preserves_project_target_format(joint_env, monkeypatch, target_format):  # noqa: F811
    env = joint_env
    with Session(env["engine"]) as session:
        session.get(Project, "proj_demo").target_format = target_format
        session.commit()
    observed = []
    original = single_scene_runner.execute_single_scene

    async def record(*args, **kwargs):
        observed.append(kwargs["target_format"])
        return await original(*args, **kwargs)

    monkeypatch.setattr(single_scene_runner, "execute_single_scene", record)
    provider = CountingFakeProvider(_raw_scene(env["structure"]))
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        assert _resume_via_http(client, provider).status_code == 202
        final = _wait_for_job_settled(env)
    assert final.lifecycle_status is RunLifecycleStatus.COMPLETED
    assert observed == [target_format]
    assert provider.calls == 1


@pytest.mark.parametrize("target_format", ["", "  "])
def test_empty_project_format_fails_before_provider(joint_env, target_format):  # noqa: F811
    env = joint_env
    with Session(env["engine"]) as session:
        session.get(Project, "proj_demo").target_format = target_format
        session.commit()
    provider = CountingFakeProvider(_raw_scene(env["structure"]))
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        assert _resume_via_http(client, provider).status_code == 202
        final = _wait_for_job_settled(env)
    assert final.lifecycle_status is RunLifecycleStatus.FAILED
    assert provider.calls == 0
    assert _artifact_ids(env, "screenplay", "rolebook", "validation") == []


def test_failed_from_a_keeps_diagnosis_without_failure_artifact(joint_env, monkeypatch):  # noqa: F811
    """A 返回 FAILED：诊断与 validation_issues 随失败 checkpoint 写回，不落产物。"""
    env = joint_env

    async def fake_execute(_provider, _structure, _spans, *, state, **_kwargs):
        """模拟 A 的零调用上下文失败（SINGLE_SCENE_CONTEXT_INVALID）。"""
        issue = ValidationIssue(
            issue_code="CONTEXT_INVALID",
            severity=ValidationSeverity.ERROR,
            message="structure/span context is invalid",
            repairable=False,
        )
        failed = state.model_copy(
            deep=True,
            update={
                "lifecycle_status": RunLifecycleStatus.FAILED,
                "validation_issues": [issue],
                "errors": [
                    *state.errors,
                    AgentError(
                        code="SINGLE_SCENE_CONTEXT_INVALID",
                        message="Single-scene execution failed; no candidate was published.",
                        phase=Phase.ADAPT,
                    ),
                ],
            },
        )
        return SingleSceneExecutionResult(
            outcome="FAILED", state=failed, logical_calls=0
        )

    monkeypatch.setattr(single_scene_runner, "execute_single_scene", fake_execute)
    provider = CountingFakeProvider(_raw_scene(env["structure"]))
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        resp = _resume_via_http(client, provider)
        assert resp.status_code == 202
        final = _wait_for_job_settled(env)

    assert final.lifecycle_status is RunLifecycleStatus.FAILED
    # A 的错误码与安全文案原样保留（C 不改写诊断）
    assert final.errors[-1].code == "SINGLE_SCENE_CONTEXT_INVALID"
    assert final.errors[-1].message == (
        "Single-scene execution failed; no candidate was published."
    )
    # 校验诊断留在 state.validation_issues，本轮不创建失败 validation 产物
    assert [issue.issue_code for issue in final.validation_issues] == ["CONTEXT_INVALID"]
    assert _artifact_ids(env, "screenplay", "rolebook", "validation") == []
    assert provider.calls == 0


# ---------------------------- 必修三：收尾与取消 ----------------------------


def test_dispatch_failure_releases_claim_and_reports_500(joint_env, monkeypatch):  # noqa: F811
    """派发异常：条件化还原为领取前状态，不把 run 留在 RUNNING。"""
    env = joint_env

    def exploding_spawn(**_kwargs):
        raise RuntimeError("thread could not be started")

    monkeypatch.setattr(single_scene_runner, "spawn_execution_job", exploding_spawn)
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        resp = client.post(f"/api/runs/{RUN_ID}/resume")
    assert resp.status_code == 500
    assert resp.json()["detail"]["code"] == "RESUME_DISPATCH_FAILED"
    with Session(env["engine"]) as session:
        released = load_run(session, RUN_ID)
    assert released.lifecycle_status is RunLifecycleStatus.PENDING
    assert _artifact_ids(env, "screenplay", "rolebook", "validation") == []


def test_dispatch_rejected_releases_claim_when_no_job_active(joint_env, monkeypatch):  # noqa: F811
    """派发被拒且无在途任务：条件化还原 + 409，不静默留在 RUNNING。"""
    env = joint_env
    monkeypatch.setattr(
        single_scene_runner, "spawn_execution_job", lambda **_kwargs: False
    )
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        resp = client.post(f"/api/runs/{RUN_ID}/resume")
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "RESUME_ALREADY_RUNNING"
    with Session(env["engine"]) as session:
        released = load_run(session, RUN_ID)
    assert released.lifecycle_status is RunLifecycleStatus.PENDING


def test_cancellation_conditional_cleanup_and_propagates(joint_env):  # noqa: F811
    """取消：条件化写回安全失败并继续传播——不转成功、不隐式重试。"""
    env = joint_env
    provider = GatedFakeProvider(_raw_scene(env["structure"]), threading.Event())
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
    # 构造 HTTP 层 claim 后的权威 checkpoint（ADAPT/RUNNING），作为 CAS 基线
    with Session(env["engine"]) as session:
        row = session.get(AgentRun, RUN_ID)
        claimed = load_run(session, RUN_ID).model_copy(
            deep=True, update={"lifecycle_status": RunLifecycleStatus.RUNNING}
        )
        row.checkpoint = claimed.model_dump_json()
        session.commit()
        claimed_dump = claimed.model_dump_json()

    async def _scenario() -> None:
        task = asyncio.create_task(
            single_scene_runner._run_single_scene_job(
                run_id=RUN_ID,
                claimed_checkpoint=claimed_dump,
                data_dir=env["data_dir"],
                provider_factory=lambda: provider,
            )
        )
        await asyncio.sleep(0.3)  # 等任务进入 Provider 调用
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(_scenario())

    with Session(env["engine"]) as session:
        cancelled = load_run(session, RUN_ID)
    assert cancelled.lifecycle_status is RunLifecycleStatus.FAILED
    assert cancelled.errors[-1].code == "EXECUTION_CANCELLED"
    assert cancelled.errors[-1].message == (
        "Single-scene execution was cancelled; no candidate was published."
    )
    assert provider.calls == 0
    assert _artifact_ids(env, "screenplay", "rolebook", "validation") == []

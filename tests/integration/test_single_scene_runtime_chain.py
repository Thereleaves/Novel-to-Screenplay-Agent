"""生产执行链集成测试：真实 HTTP resume → 后台任务 → 原子发布 → 新 Session 读回。

对照 `C_D_NEXT_STEPS_2026-10-08.md` §「C 交付的验收证据」矩阵。
测试从实际 HTTP resume 触发生产执行入口（apps.api.single_scene_runner），
使用 test-only fake Provider 与临时数据库；无真实模型调用、无真实小说素材。

关键点：不是在 resume 之后由测试手动调用 execute_single_scene + 手动保存——
那是 A 的联合测试（test_runtime_single_scene_acceptance）已覆盖的模式；
本文件验证的是 C 的生产 resume 链路本身。
"""
from __future__ import annotations

import asyncio
import copy
import json
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from apps.api import single_scene_runner
from apps.api.main import app
from packages.agent import AgentState, RunLifecycleStatus
from packages.domain import Phase, StoryStructure
from packages.infra import LLMProvider
from packages.storage.models import AgentRun, Artifact, SourceDocument
from packages.storage.runs import load_run
from tests.integration.test_runtime_single_scene_acceptance import (  # noqa: F401
    _raw_scene,
    joint_env,
)
from tests.test_runtime_api import runtime_env  # noqa: F401

RUN_ID = "run:proj_demo:0001"
SCENE_ID = "scene:proj_demo:0001"
REVIEW_ID = "line:scene:proj_demo:0001:0002"
CHAR_ONE = "char:proj_demo:0001"
CHAR_TWO = "char:proj_demo:0002"


class CountingFakeProvider(LLMProvider):
    """test-only fake：记录逻辑调用次数；可注入失败与原始载荷。

    遵守 LLMProvider 契约：generate_json 返回按 ``response_model`` 验证过的
    模型实例（与 MockProvider/DeepSeekProvider 一致），不是 JSON 字符串。
    """

    def __init__(self, payload: dict | Exception) -> None:
        self._payload = payload
        self.calls = 0

    async def generate_text(self, **kwargs):
        raise AssertionError("single-scene path must use generate_json only")

    async def generate_json(self, **kwargs):
        self.calls += 1
        if isinstance(self._payload, Exception):
            raise self._payload
        return kwargs["response_model"].model_validate(self._payload)


class GatedFakeProvider(CountingFakeProvider):
    """test-only fake：门控放行前阻塞在 generate_json 内，保持任务在途。"""

    def __init__(self, payload: dict, release: threading.Event) -> None:
        super().__init__(payload)
        self._release = release

    async def generate_json(self, **kwargs):
        while not self._release.is_set():
            await asyncio.sleep(0.01)
        return await super().generate_json(**kwargs)


@pytest.fixture(autouse=True)
def _isolate_runner_registry():
    """每个用例独立的后台任务注册表 / 派发器 / Provider 工厂，防串扰。"""
    single_scene_runner._ACTIVE_JOBS.clear()
    single_scene_runner.set_dispatcher(None)
    original_factory = single_scene_runner._default_provider_factory
    yield
    # 先等本用例的后台线程真正结束，再恢复 Provider/注册表：仅清空字典不够，
    # 仍存活的线程会继续访问下一个用例的数据库配置（跨用例串扰根因之一）。
    assert single_scene_runner.drain_jobs(timeout=10.0), "background job did not settle"
    single_scene_runner._ACTIVE_JOBS.clear()
    single_scene_runner.set_dispatcher(None)
    single_scene_runner._default_provider_factory = original_factory


def _wait_for_job_settled(env, timeout: float = 10.0) -> AgentState:
    """轮询等待后台执行任务结束，返回结束时的持久化 state。

    覆盖全部 outcome：COMPLETED / FAILED / WAITING_REVIEW（BLOCKED_REVIEW
    写回）以及 ClaimStale 静默退出（生成期间 claim 失效，run 停留在篡改后
    状态）——判据是任务不再活跃，而非特定终态。
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not single_scene_runner.is_job_active(RUN_ID):
            with Session(env["engine"]) as session:
                return load_run(session, RUN_ID)
        time.sleep(0.05)
    raise TimeoutError(f"run {RUN_ID} execution job did not settle in {timeout}s")


def _accept_review(env, client, action: str) -> AgentState:
    """完成唯一 review 的确认/改派，进入 ADAPT/PENDING。"""
    payload = {
        "decision_id": f"decision:runner:{action}",
        "expected_structure_artifact_id": env["state"].structure_artifact_id,
        "expected_speaker_id": CHAR_TWO,
        "action": action,
    }
    if action == "REASSIGN_SPEAKER":
        payload["to_character_id"] = CHAR_ONE
    resp = client.post(f"/api/runs/{RUN_ID}/reviews/{REVIEW_ID}/accept", json=payload)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["run_status"]["phase"] == "ADAPT"
    assert body["run_status"]["status"] == "PENDING"
    with Session(env["engine"]) as session:
        return load_run(session, RUN_ID)


def _resume_via_http(client: TestClient, provider: CountingFakeProvider):
    """在生产 resume 路径上注入 test-only Provider（进程级 patch）。"""
    original = single_scene_runner._default_provider_factory
    single_scene_runner._default_provider_factory = lambda: provider
    try:
        return client.post(f"/api/runs/{RUN_ID}/resume")
    finally:
        single_scene_runner._default_provider_factory = original


def test_resume_completes_full_production_chain_and_results_readable(joint_env):  # noqa: F811
    """成功路径：HTTP resume → 后台执行 → 原子发布 → 新 Session GET results 三类产物。"""
    env = joint_env
    provider = CountingFakeProvider(_raw_scene(env["structure"]))
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        resp = _resume_via_http(client, provider)
        assert resp.status_code == 202, resp.text
        final = _wait_for_job_settled(env)

    assert final.lifecycle_status.value == "COMPLETED"
    assert final.phase.value == "VERIFY"
    assert provider.calls == 1
    assert final.screenplay_artifact_id is not None
    assert len(final.rolebook_artifact_ids) == 1  # 只有复核确认的说话人有台词
    # 新 Session 读回三类产物（非内存对象）
    with TestClient(app) as client:
        results = client.get(f"/api/runs/{RUN_ID}/results")
    assert results.status_code == 200
    body = results.json()
    assert body["screenplay"]["artifact_id"] == final.screenplay_artifact_id
    assert body["screenplay"]["content"]["id"].startswith("screenplay:proj_demo:")
    assert body["rolebooks"][0]["artifact_id"] == final.rolebook_artifact_ids[0]
    assert body["rolebooks"][0]["content"]["character_id"] == CHAR_TWO
    # validation 经固定关联解析且非 null
    assert body["validation"] is not None
    assert body["validation"]["content"]["passed"] is True
    assert body["run_status"]["phase"] == "VERIFY"


@pytest.mark.parametrize("quote_repair_first", [False, True])
def test_source_order_inversion_fails_verify_without_publishing_or_retry(
    joint_env, quote_repair_first,  # noqa: F811
):
    env = joint_env
    raw = _raw_scene(env["structure"])
    # Move the later inner voice ahead of the earlier spoken line. References,
    # QUOTE text and exactly-once coverage stay valid; only source order changes.
    raw["blocks"].insert(1, raw["blocks"].pop())
    bad = copy.deepcopy(raw)
    if quote_repair_first:
        bad["blocks"][2]["text"] = "错误引用。"

    class Provider(CountingFakeProvider):
        async def generate_json(self, **kwargs):
            if self.calls == 1 and quote_repair_first:
                assert kwargs["prompt_version"] == "screenplay_quote_repair@v0.1"
                self._payload = raw
            return await super().generate_json(**kwargs)

    provider = Provider(bad)
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        assert _resume_via_http(client, provider).status_code == 202
        final = _wait_for_job_settled(env)
    assert final.lifecycle_status.value == "FAILED"
    assert final.phase.value == "VERIFY"
    assert final.errors[-1].code == "SINGLE_SCENE_VERIFY_FAILED"
    assert provider.calls == (2 if quote_repair_first else 1)
    # VERIFY runs after normalization: an earlier QUOTE repair may be consumed,
    # but order errors never authorize another repair or a third call.
    assert "SOURCE_ORDER_INVERSION" in [issue.issue_code for issue in final.validation_issues]
    assert final.screenplay_artifact_id is None
    assert final.rolebook_artifact_ids == []
    with Session(env["engine"]) as session:
        assert session.scalars(select(Artifact).where(
            Artifact.project_id == "proj_demo",
            Artifact.type.in_(["screenplay", "rolebook", "validation"]),
        )).all() == []
    with TestClient(app) as client:
        body = client.get(f"/api/runs/{RUN_ID}/results").json()
    assert body["screenplay"] is None and body["rolebooks"] == [] and body["validation"] is None


def test_source_order_coverage_notice_survives_publication_and_readback(joint_env):  # noqa: F811
    env = joint_env
    raw = _raw_scene(env["structure"])
    raw["blocks"].append({
        "block_type": "ACTION", "text": "巷口逐渐安静下来。",
        "source_span_ids": [env["spans"][-1].id], "transformation_type": "PARAPHRASE",
    })
    provider = CountingFakeProvider(raw)
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        assert _resume_via_http(client, provider).status_code == 202
        final = _wait_for_job_settled(env)
    assert final.lifecycle_status.value == "COMPLETED"
    assert provider.calls == 1
    with TestClient(app) as client:
        report = client.get(f"/api/runs/{RUN_ID}/results").json()["validation"]["content"]
    assert report["passed"]
    assert {issue["issue_code"] for issue in report["issues"]} >= {
        "SOURCE_ORDER_PARTIAL", "SOURCE_ORDER_SCOPE_LIMITED",
    }


@pytest.mark.parametrize("inverted", [False, True])
@pytest.mark.parametrize("quote_repair_first", [False, True])
def test_long_cue_order_gate_through_http_publication(
    joint_env, inverted, quote_repair_first,  # noqa: F811
):
    env = joint_env
    cue = "苏晚抬眼看清门口的身影，对林澈说："
    first_line = env["structure"].dialogues[0]
    source = cue + "“" + first_line.text + "”"
    spans = [
        span.model_copy(update={"original_text": source, "normalized_text": source})
        if span.id in first_line.source_span_ids else span
        for span in env["spans"]
    ]
    with Session(env["engine"]) as session:
        document = session.get(SourceDocument, "source:proj_demo:001")
        Path(document.text_path).with_name("spans.json").write_text(
            json.dumps([span.model_dump(mode="json") for span in spans], ensure_ascii=False),
            encoding="utf-8",
        )
    raw = _raw_scene(env["structure"])
    raw["blocks"].insert(2 if inverted else 1, {
        "block_type": "ACTION", "text": cue, "source_span_ids": first_line.source_span_ids,
        "transformation_type": "QUOTE",
    })
    bad = copy.deepcopy(raw)
    if quote_repair_first:
        next(block for block in bad["blocks"] if block.get("line_id"))["text"] = "错误引用。"

    class Provider(CountingFakeProvider):
        async def generate_json(self, **kwargs):
            if self.calls == 1 and quote_repair_first:
                assert kwargs["prompt_version"] == "screenplay_quote_repair@v0.1"
                self._payload = raw
            return await super().generate_json(**kwargs)

    provider = Provider(bad)
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        assert _resume_via_http(client, provider).status_code == 202
        final = _wait_for_job_settled(env)
    assert provider.calls == (2 if quote_repair_first else 1)
    assert final.lifecycle_status.value == ("FAILED" if inverted else "COMPLETED")
    assert ("SOURCE_ORDER_INVERSION" in [i.issue_code for i in final.validation_issues]) is inverted
    with TestClient(app) as client:
        body = client.get(f"/api/runs/{RUN_ID}/results").json()
        assert client.post(f"/api/runs/{RUN_ID}/resume").status_code == 409
    assert provider.calls == (2 if quote_repair_first else 1)
    if inverted:
        assert final.errors[-1].code == "SINGLE_SCENE_VERIFY_FAILED"
        assert body["screenplay"] is None and body["rolebooks"] == [] and body["validation"] is None
        with Session(env["engine"]) as session:
            assert session.scalars(select(Artifact).where(
                Artifact.project_id == "proj_demo",
                Artifact.type.in_(["screenplay", "rolebook", "validation"]),
            )).all() == []
        for kind in ("screenplay", "rolebook", "validation"):
            assert not list(Path(env["data_dir"]).glob(f"**/artifacts/{kind}/*"))
    else:
        assert body["screenplay"] and body["rolebooks"] and body["validation"]["content"]["passed"]


def test_duplicate_resume_does_not_add_provider_calls(joint_env):  # noqa: F811
    """顺序重复 resume：任务在途时第二次 409 RESUME_ALREADY_RUNNING；Provider 仍只 1 次逻辑调用。"""
    env = joint_env
    gate = threading.Event()
    provider = GatedFakeProvider(_raw_scene(env["structure"]), gate)
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        first = _resume_via_http(client, provider)
        assert first.status_code == 202
        second = client.post(f"/api/runs/{RUN_ID}/resume")
        assert second.status_code == 409
        assert second.json()["detail"]["code"] == "RESUME_ALREADY_RUNNING"
        gate.set()  # 放行唯一一次模型调用，等待发布完成
        final = _wait_for_job_settled(env)
    assert final.lifecycle_status.value == "COMPLETED"
    assert provider.calls == 1


def test_provider_failure_lands_failed_without_publishing(joint_env):  # noqa: F811
    """Provider 失败：A 入口安全失败（SINGLE_SCENE_STAGE_FAILED），无任何产物可读。"""
    env = joint_env
    provider = CountingFakeProvider(RuntimeError("injected provider outage"))
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        resp = _resume_via_http(client, provider)
        assert resp.status_code == 202
        final = _wait_for_job_settled(env)
    assert final.lifecycle_status.value == "FAILED"
    # A 的安全边界：通用文案 + cause_type 诊断，不含原始异常串
    assert final.errors and final.errors[-1].code == "VS1B_PROVIDER_FAILED"
    assert final.errors[-1].detail["cause_type"] == "RuntimeError"
    # 无新可读产物
    with Session(env["engine"]) as session:
        screenplay_rows = session.scalars(
            select(Artifact).where(
                Artifact.project_id == "proj_demo", Artifact.type == "screenplay"
            )
        ).all()
        validation_rows = session.scalars(
            select(Artifact).where(
                Artifact.project_id == "proj_demo", Artifact.type == "validation"
            )
        ).all()
    assert screenplay_rows == []
    assert validation_rows == []
    with TestClient(app) as client:
        results = client.get(f"/api/runs/{RUN_ID}/results")
    body = results.json()
    assert body["screenplay"] is None
    assert body["rolebooks"] == []
    assert body["validation"] is None


@pytest.mark.parametrize("unbound", [False, True])
def test_bad_quote_does_not_publish_through_production_chain(joint_env, unbound):  # noqa: F811
    """伪造台词（QUOTE 不保真）：normalizer 拒绝 → FAILED，无半套产物。"""
    env = joint_env
    raw = _raw_scene(env["structure"])
    if unbound:
        raw["blocks"][0]["transformation_type"] = "QUOTE"
        # A structurally valid heading is still not a verbatim source QUOTE.
        # A malformed heading now fails before any paid quote-repair attempt.
    else:
        raw["blocks"][1]["text"] = "伪造的台词。"
    provider = CountingFakeProvider(raw)
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        resp = _resume_via_http(client, provider)
        assert resp.status_code == 202
        final = _wait_for_job_settled(env)
    assert final.lifecycle_status.value == "FAILED"
    assert final.errors[-1].code == "VS1B_NORMALIZATION_FAILED"
    with Session(env["engine"]) as session:
        rows = session.scalars(
            select(Artifact).where(
                Artifact.project_id == "proj_demo",
                Artifact.type.in_(["screenplay", "rolebook", "validation"]),
            )
        ).all()
    assert rows == []
    assert provider.calls == 2  # One bounded correction, never a third attempt.
    with TestClient(app) as client:
        body = client.get(f"/api/runs/{RUN_ID}/results").json()
    assert body["screenplay"] is None
    assert body["rolebooks"] == []
    assert body["validation"] is None


@pytest.mark.parametrize("defect,code", [
    ("replacement", "VS1B_GENERATED_REPLACEMENT_CHARACTER"),
    ("time", "VS1B_SCENE_HEADING_TIME_MISMATCH"),
    ("location", "VS1B_SCENE_HEADING_LOCATION_MISMATCH"),
])
def test_content_guard_failure_never_publishes_and_does_not_repair(joint_env, defect, code):  # noqa: F811
    env = joint_env
    raw = _raw_scene(env["structure"])
    if defect == "replacement":
        raw["blocks"].append({"block_type": "ACTION", "text": "PRIVATE_CONTENT_MARKER \ufffd",
                              "transformation_type": "ADDITION", "rationale": "test only"})
    elif defect == "time":
        raw["blocks"][0]["text"] = "EXT. 巷口 - DAY"
    else:
        raw["blocks"][0]["text"] = "EXT. PRIVATE_CONTENT_MARKER - NIGHT"
    provider = CountingFakeProvider(raw)
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        assert _resume_via_http(client, provider).status_code == 202
        final = _wait_for_job_settled(env)
        assert final.lifecycle_status.value == "FAILED" and final.errors[-1].code == code
        body = client.get(f"/api/runs/{RUN_ID}/results").json()
        assert "PRIVATE_CONTENT_MARKER" not in json.dumps(body)
        assert body["screenplay"] is None and body["rolebooks"] == [] and body["validation"] is None
    with Session(env["engine"]) as session:
        assert session.scalars(select(Artifact).where(Artifact.project_id == "proj_demo",
            Artifact.type.in_(["screenplay", "rolebook", "validation"]))).all() == []
    assert provider.calls == 1


@pytest.mark.parametrize("during_repair", ["success", "provider_error", "stale_review"])
def test_quote_correction_uses_atomic_publication_gate(joint_env, during_repair):  # noqa: F811
    env = joint_env
    good = _raw_scene(env["structure"])
    bad = copy.deepcopy(good)
    bad["blocks"][1]["text"] = "错误引用。"

    class CorrectingProvider(CountingFakeProvider):
        async def generate_json(self, **kwargs):
            if self.calls == 1:
                assert kwargs["prompt_version"] == "screenplay_quote_repair@v0.1"
                self._payload = good
                if during_repair == "provider_error":
                    self._payload = RuntimeError("PRIVATE_TOKEN_OR_SOURCE")
                elif during_repair == "stale_review":
                    with Session(env["engine"]) as session:
                        row = session.get(AgentRun, RUN_ID)
                        state = load_run(session, RUN_ID)
                        state.pending_review_ids = ["line:scene:proj_demo:0001:0009"]
                        row.checkpoint = state.model_dump_json()
                        session.commit()
            return await super().generate_json(**kwargs)

    provider = CorrectingProvider(bad)
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        assert _resume_via_http(client, provider).status_code == 202
        final = _wait_for_job_settled(env)
    assert provider.calls == 2
    with TestClient(app) as client:
        body = client.get(f"/api/runs/{RUN_ID}/results").json()
    with Session(env["engine"]) as session:
        rows = session.scalars(select(Artifact).where(
            Artifact.project_id == "proj_demo",
            Artifact.type.in_(["screenplay", "rolebook", "validation"]),
        )).all()
    if during_repair == "success":
        assert final.lifecycle_status.value == "COMPLETED"
        assert final.prompt_versions["screenplay_quote_repair"] == "v0.1"
        assert {r.type for r in rows} == {"screenplay", "rolebook", "validation"}
        assert body["validation"]["content"]["passed"]
    else:
        assert rows == []
        assert body["screenplay"] is None and body["rolebooks"] == [] and body["validation"] is None
        assert "PRIVATE_TOKEN_OR_SOURCE" not in str(body)
        if during_repair == "provider_error":
            assert final.errors[-1].detail["logical_calls"] == 2
        else:
            assert final.pending_review_ids == ["line:scene:proj_demo:0001:0009"]


def test_pending_review_blocks_resume_with_zero_provider_calls(runtime_env):  # noqa: F811
    """checkpoint 有 pending：拒绝 resume，Provider 零调用（复用 A 联合测试口径）。"""
    env = runtime_env
    provider = CountingFakeProvider(_raw_scene(env["structure"]))
    with TestClient(app) as client:
        resp = client.post(f"/api/runs/{RUN_ID}/resume")
        assert resp.status_code == 409
        assert resp.json()["detail"]["code"] == "REVIEWS_OUTSTANDING"
    assert provider.calls == 0


def test_canonical_pending_blocks_even_if_checkpoint_missing(runtime_env):  # noqa: F811
    """canonical PENDING 但 checkpoint 漏列：A 入口 BLOCKED_REVIEW 兜底（A 契约）。"""
    env = runtime_env
    # 构造 checkpoint 漏列但结构中 PENDING 的状态：直接把 checkpoint 置为
    # ADAPT/PENDING 且 pending_review_ids 为空——A 的 execute_single_scene 必须拒绝
    forged = env["state"].model_copy(
        deep=True,
        update={
            "phase": Phase.ADAPT,
            "lifecycle_status": RunLifecycleStatus.PENDING,
            "pending_review_ids": [],
        },
    )
    with Session(env["engine"]) as session:
        row = session.get(AgentRun, RUN_ID)
        row.checkpoint = forged.model_dump_json()
        session.commit()
    provider = CountingFakeProvider(_raw_scene(env["structure"]))
    with TestClient(app) as client:
        resp = _resume_via_http(client, provider)
        assert resp.status_code == 202
        final = _wait_for_job_settled(env)
    # A 的 BLOCKED_REVIEW 分流写回 REVIEW/WAITING_REVIEW；Provider 零调用
    assert final.phase.value == "REVIEW"
    assert final.pending_review_ids == [REVIEW_ID]
    assert provider.calls == 0


def test_stale_claim_rejects_publish_when_review_arrives_during_generation(joint_env):  # noqa: F811
    """生成期间新增复核：claim 串失效 → 旧候选发布被拒绝（数据库无 screenplay 行）。"""
    env = joint_env
    provider = CountingFakeProvider(_raw_scene(env["structure"]))
    with TestClient(app) as client:
        _accept_review(env, client, "CONFIRM")
        # claim 之后、发布之前注入一次复核：篡改 checkpoint 使 claim 失效
        original_factory = single_scene_runner._default_provider_factory
        intercept_state = {"fired": False}

        def intercepting_factory():
            if not intercept_state["fired"]:
                intercept_state["fired"] = True
                with Session(env["engine"]) as session:
                    row = session.get(AgentRun, RUN_ID)
                    touched = load_run(session, RUN_ID).model_copy(
                        deep=True,
                        update={
                            "pending_review_ids": ["line:scene:proj_demo:0001:0009"],
                            "phase": Phase.ADAPT,
                        },
                    )
                    row.checkpoint = touched.model_dump_json()
                    session.commit()
            return provider

        single_scene_runner._default_provider_factory = intercepting_factory
        try:
            resp = client.post(f"/api/runs/{RUN_ID}/resume")
            assert resp.status_code == 202
            _wait_for_job_settled(env)
        finally:
            single_scene_runner._default_provider_factory = original_factory
    # 旧候选未被发布：无 screenplay 产物（发布前版本核对拒绝）
    with Session(env["engine"]) as session:
        rows = session.scalars(
            select(Artifact).where(
                Artifact.project_id == "proj_demo", Artifact.type == "screenplay"
            )
        ).all()
    assert rows == []
    assert provider.calls == 1  # 调用发生了一次，但产物未发布


def test_overlapping_multi_scene_structure_rejected_before_provider(runtime_env):  # noqa: F811
    """两个场景引用同一源段：预检拒绝（零调用），不取第一场。"""
    env = runtime_env
    # 用 runtime 结构但添加第二个场景
    multi = env["structure"].model_dump(mode="python")
    second_scene = dict(multi["scenes"][0])
    second_scene["id"] = "scene:proj_demo:0002"
    multi["scenes"].append(second_scene)
    story = StoryStructure.model_validate(multi)
    # 伪造 ADAPT/PENDING checkpoint 指向多场景结构 artifact
    with Session(env["engine"]) as session:
        from packages.storage.artifacts import save_artifact

        artifact = save_artifact(
            session,
            project_id="proj_demo",
            artifact_type="structure",
            data=story,
            data_dir=env["data_dir"],
        )
        forged = env["state"].model_copy(
            deep=True,
            update={
                "phase": Phase.ADAPT,
                "lifecycle_status": RunLifecycleStatus.PENDING,
                "pending_review_ids": [],
                "structure_artifact_id": artifact.id,
                "screenplay_artifact_id": None,
                "rolebook_artifact_ids": [],
            },
        )
        row = session.get(AgentRun, RUN_ID)
        row.checkpoint = forged.model_dump_json()
        session.commit()
    provider = CountingFakeProvider(_raw_scene(story))
    with TestClient(app) as client:
        resp = _resume_via_http(client, provider)
        assert resp.status_code == 202
        final = _wait_for_job_settled(env)
    assert final.lifecycle_status.value == "FAILED"
    # 场景证据范围重叠，在预检阶段拒绝；沿用固定安全错误收尾。
    assert final.errors[-1].code == "SINGLE_SCENE_EXECUTION_FAILED"
    assert provider.calls == 0  # 输入校验失败，零调用


def test_results_are_scoped_per_run_and_project(runtime_env):  # noqa: F811
    """不同 run 的 results 互不串版本：空 run 返回真实 null/[]。"""
    env = runtime_env
    with Session(env["engine"]) as session:
        other = AgentState(
            run_id="run:proj_demo:0002",
            project_id="proj_demo",
            phase=Phase.INGEST,
            lifecycle_status=RunLifecycleStatus.PENDING,
            source_artifact_id="source:proj_demo:001",
        )
        session.add(
            AgentRun(
                id=other.run_id,
                project_id=other.project_id,
                stage=other.phase.value,
                status=other.lifecycle_status.value,
                checkpoint=other.model_dump_json(),
            )
        )
        session.commit()
    with TestClient(app) as client:
        resp = client.get(f"/api/runs/{other.run_id}/results")
    assert resp.status_code == 200
    body = resp.json()
    assert body["screenplay"] is None
    assert body["rolebooks"] == []
    assert body["validation"] is None
    # 与 RUN_ID 的 results 相互独立
    with TestClient(app) as client:
        first = client.get(f"/api/runs/{RUN_ID}/results")
    assert first.json()["run_status"]["run_id"] == RUN_ID
    assert body["run_status"]["run_id"] == other.run_id

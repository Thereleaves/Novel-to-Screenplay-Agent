"""Resume background execution: legacy single-scene and strict multi-scene branch.

实现 `C_INTEGRATION_PROPOSAL_2026-10-09.md` 的执行链：

```
POST resume → 校验复核与阶段 → 原子 claim → 新 Session 读精确输入
→ execute_single_scene → outcome 分流 → 重新核对 claim 版本 → 原子发布
```

- Session 隔离：后台任务用 ``get_session()`` 自建会话，不携带请求级 Session；
  网络（Provider）调用期间不持有任何数据库事务。
- Provider 注入：``ProviderFactory`` 可由测试注入 test-only fake；生产默认按
  ``apps.api.config.settings`` 构造 DeepSeekProvider（密钥缺失时任务安全失败，
  不假成功）。
- 任务注册：进程内 ``dict[run_id, asyncio.Task]`` 防止同一 run 重复派发；
  单进程最小实现，不引入队列框架。
- 结果分流：BLOCKED_REVIEW / FAILED 只写回匹配 claim 的错误或暂停状态；
  READY_TO_PUBLISH 原子发布三类产物并置 COMPLETED。
- 错误脱敏：对外与日志只出现固定文案 + 受控错误码 + 异常类型；不记录或持久化
  ``str(exc)`` / ``repr(exc)`` / 异常载荷 / traceback——截断不是脱敏，
  Pydantic 校验错误与文件解析错误可能携带输入内容。
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable, Coroutine
from typing import Any, Protocol

from packages.agent import AgentState, RunLifecycleStatus, execute_single_scene
from packages.agent.single_scene_execution import (
    SingleSceneExecutionResult,
    SingleSceneInputError,
)
from packages.domain import Phase
from packages.infra import LLMProvider
from packages.storage.single_scene_runtime import (
    ClaimStaleError,
    conditional_write_checkpoint,
    publish_candidate,
)

# 进程内任务注册表：同一 run 同时最多一个后台执行（单进程最小实现）。
# 值为 asyncio.Task、后台线程或派发占位符 _Dispatching；结束/失败时按"句柄
# 身份"回收（不是无条件 pop），避免旧任务的收尾误删新任务登记。
_ACTIVE_JOBS: dict[str, asyncio.Task | object] = {}

_LOGGER = logging.getLogger(__name__)

# 对外/日志只使用固定文案；异常细节一律不进入消息或持久化错误。
_FAILURE_MESSAGE = "Single-scene execution failed; no candidate was published."
_CANCELLED_MESSAGE = "Single-scene execution was cancelled; no candidate was published."
_FAILURE_MESSAGES = {
    "SINGLE_SCENE_EXECUTION_FAILED": _FAILURE_MESSAGE,
    "SINGLE_SCENE_STATE_INVALID": _FAILURE_MESSAGE,
    "EXECUTION_CANCELLED": _CANCELLED_MESSAGE,
    "MULTI_SCENE_EXECUTION_FAILED": "Multi-scene execution failed; no aggregate was published.",
}


class _Dispatching:
    """派发占位符：登记于启动之前，使并发 resume 看到"已在途"。"""

# 执行驱动可注入：生产环境由 FastAPI 事件循环 create_task；测试环境用同步
# 驱动（asyncio.run 包装）以便 TestClient 下验证完整生产链路。
_Dispatcher = Callable[[Callable[[], Coroutine[Any, Any, None]], str], object]
_dispatcher: _Dispatcher | None = None


def set_dispatcher(dispatcher: _Dispatcher | None) -> None:
    """注入任务派发器（测试用）；None 恢复默认行为。"""
    global _dispatcher
    _dispatcher = dispatcher


def _release(run_id: str, handle: object) -> None:
    """按句柄身份回收登记项：只删除本派发登记的那一枚，不影响后继任务。"""
    if _ACTIVE_JOBS.get(run_id) is handle:
        _ACTIVE_JOBS.pop(run_id, None)


def _default_dispatch(coro_factory: Callable[[], Coroutine[Any, Any, None]], run_id: str) -> object:
    """默认派发器：要求运行中的事件循环（生产 FastAPI 异步上下文）。"""
    task = asyncio.create_task(coro_factory(), name=f"single-scene:{run_id}")
    task.add_done_callback(lambda _t: _release(run_id, task))
    return task


def _sync_dispatch(coro_factory: Callable[[], Coroutine[Any, Any, None]], run_id: str) -> object:
    """同步派发器：TestClient/无事件循环环境。后台线程内跑独立事件循环。"""
    import threading

    def _runner() -> None:
        try:
            asyncio.run(coro_factory())
        except asyncio.CancelledError:
            # The coroutine has already attempted conditional cancellation cleanup.
            # At the thread boundary there is no async caller to propagate to.
            pass
        finally:
            # 用当前线程句柄身份回收，避免闭包引用尚未绑定的变量
            _release(run_id, threading.current_thread())

    thread = threading.Thread(target=_runner, name=f"single-scene:{run_id}", daemon=True)
    thread.start()
    return thread


class ProviderFactory(Protocol):
    """返回一次执行所需的 LLMProvider；测试注入 fake，生产构造 DeepSeek。"""

    def __call__(self) -> LLMProvider: ...


def _default_provider_factory() -> LLMProvider:
    from apps.api.config import settings
    from packages.infra import DeepSeekProvider

    if not settings.deepseek_api_key:
        raise RuntimeError("DEEPSEEK_API_KEY is not configured")
    return DeepSeekProvider(
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
        fast_model=settings.llm_fast_model,
        quality_model=settings.llm_quality_model,
        timeout_seconds=float(settings.llm_timeout_seconds),
    )


def is_job_active(run_id: str) -> bool:
    """活跃判定：任务未结束即活跃（线程句柄用 is_alive，Task 用 done）。"""
    job = _ACTIVE_JOBS.get(run_id)
    if job is None:
        return False
    if isinstance(job, asyncio.Task):
        return not job.done()
    alive = getattr(job, "is_alive", None)
    if alive is not None:
        return alive()  # type: ignore[no-any-return]
    return True


def spawn_execution_job(
    *,
    run_id: str,
    claimed_checkpoint: str,
    data_dir: str,
    provider_factory: ProviderFactory | None = None,
) -> bool:
    """派发后台执行；同一 run 已有活跃任务时返回 False（不重复派发）。

    ``claimed_checkpoint`` 为 claim 提交后的 checkpoint 串（job 全部写回的
    CAS 基线）；``data_dir`` 由 HTTP 层显式传入（与 resume_run 的其余持久化
    调用同源），避免后台线程另取一份全局 settings。
    """
    if is_job_active(run_id):
        return False

    factory = provider_factory or _default_provider_factory

    def _coro_factory() -> Coroutine[Any, Any, None]:
        return _run_single_scene_job(
            run_id=run_id,
            claimed_checkpoint=claimed_checkpoint,
            data_dir=data_dir,
            provider_factory=factory,
        )

    dispatcher = _dispatcher or _default_dispatch
    # 启动前占位（而非启动后登记）：占位符让并发 resume 在任务真正起来之前
    # 就看到"已在途"，消除"两个请求都通过 is_job_active"的窗口。
    placeholder = _Dispatching()
    _ACTIVE_JOBS[run_id] = placeholder
    try:
        try:
            asyncio.get_running_loop()
            job = dispatcher(_coro_factory, run_id)
        except RuntimeError:
            # 同步环境（无运行中事件循环）落到线程派发器
            job = _sync_dispatch(_coro_factory, run_id)
    except Exception:
        # 派发失败：回收占位，交由 HTTP 层条件化收尾（不把 run 留在 RUNNING）
        _release(run_id, placeholder)
        raise
    _ACTIVE_JOBS[run_id] = job
    return True


def drain_jobs(timeout: float = 10.0) -> bool:
    """等待已登记任务结束（测试收尾用）；返回是否全部结束。

    仅回收可 join 的线程句柄；asyncio.Task 由所属事件循环管理。
    """
    deadline = time.monotonic() + timeout
    for _run_id, handle in list(_ACTIVE_JOBS.items()):
        join = getattr(handle, "join", None)
        if join is not None:
            join(max(0.0, deadline - time.monotonic()))
    return not any(is_job_active(run_id) for run_id in list(_ACTIVE_JOBS))


def _safe_error_state(state: AgentState, code: str) -> AgentState:
    """构造 FAILED 收尾状态；消息只取固定文案，绝不携带异常内容。"""
    from packages.agent import AgentError

    message = _FAILURE_MESSAGES.get(code, _FAILURE_MESSAGE)
    error = AgentError(code=code, message=message, phase=Phase.ADAPT)
    return state.model_copy(
        deep=True,
        update={
            "phase": Phase.ADAPT,
            "task": None,
            "lifecycle_status": RunLifecycleStatus.FAILED,
            "errors": [*state.errors, error][-5:],
        },
    )


def _blocked_review_state(blocked: SingleSceneExecutionResult) -> AgentState:
    """BLOCKED_REVIEW：A 返回的 REVIEW/WAITING_REVIEW state 原样作为写回依据。"""
    return blocked.state


async def _run_single_scene_job(
    *,
    run_id: str,
    claimed_checkpoint: str,
    data_dir: str,
    provider_factory: ProviderFactory,
) -> None:
    """生产执行链主体；每个阶段使用独立 Session，网络调用期间无事务。

    ``claimed_checkpoint`` 是 HTTP 层 claim 提交后的 checkpoint 串（DB 当前
    值）：阶段 1 从它恢复状态；多场景进度 CAS 成功后推进本任务基线。该串被
    任何写入（新复核/纠错）替换时，发布与失败写回都会被拒绝（ClaimStale）。
    """
    from packages.storage.db import get_session
    from packages.storage.models import Project, SourceDocument

    # claimed_state 是唯一可信的收尾依据（来自 HTTP 层 claim 后的 checkpoint 串）；
    # 解析失败时绝不伪造状态写回。
    claimed_state: AgentState | None = None

    def _write_back(state: AgentState) -> None:
        """以 claim 原串为 CAS 基线条件化写回；不匹配则不覆盖新状态。"""
        assert claimed_state is not None
        with get_session() as session:
            conditional_write_checkpoint(
                session,
                run_id=run_id,
                expected_checkpoint=claimed_state.model_dump_json(),
                state=state,
            )
            session.commit()

    try:
        # ---- 阶段 1：claim 已由 HTTP resume 的条件 UPDATE 提交 ----
        # （resume_run 在派发本任务前已 commit claimed checkpoint；本任务从
        # claimed_checkpoint 恢复状态，不再重复 claim——重复 claim 的 WHERE
        # 比对会因 checkpoint 已变而误判 stale。）
        claimed_state = AgentState.model_validate_json(claimed_checkpoint)

        # ---- 阶段 2：新 Session 读取精确输入（非 latest）----
        with get_session() as input_session:
            from packages.storage.artifacts import read_artifact

            # 输入状态 = claimed checkpoint（claim 后权威版本），非任意 latest
            state = claimed_state
            if state.structure_artifact_id is None:
                raise ValueError("claimed run has no structure artifact")
            artifact, payload = read_artifact(
                input_session, artifact_id=state.structure_artifact_id
            )
            if artifact.project_id != state.project_id:
                raise ValueError("structure artifact belongs to another project")
            from packages.domain import StoryStructure

            structure = StoryStructure.model_validate(payload)
            if not structure.scenes:
                raise ValueError("claimed structure has no scenes")
            source = input_session.get(
                SourceDocument, state.source_artifact_id
            )
            if source is None or source.project_id != state.project_id:
                raise ValueError("source artifact missing or belongs to another project")
            spans_path = source.text_path.replace("normalized.txt", "spans.json")
            import json as _json
            from pathlib import Path as _Path

            from packages.domain import SourceSpan

            spans = [
                SourceSpan.model_validate(item)
                for item in _json.loads(
                    _Path(spans_path).read_text(encoding="utf-8")
                )
            ]
            project = input_session.get(Project, state.project_id)
            if project is None:
                raise ValueError("claimed project is missing")
            project_target_format = project.target_format
            if not isinstance(project_target_format, str) or not project_target_format.strip():
                raise ValueError("project target format is empty")

        # ---- 阶段 3：Provider 调用（无数据库事务持有）----
        if len(structure.scenes) > 1:
            from packages.agent.multi_scene_execution import execute_multi_scene
            from packages.agent.multi_scene_plan import build_multi_scene_plan
            from packages.storage.models import AgentRun
            from packages.storage.multi_scene_runtime import publish_multi_scene_candidate

            preclaim = state.model_copy(update={"lifecycle_status": RunLifecycleStatus.PENDING})
            plan = build_multi_scene_plan(
                structure, spans, state=preclaim,
                structure_artifact_id=state.structure_artifact_id,
            )
            if plan.status == "BLOCKED_REVIEW":
                _write_back(state.model_copy(update={
                    "phase": Phase.REVIEW, "lifecycle_status": RunLifecycleStatus.WAITING_REVIEW,
                    "pending_review_ids": list(plan.pending_review_ids), "task": None,
                }))
                return

            async def check_claim(_scene_id: str) -> None:
                # Fresh session, closed before any Provider await. Do not spend
                # another scene's tokens if the version changed during generation.
                with get_session() as check_session:
                    row = check_session.get(AgentRun, run_id)
                    if row is None or row.checkpoint != claimed_checkpoint:
                        raise ClaimStaleError("Multi-scene claim changed")

            verified_count = 0

            async def record_verified_scene(_scene_id: str) -> None:
                nonlocal claimed_state, claimed_checkpoint, verified_count
                assert claimed_state is not None
                verified_count += 1
                # Progress is informational, not a durable candidate checkpoint.
                # Reserve the final 5% for aggregate verification/publication.
                updated = claimed_state.model_copy(update={
                    "progress": max(claimed_state.progress,
                                    0.35 + 0.60 * verified_count / len(plan.scenes)),
                })
                _write_back(updated)
                # Advance only after commit; never adopt another writer's state.
                claimed_state = updated
                claimed_checkpoint = updated.model_dump_json()

            await check_claim(plan.scenes[0].scene_id)
            multi = await execute_multi_scene(
                provider_factory(), structure, spans, state=preclaim,
                structure_artifact_id=state.structure_artifact_id,
                target_format=project_target_format, before_scene=check_claim,
                after_scene=record_verified_scene,
            )
            if multi.outcome == "READY_CANDIDATE":
                with get_session() as publish_session:
                    publish_multi_scene_candidate(
                        publish_session, candidate=multi.candidate,
                        claimed_checkpoint=claimed_checkpoint, data_dir=data_dir,
                    )
            else:
                failed = _safe_error_state(claimed_state, "MULTI_SCENE_EXECUTION_FAILED")
                failed.errors[-1] = failed.errors[-1].model_copy(update={"detail": {
                    "failed_scene_id": multi.failed_scene_id,
                    "verified_scene_ids": list(multi.verified_scene_ids),
                    "logical_calls": multi.logical_calls,
                    "cause_code": multi.error_code,
                }})
                _write_back(failed)
            return

        provider = provider_factory()
        scene_id = structure.scenes[0].id
        result = await execute_single_scene(
            provider,
            structure,
            spans,
            state=state,
            structure_artifact_id=state.structure_artifact_id,
            scene_id=scene_id,
            target_format=project_target_format,
        )

        # ---- 阶段 4：结果分流 + 发布前版本核对 ----
        with get_session() as publish_session:
            if result.outcome == "READY_TO_PUBLISH":
                assert result.candidate is not None
                publish_candidate(
                    publish_session,
                    candidate=result.candidate,
                    state=result.state,
                    claimed_checkpoint=claimed_state.model_dump_json(),
                    data_dir=data_dir,
                )
            elif result.outcome == "BLOCKED_REVIEW":
                conditional_write_checkpoint(
                    publish_session,
                    run_id=run_id,
                    expected_checkpoint=claimed_state.model_dump_json(),
                    state=_blocked_review_state(result),
                )
                publish_session.commit()
            else:  # FAILED：只写安全错误与诊断（state.validation_issues），不落产物
                conditional_write_checkpoint(
                    publish_session,
                    run_id=run_id,
                    expected_checkpoint=claimed_state.model_dump_json(),
                    state=result.state,
                )
                publish_session.commit()
    except asyncio.CancelledError:
        # 取消：条件化写回安全失败状态（claim 仍有效才生效），继续传播——
        # 不转成成功、不隐式重试。
        if claimed_state is not None:
            try:
                _write_back(_safe_error_state(claimed_state, "EXECUTION_CANCELLED"))
            except Exception as cleanup_error:  # noqa: BLE001  收尾失败不掩盖取消
                _LOGGER.warning(
                    "cancel cleanup failed: run=%s exc_type=%s",
                    run_id,
                    type(cleanup_error).__name__,
                )
        raise
    except ClaimStaleError:
        # claim 已被更新（生成期间有新复核/纠错）：拒绝旧候选，不覆盖新状态
        return
    except SingleSceneInputError:
        # A 的输入边界（PR #41）：code=SINGLE_SCENE_STATE_INVALID，零调用失败。
        # 用可信 claim 状态收尾；无有效 checkpoint 时不伪造写回。
        if claimed_state is None:
            _LOGGER.warning(
                "single-scene input rejected before claim parse: run=%s", run_id
            )
            return
        try:
            _write_back(_safe_error_state(claimed_state, "SINGLE_SCENE_STATE_INVALID"))
        except Exception as cleanup_error:  # noqa: BLE001
            _LOGGER.warning(
                "input-error cleanup failed: run=%s exc_type=%s",
                run_id,
                type(cleanup_error).__name__,
            )
    except Exception as exc:  # noqa: BLE001  任何异常安全收尾为 FAILED
        # 诊断只含受控字段：运行标识 + 错误码 + 异常类型；不含异常内容。
        _LOGGER.warning(
            "single-scene job failed: run=%s code=%s exc_type=%s",
            run_id,
            "SINGLE_SCENE_EXECUTION_FAILED",
            type(exc).__name__,
        )
        if claimed_state is None:
            return
        try:
            _write_back(
                _safe_error_state(claimed_state, "SINGLE_SCENE_EXECUTION_FAILED")
            )
        except Exception as cleanup_error:  # noqa: BLE001  收尾失败记录后不再抛出
            _LOGGER.warning(
                "failure cleanup failed: run=%s exc_type=%s",
                run_id,
                type(cleanup_error).__name__,
            )

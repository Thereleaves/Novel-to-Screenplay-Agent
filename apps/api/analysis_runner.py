"""Bounded upload-to-structure execution, before explicit single-scene resume.

No seeded structures, no automatic ADAPT, no fake production fallback. Tasks run
on the app event loop; every database session ends before a Provider await.
"""
from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

from apps.api import single_scene_runner
from packages.agent import AgentError, AgentState, RunLifecycleStatus, VS1AExecutionError, run_vs1a
from packages.agent.structure_review import StructureReviewSnapshot
from packages.agent.validation import validate_evidence_integrity, validate_references
from packages.agent.vs1a import continue_structure_analysis
from packages.domain import CanonicalScreenplay, Phase, SourceSpan, Task
from packages.storage.analysis import publish_analysis
from packages.storage.db import get_session
from packages.storage.models import SourceDocument
from packages.storage.single_scene_runtime import ClaimStaleError, conditional_write_checkpoint

_JOBS: dict[str, tuple[asyncio.Task, AgentState]] = {}
_LOG = logging.getLogger(__name__)
_MESSAGES = {
    "ANALYZE_SOURCE_INVALID": "源文本或段落记录不可读，未发布结构。",
    "ANALYZE_SINGLE_CHAPTER_REQUIRED": "当前分析仅支持一个章节，请使用单章短文本。",
    "ANALYZE_SINGLE_SCENE_REQUIRED": "当前执行仅支持一个场景，未截取或发布部分结构。",
    "ANALYZE_STRUCTURE_REVIEW_UNSUPPORTED": "存在角色或场景结构复核项，当前接口暂不支持处理。",
    "ANALYZE_PROVIDER_UNAVAILABLE": "模型服务未配置或不可用，未发布结构。",
    "ANALYZE_CANCELLED": "分析被取消，未发布结构。",
}


def spawn_analysis_job(*, state: AgentState, data_dir: str,
                       review_snapshot: StructureReviewSnapshot | None = None) -> None:
    if state.run_id in _JOBS:
        raise RuntimeError("analysis already scheduled")
    task = asyncio.create_task(_run_analysis(state, data_dir, review_snapshot), name=f"analyze:{state.run_id}")
    _JOBS[state.run_id] = (task, state)

    def release(done: asyncio.Task) -> None:
        if _JOBS.get(state.run_id, (None,))[0] is done:
            _JOBS.pop(state.run_id, None)
        if not done.cancelled() and done.exception() is not None:
            # Never log exception payloads, which can contain source/model secrets.
            _LOG.error("analysis task ended unexpectedly (%s)", type(done.exception()).__name__)

    task.add_done_callback(release)


async def cancel_analysis_jobs() -> None:
    jobs = list(_JOBS.values())
    for task, _state in jobs:
        task.cancel()
    if jobs:
        await asyncio.gather(*(task for task, _state in jobs), return_exceptions=True)
    for _task, state in jobs:
        # Also covers cancellation before the coroutine's first instruction.
        # Completed or otherwise superseded checkpoints are protected by CAS.
        mark_failed(state, "ANALYZE_CANCELLED", state.task or Task.EXTRACT_STRUCTURE)


def mark_failed(state: AgentState, code: str, task: Task | None = None) -> None:
    error = AgentError(
        code=code, message=_MESSAGES.get(code, "结构分析失败，未发布结构，请查看错误码。"),
        phase=Phase.ANALYZE, task=task,
    )
    failed = state.model_copy(deep=True, update={
        "lifecycle_status": RunLifecycleStatus.FAILED, "errors": [error], "task": task,
    })
    try:
        with get_session() as session:
            conditional_write_checkpoint(
                session, run_id=state.run_id,
                expected_checkpoint=state.model_dump_json(), state=failed,
            )
            session.commit()
    except ClaimStaleError:
        pass  # A newer checkpoint owns this run; never overwrite it.


def _load_spans(state: AgentState) -> list[SourceSpan]:
    with get_session() as session:
        source = session.get(SourceDocument, state.source_artifact_id)
        if source is None or source.project_id != state.project_id:
            raise ValueError("source binding invalid")
        path = Path(source.text_path.replace("normalized.txt", "spans.json"))
        spans = [SourceSpan.model_validate(item) for item in json.loads(path.read_text("utf-8"))]
    if not spans or len({span.id for span in spans}) != len(spans):
        raise ValueError("source spans empty or duplicated")
    if len({span.document_id for span in spans}) != 1:
        raise ValueError("mixed source documents")
    return spans


async def _run_analysis(state: AgentState, data_dir: str,
                        review_snapshot: StructureReviewSnapshot | None = None) -> None:
    code = "ANALYZE_SOURCE_INVALID"
    task = Task.ATTRIBUTE_DIALOGUE if review_snapshot is not None else Task.EXTRACT_STRUCTURE
    try:
        spans = _load_spans(state)
        if len({span.chapter_index for span in spans}) != 1:
            mark_failed(state, "ANALYZE_SINGLE_CHAPTER_REQUIRED", task)
            return
        code = "ANALYZE_PROVIDER_UNAVAILABLE"
        provider = single_scene_runner._default_provider_factory()
        code = "ANALYZE_EXECUTION_FAILED"
        if review_snapshot is not None:
            task = Task.ATTRIBUTE_DIALOGUE
            if review_snapshot.source_spans != spans:
                raise ValueError("review snapshot source mismatch")
            result = await continue_structure_analysis(provider, review_snapshot, state=state)
        else:
            result = await run_vs1a(
                provider, spans, chapter_id=f"chapter:{state.project_id}:0001",
                state=state, pause_structure_review=True,
            )
        structure = result.story_structure
        if structure is None:
            raise ValueError("analysis did not assemble a structure")
        if result.structure_review_snapshot is None and (
            set(result.pending_review_ids) - {line.id for line in structure.dialogues}
        ):
            mark_failed(state, "ANALYZE_STRUCTURE_REVIEW_UNSUPPORTED", task)
            return
        empty_script = CanonicalScreenplay(
            id=f"screenplay:{state.project_id}:analysis", project_id=state.project_id, scenes=[],
        )
        if not validate_references(
            source_spans=spans, structure=structure, screenplay=empty_script,
        ).passed:
            raise ValueError("structure references invalid")
        if not validate_evidence_integrity(
            source_spans=spans, structure=structure, screenplay=empty_script,
        ).passed:
            raise ValueError("structure evidence invalid")
        # No pending review is NOT a running ADAPT job: wait for explicit resume.
        ready = result.state.model_copy(deep=True, update={
            "lifecycle_status": (
                RunLifecycleStatus.WAITING_REVIEW if result.pending_review_ids
                else RunLifecycleStatus.PENDING
            ),
            "progress": 0.35,
        })
        code = "ANALYZE_PUBLISH_FAILED"
        with get_session() as session:
            publish_analysis(
                session, original=state, result=ready, structure=structure, data_dir=data_dir,
                review_snapshot=result.structure_review_snapshot,
            )
    except asyncio.CancelledError:
        mark_failed(state, "ANALYZE_CANCELLED", task)
        raise
    except ClaimStaleError:
        pass
    except VS1AExecutionError as exc:
        mark_failed(state, exc.code, exc.task)
    except Exception:  # noqa: BLE001 — execution boundary must redact Provider/file payloads
        mark_failed(state, code, task)

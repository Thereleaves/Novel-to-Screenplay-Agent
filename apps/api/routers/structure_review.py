"""Version-bound structure review; acceptance never invokes a model."""
from __future__ import annotations

import hashlib
import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from apps.api import analysis_runner
from apps.api.config import settings
from apps.api.deps import get_db
from apps.api.routers.runtime import ResumeAcceptedResponse
from packages.agent import AgentState, RunLifecycleStatus, RunStatus, to_run_status
from packages.agent.structure_normalization import RawUnresolved
from packages.agent.structure_review import (
    StructureReviewSnapshot,
    confirm_structure_item,
    resolve_alias_conflict,
)
from packages.domain import Phase, StoryStructure, Task
from packages.storage.analysis import publish_analysis
from packages.storage.models import AgentRun, ReviewDecisionReceipt
from packages.storage.single_scene_runtime import ClaimStaleError, conditional_write_checkpoint
from packages.storage.structure_review import load_structure_review

router = APIRouter(tags=["structure-review"])


class StructureReviewResponse(BaseModel):
    artifact_id: str
    fingerprint: str
    snapshot: StructureReviewSnapshot
    run_status: RunStatus
    replayed: bool = False
    structure: StoryStructure
    unresolved: list[RawUnresolved]
    pending_review_ids: list[str]


class StructureDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision_id: str = Field(min_length=1, pattern=r"^\S+$")
    expected_artifact_id: str = Field(min_length=1)
    expected_fingerprint: str = Field(min_length=1)
    action: Literal["RESOLVE_ALIAS", "CONFIRM"]
    alias: str | None = None
    target_character_id: str | None = None
    review_id: str | None = None


class ContinueStructureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_artifact_id: str = Field(min_length=1)
    expected_fingerprint: str = Field(min_length=1)


def _error(status, code, message):
    return HTTPException(status_code=status, detail={"code": code, "message": message})


def _state(db, run_id):
    row = db.get(AgentRun, run_id)
    if row is None:
        raise _error(404, "RUN_NOT_FOUND", "运行不存在")
    try:
        state = AgentState.model_validate_json(row.checkpoint)
        if state.run_id != run_id or state.project_id != row.project_id:
            raise ValueError("owner mismatch")
        return state
    except ValueError:
        raise _error(500, "STATE_UNREADABLE", "运行记录无法读取") from None


def _snapshot(db, state):
    try:
        snapshot = load_structure_review(db, state)
    except (ValueError, OSError, KeyError):
        raise _error(500, "STRUCTURE_REVIEW_UNREADABLE", "复核快照无法读取，请勿继续生成") from None
    if snapshot is None:
        raise _error(404, "STRUCTURE_REVIEW_NOT_FOUND", "当前运行没有结构复核快照")
    return snapshot


def _response(state, snapshot, *, replayed=False):
    core = snapshot.normalized()
    return StructureReviewResponse(artifact_id=state.structure_artifact_id,
        fingerprint=snapshot.fingerprint(), snapshot=snapshot,
        run_status=to_run_status(state), replayed=replayed,
        structure=core.structure, unresolved=core.unresolved, pending_review_ids=core.pending_review_ids)


def _check_version(state, snapshot, body):
    if (state.structure_artifact_id != body.expected_artifact_id
            or snapshot.fingerprint() != body.expected_fingerprint):
        raise _error(409, "STRUCTURE_REVIEW_STALE", "结构版本已变化，请重新加载后复核")
    if state.pending_review_ids != snapshot.normalized().pending_review_ids:
        raise _error(409, "STRUCTURE_REVIEW_STATE_MISMATCH", "待审状态与快照不一致，请勿继续")
    if state.phase != Phase.REVIEW or state.lifecycle_status not in {
        RunLifecycleStatus.WAITING_REVIEW, RunLifecycleStatus.PENDING,
    } or state.task != Task.EXTRACT_STRUCTURE:
        raise _error(409, "STRUCTURE_REVIEW_NOT_AVAILABLE", "当前运行不处于结构复核阶段")


@router.get("/api/runs/{run_id}/structure-review", response_model=StructureReviewResponse)
def get_structure_review(run_id: str, db=Depends(get_db)):
    state = _state(db, run_id)
    return _response(state, _snapshot(db, state))


@router.post("/api/runs/{run_id}/structure-review/accept", response_model=StructureReviewResponse)
def accept_structure_review(run_id: str, body: StructureDecision, db=Depends(get_db)):
    state = _state(db, run_id)
    fingerprint = hashlib.sha256(json.dumps(
        {"route": "structure-review", **body.model_dump()}, sort_keys=True,
        ensure_ascii=False, separators=(",", ":"),
    ).encode("utf-8")).hexdigest()
    from sqlalchemy import select
    receipt = db.scalar(select(ReviewDecisionReceipt).where(
        ReviewDecisionReceipt.run_id == run_id, ReviewDecisionReceipt.decision_id == body.decision_id,
    ))
    if receipt is not None:
        if receipt.request_fingerprint != fingerprint:
            raise _error(409, "DECISION_ID_CONFLICT", "该决定编号已用于不同内容")
        # Exact replay of the committed response; never reapply against a newer snapshot.
        previous = AgentState.model_validate_json(receipt.response)
        return _response(previous, _snapshot(db, previous), replayed=True)
    snapshot = _snapshot(db, state)
    _check_version(state, snapshot, body)
    try:
        if body.action == "RESOLVE_ALIAS":
            if not body.alias or not body.target_character_id or body.review_id is not None:
                raise ValueError("invalid alias decision")
            updated = resolve_alias_conflict(snapshot, expected_fingerprint=body.expected_fingerprint,
                alias=body.alias, target_character_id=body.target_character_id)
        else:
            if not body.review_id or body.alias is not None or body.target_character_id is not None:
                raise ValueError("invalid confirmation")
            updated = confirm_structure_item(snapshot, expected_fingerprint=body.expected_fingerprint,
                                             review_id=body.review_id)
    except ValueError:
        raise _error(422, "STRUCTURE_DECISION_INVALID", "无法应用该决定：请选择有效候选，并先解决别名或实体冲突") from None
    core = updated.normalized()
    next_state = state.model_copy(deep=True, update={
        "pending_review_ids": core.pending_review_ids,
        "lifecycle_status": RunLifecycleStatus.WAITING_REVIEW if core.pending_review_ids
        else RunLifecycleStatus.PENDING,
    })
    try:
        final = publish_analysis(db, original=state, result=next_state, structure=core.structure,
            data_dir=settings.project_data_dir, review_snapshot=updated, receipt={
                "decision_id": body.decision_id, "request_fingerprint": fingerprint,
                "review_id": body.review_id or body.alias, "action": body.action,
            })
    except ClaimStaleError:
        raise _error(409, "STRUCTURE_REVIEW_STALE", "结构已被其他请求更新，请刷新") from None
    except Exception:  # noqa: BLE001 — redact file/database payloads at HTTP boundary
        raise _error(500, "STRUCTURE_REVIEW_PERSIST_FAILED", "修正未能保存，请刷新后重试") from None
    return _response(final, updated)


@router.post("/api/runs/{run_id}/structure-review/continue", status_code=202,
             response_model=ResumeAcceptedResponse)
async def continue_analysis(run_id: str, body: ContinueStructureRequest, db=Depends(get_db)):
    state = _state(db, run_id)
    snapshot = _snapshot(db, state)
    _check_version(state, snapshot, body)
    core = snapshot.normalized()
    if state.pending_review_ids or core.pending_review_ids or core.unresolved:
        raise _error(409, "STRUCTURE_REVIEWS_OUTSTANDING", "请先处理全部结构复核项")
    claimed = state.model_copy(deep=True, update={"phase": Phase.ANALYZE,
        "task": Task.ATTRIBUTE_DIALOGUE, "lifecycle_status": RunLifecycleStatus.RUNNING})
    try:
        conditional_write_checkpoint(db, run_id=run_id,
            expected_checkpoint=state.model_dump_json(), state=claimed)
        db.commit()
    except ClaimStaleError:
        db.rollback()
        raise _error(409, "STRUCTURE_REVIEW_STALE", "该运行已被领取，请刷新状态") from None
    try:
        analysis_runner.spawn_analysis_job(state=claimed, data_dir=settings.project_data_dir,
                                           review_snapshot=snapshot)
    except Exception:  # noqa: BLE001 — dispatch errors must not expose provider settings
        analysis_runner.mark_failed(claimed, "ANALYZE_DISPATCH_FAILED", Task.ATTRIBUTE_DIALOGUE)
        raise _error(500, "ANALYZE_DISPATCH_FAILED", "台词分析任务无法派发") from None
    return ResumeAcceptedResponse(accepted=True, run_status=to_run_status(claimed))

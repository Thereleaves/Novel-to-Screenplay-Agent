"""A/C Runtime 契约 HTTP 接口（成员 C）。

按 ``notes/requirements/A_P0_REVIEW_RUNTIME_CONTRACT.md`` §2 发布五个端点：

- ``GET  /api/runs/{run_id}/structure``  结构快照（artifact 元数据 + canonical 结构 + RunStatus）
- ``GET  /api/projects/{project_id}/sources/{source_id}/spans``  原文证据 SourceSpan 集合
- ``POST /api/runs/{run_id}/reviews/{review_id}/accept``  接受台词复核（receipt 语义）
- ``POST /api/runs/{run_id}/resume``  显式继续执行（202）
- ``GET  /api/runs/{run_id}/results``  当前有效产物引用及内容

内容类型直接复用 Domain / Agent / RunStatus 模型，不复制第二套定义。
错误语义：未知 run/review/artifact → 404；过期结构版本、非待复核状态、
decision_id 内容冲突 → 409；非法 action、UNKNOWN 确认、越界角色 → 422，
并附机器可读 ``code``。
"""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict

from apps.api.config import settings
from apps.api.deps import get_db
from packages.agent import (
    AgentState,
    RunLifecycleStatus,
    accept_dialogue_review,
    to_run_status,
)
from packages.domain import (
    Phase,
    ReassignSpeakerCorrectionRule,
    ReassignSpeakerPayload,
    SourceSpan,
    StoryStructure,
)
from packages.storage import (
    ReceiptConflictError,
    VersionConflictError,
    find_receipt,
    fingerprint_request,
    persist_review_acceptance,
)
from packages.storage.models import (
    Artifact,
    Project,
    ReviewDecisionReceipt,
    SourceDocument,
)
from packages.storage.runs import load_run

router = APIRouter(tags=["runtime"])


class _ErrorDetail(BaseModel):
    """机器可读错误（契约 §2：code + detail，原文不进入异常日志）。"""

    model_config = ConfigDict(extra="forbid")

    code: str
    message: str


class AcceptReviewRequest(BaseModel):
    """接受台词复核请求体（契约 §2 请求示例的严格化）。"""

    model_config = ConfigDict(extra="forbid")

    decision_id: str
    expected_structure_artifact_id: str | None = None
    expected_speaker_id: str | None = None
    action: str = "CONFIRM"
    to_character_id: str | None = None


def _load_state(db, run_id: str) -> AgentState:
    try:
        return load_run(db, run_id)
    except KeyError:
        raise HTTPException(
            status_code=404,
            detail=_ErrorDetail(code="RUN_NOT_FOUND", message=f"run not found: {run_id}").model_dump(),
        )


def _load_structure(db, state: AgentState) -> tuple[Artifact, StoryStructure]:
    if state.structure_artifact_id is None:
        raise HTTPException(
            status_code=404,
            detail=_ErrorDetail(
                code="STRUCTURE_NOT_READY",
                message="run has no bound structure artifact yet",
            ).model_dump(),
        )
    artifact = db.get(Artifact, state.structure_artifact_id)
    if artifact is None or artifact.type != "structure":
        raise HTTPException(
            status_code=404,
            detail=_ErrorDetail(
                code="ARTIFACT_NOT_FOUND",
                message=f"structure artifact not found: {state.structure_artifact_id}",
            ).model_dump(),
        )
    try:
        payload = json.loads(__import__("pathlib").Path(artifact.path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise HTTPException(
            status_code=500,
            detail=_ErrorDetail(
                code="ARTIFACT_UNREADABLE",
                message=f"structure artifact file is unreadable: {artifact.id}",
            ).model_dump(),
        )
    return artifact, StoryStructure.model_validate(payload)


def _stale_receipt_response(db, receipt: ReviewDecisionReceipt, run_id: str) -> dict[str, Any]:
    state = AgentState.model_validate_json(receipt.response)
    return {
        "decision_id": receipt.decision_id,
        "structure_artifact_id": receipt.structure_artifact_id,
        "run_status": to_run_status(state).model_dump(mode="json"),
        "stale_artifact_ids": json.loads(receipt.stale_artifact_ids),
        "replayed": True,
    }


@router.get("/api/runs/{run_id}/structure")
def get_run_structure(run_id: str, db=Depends(get_db)):
    """结构快照：当前绑定 artifact 元数据 + canonical StoryStructure + RunStatus。"""
    state = _load_state(db, run_id)
    artifact, structure = _load_structure(db, state)
    return {
        "artifact_id": artifact.id,
        "version": artifact.version,
        "schema_version": artifact.schema_version,
        "structure": structure.model_dump(mode="json"),
        "run_status": to_run_status(state).model_dump(mode="json"),
    }


@router.get("/api/projects/{project_id}/sources/{source_id}/spans")
def get_source_spans(project_id: str, source_id: str, db=Depends(get_db)):
    """原文证据：canonical SourceSpan 集合；校验 project/source 所属关系。"""
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(
            status_code=404,
            detail=_ErrorDetail(code="PROJECT_NOT_FOUND", message=f"project not found: {project_id}").model_dump(),
        )
    source = db.get(SourceDocument, source_id)
    if source is None or source.project_id != project_id:
        raise HTTPException(
            status_code=404,
            detail=_ErrorDetail(
                code="SOURCE_NOT_FOUND",
                message=f"source not found in project: {source_id}",
            ).model_dump(),
        )
    spans_path = source.text_path.replace("normalized.txt", "spans.json")
    try:
        raw = json.loads(_read_file(spans_path))
    except (OSError, ValueError):
        raise HTTPException(
            status_code=500,
            detail=_ErrorDetail(
                code="SPANS_UNREADABLE",
                message=f"span file is unreadable for source: {source_id}",
            ).model_dump(),
        )
    spans = [SourceSpan.model_validate(item).model_dump(mode="json") for item in raw]
    return {"source_id": source.id, "project_id": project_id, "spans": spans}


def _read_file(path: str) -> str:
    from pathlib import Path

    return Path(path).read_text(encoding="utf-8")


@router.post("/api/runs/{run_id}/reviews/{review_id}/accept")
def accept_review(run_id: str, review_id: str, request: AcceptReviewRequest, db=Depends(get_db)):
    """接受台词复核：receipt 重放 → 纯函数 → 原子提交 → 显式结果。"""
    state = _load_state(db, run_id)
    if review_id in request.__dict__.get("review_id", ""):  # pragma: no cover
        pass  # review_id 只来自 URL；请求体不含该字段（extra=forbid 已拒绝）

    payload = request.model_dump(mode="json")
    payload["review_id"] = review_id

    # 步骤 1：receipt 查重与指纹比对
    receipt = find_receipt(db, run_id=run_id, decision_id=request.decision_id)
    if receipt is not None:
        if receipt.request_fingerprint != fingerprint_request(payload):
            raise HTTPException(
                status_code=409,
                detail=_ErrorDetail(
                    code="DECISION_ID_CONFLICT",
                    message="decision_id already used with a different request body",
                ).model_dump(),
            )
        return _stale_receipt_response(db, receipt, run_id)

    # 步骤 2：版本依据校验 + 读取 canonical 结构
    artifact, structure = _load_structure(db, state)
    if (
        request.expected_structure_artifact_id is not None
        and request.expected_structure_artifact_id != artifact.id
    ):
        raise HTTPException(
            status_code=409,
            detail=_ErrorDetail(
                code="STALE_STRUCTURE_VERSION",
                message=(
                    f"expected structure {request.expected_structure_artifact_id}, "
                    f"current {artifact.id}"
                ),
            ).model_dump(),
        )

    # 语义校验提前到 HTTP 层可判定的部分（越界角色 → 422）
    if request.action not in {"CONFIRM", "REASSIGN_SPEAKER"}:
        raise HTTPException(
            status_code=422,
            detail=_ErrorDetail(
                code="INVALID_ACTION",
                message=f"action must be CONFIRM or REASSIGN_SPEAKER, got {request.action}",
            ).model_dump(),
        )
    if request.action == "CONFIRM" and request.to_character_id is not None:
        raise HTTPException(
            status_code=422,
            detail=_ErrorDetail(
                code="CONFIRM_FORBIDS_TARGET",
                message="CONFIRM must not carry to_character_id",
            ).model_dump(),
        )
    if request.action == "REASSIGN_SPEAKER" and not (request.to_character_id or "").strip():
        raise HTTPException(
            status_code=422,
            detail=_ErrorDetail(
                code="REASSIGN_REQUIRES_TARGET",
                message="REASSIGN_SPEAKER requires to_character_id",
            ).model_dump(),
        )

    # 组装 CorrectionRule（改派时）并调用 A 的纯函数
    correction: ReassignSpeakerCorrectionRule | None = None
    if request.action == "REASSIGN_SPEAKER":
        ordinal = _next_correction_ordinal(structure)
        correction = ReassignSpeakerCorrectionRule(
            id=request.decision_id,
            project_id=state.project_id,
            scope="DIALOGUE",
            affected_ids=[review_id],
            created_by=request.decision_id,
            version=1,
            payload=ReassignSpeakerPayload(
                dialogue_line_id=review_id,
                from_character_id=request.expected_speaker_id,
                to_character_id=request.to_character_id,  # type: ignore[arg-type]
            ),
        )
        _ = ordinal  # decision_id 必须与 correction.id 一致；序号仅用于未来规则分配

    try:
        acceptance = accept_dialogue_review(
            state,
            structure,
            review_id=review_id,
            decision_id=request.decision_id,
            expected_speaker_id=request.expected_speaker_id,
            correction=correction,
        )
    except ValueError as exc:
        raise _map_acceptance_error(exc) from exc

    # 步骤 3-4：原子提交（结构文件 + artifact 索引 + checkpoint + receipt）
    try:
        outcome = persist_review_acceptance(
            db,
            acceptance=acceptance,
            decision_id=request.decision_id,
            request_payload=payload,
            data_dir=settings.project_data_dir,
            reviewer="user",
        )
    except VersionConflictError as exc:
        raise HTTPException(
            status_code=409,
            detail=_ErrorDetail(code="STALE_STRUCTURE_VERSION", message=str(exc)).model_dump(),
        ) from exc
    except ReceiptConflictError as exc:  # pragma: no cover - 唯一约束兜底
        raise HTTPException(
            status_code=409,
            detail=_ErrorDetail(code="DECISION_ID_CONFLICT", message=str(exc)).model_dump(),
        ) from exc

    return {
        "decision_id": request.decision_id,
        "structure_artifact_id": outcome.structure_artifact_id,
        "run_status": to_run_status(outcome.state).model_dump(mode="json"),
        "stale_artifact_ids": outcome.stale_artifact_ids,
        "replayed": outcome.replayed,
    }


def _map_acceptance_error(exc: ValueError) -> HTTPException:
    """把 A 纯函数的 ValueError 映射为 404/409/422 + 机器可读 code。"""
    message = str(exc)
    if "decision" in message.lower() or "replay" in message.lower():
        return HTTPException(
            status_code=409,
            detail=_ErrorDetail(code="DECISION_ALREADY_APPLIED", message=message).model_dump(),
        )
    if "active REVIEW run" in message or "not pending" in message:
        return HTTPException(
            status_code=409,
            detail=_ErrorDetail(code="REVIEW_NOT_PENDING", message=message).model_dump(),
        )
    if "reload the current structure" in message:
        return HTTPException(
            status_code=409,
            detail=_ErrorDetail(code="STALE_REVIEW_INPUT", message=message).model_dump(),
        )
    if "Unknown or inconsistent speaker" in message:
        return HTTPException(
            status_code=422,
            detail=_ErrorDetail(code="UNKNOWN_SPEAKER_CONFIRM", message=message).model_dump(),
        )
    if "another project" in message or "unique Character in the Scene cast" in message:
        return HTTPException(
            status_code=422,
            detail=_ErrorDetail(code="TARGET_CHARACTER_INVALID", message=message).model_dump(),
        )
    if "not found" in message or "Expected one pending" in message:
        return HTTPException(
            status_code=404,
            detail=_ErrorDetail(code="REVIEW_NOT_FOUND", message=message).model_dump(),
        )
    return HTTPException(
        status_code=422,
        detail=_ErrorDetail(code="REVIEW_ACCEPTANCE_INVALID", message=message).model_dump(),
    )


def _next_correction_ordinal(structure: StoryStructure) -> int:
    """结构中已有 dialogue 数量的下一位（未来通用规则分配；当前仅占位）。"""
    return len(structure.dialogues) + 1


@router.post("/api/runs/{run_id}/resume", status_code=202)
def resume_run(run_id: str, db=Depends(get_db)):
    """显式继续执行：ADAPT/PENDING 才可被首次领取；有未处理 review 时拒绝。"""
    state = _load_state(db, run_id)
    if state.pending_review_ids:
        raise HTTPException(
            status_code=409,
            detail=_ErrorDetail(
                code="REVIEWS_OUTSTANDING",
                message="resolve pending reviews before resume",
            ).model_dump(),
        )
    if state.phase is not Phase.ADAPT or state.lifecycle_status is not RunLifecycleStatus.PENDING:
        raise HTTPException(
            status_code=409,
            detail=_ErrorDetail(
                code="RESUME_NOT_AVAILABLE",
                message=(
                    f"resume requires ADAPT/PENDING, got "
                    f"{state.phase.value}/{state.lifecycle_status.value}"
                ),
            ).model_dump(),
        )
    # P0：调度器（真实 Provider ADAPT 执行）由后续集成 PR 接线；当前仅确认
    # 领取资格并把运行标记为 RUNNING，避免客户端把 202 误读为执行完成。
    updated = state.model_copy(deep=True, update={"lifecycle_status": RunLifecycleStatus.RUNNING})
    from packages.storage.runs import persist_run

    persist_run(db, updated)
    return {
        "run_status": to_run_status(updated).model_dump(mode="json"),
        "accepted": True,
    }


@router.get("/api/runs/{run_id}/results")
def get_run_results(run_id: str, db=Depends(get_db)):
    """当前有效产物：screenplay / rolebooks / validation 引用及规范内容；未就绪不返回 mock。"""
    state = _load_state(db, run_id)
    results: dict[str, Any] = {"run_status": to_run_status(state).model_dump(mode="json")}

    if state.screenplay_artifact_id:
        results["screenplay"] = _artifact_payload(db, state.screenplay_artifact_id)
    else:
        results["screenplay"] = None

    rolebooks = []
    for rolebook_id in state.rolebook_artifact_ids:
        rolebooks.append(_artifact_payload(db, rolebook_id))
    results["rolebooks"] = rolebooks
    results["validation"] = None  # P0 validation report artifact 尚未物化
    return results


def _artifact_payload(db, artifact_id: str) -> dict[str, Any]:
    artifact = db.get(Artifact, artifact_id)
    if artifact is None:
        raise HTTPException(
            status_code=404,
            detail=_ErrorDetail(
                code="ARTIFACT_NOT_FOUND", message=f"artifact not found: {artifact_id}"
            ).model_dump(),
        )
    try:
        content = json.loads(_read_file(artifact.path))
    except (OSError, ValueError):
        raise HTTPException(
            status_code=500,
            detail=_ErrorDetail(
                code="ARTIFACT_UNREADABLE", message=f"artifact file unreadable: {artifact_id}"
            ).model_dump(),
        )
    return {
        "artifact_id": artifact.id,
        "type": artifact.type,
        "version": artifact.version,
        "schema_version": artifact.schema_version,
        "content": content,
    }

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
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from apps.api.config import settings
from apps.api.deps import get_db
from packages.agent import (
    AgentState,
    RunLifecycleStatus,
    RunStatus,
    accept_dialogue_review,
    to_run_status,
)
from packages.domain import (
    CanonicalScreenplay,
    Phase,
    ReassignSpeakerCorrectionRule,
    ReassignSpeakerPayload,
    Rolebook,
    SourceSpan,
    StoryStructure,
    ValidationReport,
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

    decision_id: str = Field(min_length=1, pattern=r"^\S(?:[\s\S]*\S)?$")
    expected_structure_artifact_id: str = Field(min_length=1, pattern=r"\S")
    expected_speaker_id: str | None = None
    action: str = "CONFIRM"
    to_character_id: str | None = None


# ---- 成功响应模型（C/D OpenAPI 契约：每个 200/202 schema 非空，复用共享类型）----


class StructureSnapshotResponse(BaseModel):
    """``GET /api/runs/{run_id}/structure``：结构快照。"""

    model_config = ConfigDict(extra="forbid")

    artifact_id: str
    source_id: str | None = None
    version: int
    schema_version: str
    structure: StoryStructure
    run_status: RunStatus


class SourceSpansResponse(BaseModel):
    """``GET /api/projects/{project_id}/sources/{source_id}/spans``：原文证据集合。"""

    model_config = ConfigDict(extra="forbid")

    source_id: str
    project_id: str
    spans: list[SourceSpan]


class AcceptReviewResponse(BaseModel):
    """``POST /api/runs/{run_id}/reviews/{review_id}/accept``：首次提交与重放同形。"""

    model_config = ConfigDict(extra="forbid")

    decision_id: str
    structure_artifact_id: str
    run_status: RunStatus
    stale_artifact_ids: list[str]
    replayed: bool


class ResumeAcceptedResponse(BaseModel):
    """``POST /api/runs/{run_id}/resume``（202）。

    ``accepted=True`` 只表示运行被领取并派发后台执行（lifecycle → RUNNING）；
    执行是异步的，本响应不代表剧本已生成，结果以 ``GET /results`` 的真实
    投影为准。执行中的 run 再次 resume → 409 ``RESUME_ALREADY_RUNNING``。
    """

    model_config = ConfigDict(extra="forbid")

    accepted: bool
    run_status: RunStatus


class ArtifactEnvelope(BaseModel):
    """产物引用 + 规范内容的统一包装；内容类型按 artifact type 区分。"""

    model_config = ConfigDict(extra="forbid")

    artifact_id: str
    type: str
    version: int
    schema_version: str
    content: StoryStructure | CanonicalScreenplay | Rolebook | ValidationReport


class RunResultsResponse(BaseModel):
    """``GET /api/runs/{run_id}/results``：当前有效产物。

    未就绪语义：``screenplay=None`` 表示尚未生成；``rolebooks=[]`` 表示尚无
    任何角色本；``validation=None`` 表示验证报告产物未物化（P0 现状）。
    """

    model_config = ConfigDict(extra="forbid")

    run_status: RunStatus
    screenplay: ArtifactEnvelope | None
    rolebooks: list[ArtifactEnvelope]
    validation: ArtifactEnvelope | None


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


def _stale_receipt_response(receipt: ReviewDecisionReceipt) -> AcceptReviewResponse:
    state = AgentState.model_validate_json(receipt.response)
    return AcceptReviewResponse(
        decision_id=receipt.decision_id,
        structure_artifact_id=receipt.structure_artifact_id,
        run_status=to_run_status(state),
        stale_artifact_ids=json.loads(receipt.stale_artifact_ids),
        replayed=True,
    )


@router.get(
    "/api/runs/{run_id}/structure",
    response_model=StructureSnapshotResponse,
)
def get_run_structure(run_id: str, db=Depends(get_db)) -> StructureSnapshotResponse:
    """结构快照：当前绑定 artifact 元数据 + canonical StoryStructure + RunStatus。"""
    state = _load_state(db, run_id)
    artifact, structure = _load_structure(db, state)
    return StructureSnapshotResponse(
        artifact_id=artifact.id,
        source_id=state.source_artifact_id,
        version=artifact.version,
        schema_version=artifact.schema_version,
        structure=structure,
        run_status=to_run_status(state),
    )


@router.get(
    "/api/projects/{project_id}/sources/{source_id}/spans",
    response_model=SourceSpansResponse,
)
def get_source_spans(project_id: str, source_id: str, db=Depends(get_db)) -> SourceSpansResponse:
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
    spans = [SourceSpan.model_validate(item) for item in raw]
    return SourceSpansResponse(source_id=source.id, project_id=project_id, spans=spans)


def _read_file(path: str) -> str:
    from pathlib import Path

    return Path(path).read_text(encoding="utf-8")


@router.post(
    "/api/runs/{run_id}/reviews/{review_id}/accept",
    response_model=AcceptReviewResponse,
)
def accept_review(
    run_id: str, review_id: str, request: AcceptReviewRequest, db=Depends(get_db)
) -> AcceptReviewResponse:
    """接受台词复核：receipt 重放 → 纯函数 → 原子提交 → 显式结果。"""
    state = _load_state(db, run_id)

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
        return _stale_receipt_response(receipt)

    # 步骤 2：版本依据校验 + 读取 canonical 结构
    artifact, structure = _load_structure(db, state)
    if request.expected_structure_artifact_id != artifact.id:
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
            type="REASSIGN_SPEAKER",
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

    return AcceptReviewResponse(
        decision_id=request.decision_id,
        structure_artifact_id=outcome.structure_artifact_id,
        run_status=to_run_status(outcome.state),
        stale_artifact_ids=outcome.stale_artifact_ids,
        replayed=outcome.replayed,
    )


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


@router.post(
    "/api/runs/{run_id}/resume",
    status_code=202,
    response_model=ResumeAcceptedResponse,
)
def resume_run(run_id: str, db=Depends(get_db)) -> ResumeAcceptedResponse:
    """显式继续执行：ADAPT/PENDING 才可被首次领取；有未处理 review 时拒绝。

    202 仅表示运行被领取并已派发后台执行（lifecycle → RUNNING）；执行是异步
    的，本响应不代表剧本已生成，结果以 ``GET /results`` 的真实投影为准。
    """
    from apps.api.single_scene_runner import is_job_active, spawn_execution_job
    from packages.storage.single_scene_runtime import (
        ClaimStaleError,
        conditional_write_checkpoint,
        load_checkpoint_string,
    )

    # 单次读取：checkpoint 原串是唯一权威快照，state 由该串解析。
    # 校验、claimed_state 构造与条件更新的 expected 全部基于这一份快照——
    # 不在更新前另读"最新版本"，否则两次读取之间写入的新复核会被旧 state
    # 构造的 RUNNING 覆盖。
    try:
        snapshot = load_checkpoint_string(db, run_id)
    except KeyError as exc:
        raise HTTPException(
            status_code=404,
            detail=_ErrorDetail(code="RUN_NOT_FOUND", message=f"run not found: {run_id}").model_dump(),
        ) from exc
    try:
        state = AgentState.model_validate_json(snapshot)
    except ValidationError as exc:
        raise HTTPException(
            status_code=500,
            detail=_ErrorDetail(
                code="RESUME_STATE_UNREADABLE", message="run checkpoint is not readable"
            ).model_dump(),
        ) from exc

    if state.pending_review_ids:
        raise HTTPException(
            status_code=409,
            detail=_ErrorDetail(
                code="REVIEWS_OUTSTANDING",
                message="resolve pending reviews before resume",
            ).model_dump(),
        )
    # RUNNING 优先判"执行中"（跨进程也成立：claim 后 checkpoint 即 RUNNING），
    # 先于通用 ADAPT/PENDING 判定，避免在途重复 resume 被误报为 NOT_AVAILABLE。
    if state.lifecycle_status is RunLifecycleStatus.RUNNING:
        raise HTTPException(
            status_code=409,
            detail=_ErrorDetail(
                code="RESUME_ALREADY_RUNNING",
                message="run is currently executing; poll /results for outcome",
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
    if is_job_active(run_id):
        raise HTTPException(
            status_code=409,
            detail=_ErrorDetail(
                code="RESUME_ALREADY_RUNNING",
                message="an execution job for this run is already in progress",
            ).model_dump(),
        )
    # 原子 claim：条件 UPDATE（WHERE checkpoint == 快照原串）保证同一 run 只有一个
    # 领取者；claim 提交失败不发任何模型请求。claimed checkpoint 满足 A 契约
    # 前置（ADAPT/RUNNING、task=None、旧结果指针失效、结构版本不变）。
    claimed_state = state.model_copy(
        deep=True,
        update={
            "phase": Phase.ADAPT,
            "lifecycle_status": RunLifecycleStatus.RUNNING,
            "task": None,
            "screenplay_artifact_id": None,
            "rolebook_artifact_ids": [],
        },
    )
    try:
        conditional_write_checkpoint(
            db,
            run_id=run_id,
            expected_checkpoint=snapshot,
            state=claimed_state,
        )
        db.commit()
    except ClaimStaleError as exc:
        # 并发领取冲突：回滚且不派发、不调用 Provider
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=_ErrorDetail(
                code="RESUME_ALREADY_CLAIMED",
                message="run was claimed concurrently; reload current state",
            ).model_dump(),
        ) from exc
    except Exception as exc:
        # 数据库/基础设施故障：与"重复领取"区分，回滚且不派发
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=_ErrorDetail(
                code="RESUME_PERSISTENCE_FAILED",
                message="run could not be claimed; no execution was started",
            ).model_dump(),
        ) from exc

    # 派发后台执行；传入 claim 后的 checkpoint 串（即 DB 当前值，job 的全部
    # 写回都以它为 CAS 基线）——不是 claim 前的 PENDING 原串。重复派发被
    # 进程内注册表拒绝（不重复调用 Provider）。
    claimed_dump = claimed_state.model_dump_json()
    try:
        dispatched = spawn_execution_job(
            run_id=run_id,
            claimed_checkpoint=claimed_dump,
            data_dir=settings.project_data_dir,
        )
    except Exception as exc:
        # 派发本身失败：条件化还原为领取前状态，不把 run 永久留在 RUNNING
        _release_claim(db, run_id=run_id, claimed_checkpoint=claimed_dump, restore=state)
        raise HTTPException(
            status_code=500,
            detail=_ErrorDetail(
                code="RESUME_DISPATCH_FAILED",
                message="run could not be dispatched; claim was released",
            ).model_dump(),
        ) from exc
    if not dispatched:
        # 已在途任务仍持有 claim 时不还原；其余情况条件化收尾
        if not is_job_active(run_id):
            _release_claim(
                db, run_id=run_id, claimed_checkpoint=claimed_dump, restore=state
            )
        raise HTTPException(
            status_code=409,
            detail=_ErrorDetail(
                code="RESUME_ALREADY_RUNNING",
                message="an execution job for this run is already in progress",
            ).model_dump(),
        )
    return ResumeAcceptedResponse(accepted=True, run_status=to_run_status(claimed_state))


def _release_claim(
    db, *, run_id: str, claimed_checkpoint: str, restore: AgentState
) -> None:
    """派发失败的条件化收尾：把 run 还原为领取前快照（匹配 claim 才生效）。

    checkpoint 已被后续写入接管（新复核/新领取）时写回不生效且不覆盖新状态；
    数据库故障同样只回滚，不再抛出——调用方已经返回自己的错误响应。
    """
    from packages.storage.single_scene_runtime import conditional_write_checkpoint

    try:
        conditional_write_checkpoint(
            db,
            run_id=run_id,
            expected_checkpoint=claimed_checkpoint,
            state=restore,
        )
        db.commit()
    except Exception:  # noqa: BLE001  收尾失败不覆盖更新后的 checkpoint
        db.rollback()


@router.get(
    "/api/runs/{run_id}/results",
    response_model=RunResultsResponse,
)
def get_run_results(run_id: str, db=Depends(get_db)) -> RunResultsResponse:
    """当前有效产物：screenplay / rolebooks / validation 引用及规范内容；未就绪不返回 mock。"""
    state = _load_state(db, run_id)

    screenplay: ArtifactEnvelope | None = (
        _artifact_payload(db, state.screenplay_artifact_id)
        if state.screenplay_artifact_id
        else None
    )
    rolebooks = [_artifact_payload(db, rid) for rid in state.rolebook_artifact_ids]

    # validation 投影（C_INTEGRATION_PROPOSAL 方案三）：从当前 checkpoint 的
    # screenplay 指针沿固定关联精确解析；0 行 = null（真实未就绪），>1 行 =
    # 明确失败（不猜 latest，不取 project 任意最新报告）。
    validation: ArtifactEnvelope | None = None
    if state.screenplay_artifact_id:
        from packages.storage.single_scene_runtime import (
            resolve_validation_for_results,
        )

        validation_artifact = resolve_validation_for_results(
            db, screenplay_artifact_id=state.screenplay_artifact_id
        )
        if validation_artifact is not None:
            validation = _artifact_payload(db, validation_artifact.id)

    return RunResultsResponse(
        run_status=to_run_status(state),
        screenplay=screenplay,
        rolebooks=rolebooks,
        validation=validation,
    )


_ARTIFACT_CONTENT_MODELS: dict[str, tuple[type, ...]] = {
    "structure": (StoryStructure,),
    "screenplay": (CanonicalScreenplay,),
    "rolebook": (Rolebook,),
    "validation": (ValidationReport,),
}


def _artifact_payload(db, artifact_id: str) -> ArtifactEnvelope:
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
    models = _ARTIFACT_CONTENT_MODELS.get(artifact.type)
    if models is None:
        raise HTTPException(
            status_code=500,
            detail=_ErrorDetail(
                code="ARTIFACT_TYPE_UNKNOWN",
                message=f"unknown artifact type: {artifact.type}",
            ).model_dump(),
        )
    validated: Any = None
    error: Exception | None = None
    for model in models:
        try:
            validated = model.model_validate(content)
            break
        except Exception as exc:  # noqa: BLE001  逐类型尝试，记录最后一个错误
            error = exc
    if validated is None:
        raise HTTPException(
            status_code=500,
            detail=_ErrorDetail(
                code="ARTIFACT_CONTENT_INVALID",
                message=f"artifact content does not match its declared type: {artifact_id}",
            ).model_dump(),
        ) from error
    return ArtifactEnvelope(
        artifact_id=artifact.id,
        type=artifact.type,
        version=artifact.version,
        schema_version=artifact.schema_version,
        content=validated,
    )

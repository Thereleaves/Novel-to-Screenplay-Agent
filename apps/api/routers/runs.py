"""Run API：analyze 触发与状态查询（成员 C）。

对齐 A2 Runtime Contract：两个端点都直接返回
``from packages.agent import RunStatus``（由 ``to_run_status`` 投影得到），
不在此定义第二套 response 模型。
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from apps.api import analysis_runner
from apps.api.config import settings
from apps.api.deps import get_db
from packages.agent import AgentState, RunLifecycleStatus, RunStatus, to_run_status
from packages.domain import Phase
from packages.storage.models import AgentRun, Project, SourceDocument
from packages.storage.runs import load_run, persist_run

router = APIRouter(tags=["runs"])


@router.post(
    "/api/projects/{project_id}/runs/analyze",
    response_model=RunStatus,
    status_code=201,
)
async def create_analyze_run(project_id: str, db=Depends(get_db)):
    """发起一次 analyze 运行：新建 AgentState(phase=ANALYZE) 并返回其投影。"""
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在")

    source = db.scalars(
        select(SourceDocument).where(SourceDocument.project_id == project_id)
    ).first()
    if source is None:
        raise HTTPException(status_code=409, detail="请先上传源文档，再发起 analyze")

    active = db.scalar(select(AgentRun.id).where(
        AgentRun.project_id == project_id,
        AgentRun.status.in_(["RUNNING", "PENDING", "WAITING_REVIEW"]),
    ))
    if active:
        raise HTTPException(status_code=409, detail="已有未结束的运行，请先完成或查看该运行")

    run_id = f"run:{project_id}:{uuid.uuid4().hex}"
    state = AgentState(
        run_id=run_id,
        project_id=project_id,
        phase=Phase.ANALYZE,
        lifecycle_status=RunLifecycleStatus.RUNNING,
        source_artifact_id=source.id,
    )
    persist_run(db, state)
    try:
        analysis_runner.spawn_analysis_job(state=state, data_dir=settings.project_data_dir)
    except Exception:  # noqa: BLE001 — persist a safe dispatch failure, never leak payloads
        analysis_runner.mark_failed(state, "ANALYZE_DISPATCH_FAILED")
        raise HTTPException(status_code=500, detail="分析任务无法派发，未开始模型调用") from None
    return to_run_status(state)


@router.get("/api/runs/{run_id}", response_model=RunStatus)
def get_run(run_id: str, db=Depends(get_db)):
    """按 run_id 读回运行状态投影。"""
    try:
        state = load_run(db, run_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="运行不存在")
    return to_run_status(state)

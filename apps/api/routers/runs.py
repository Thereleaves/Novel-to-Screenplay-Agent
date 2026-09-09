"""Run API：analyze 触发与状态查询（成员 C）。

对齐 A2 Runtime Contract：两个端点都直接返回
``from packages.agent import RunStatus``（由 ``to_run_status`` 投影得到），
不在此定义第二套 response 模型。
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from apps.api.deps import get_db
from packages.agent import AgentState, RunLifecycleStatus, RunStatus, to_run_status
from packages.domain import Phase
from packages.storage.models import Project, SourceDocument
from packages.storage.runs import load_run, persist_run

router = APIRouter(tags=["runs"])


@router.post(
    "/api/projects/{project_id}/runs/analyze",
    response_model=RunStatus,
    status_code=201,
)
def create_analyze_run(project_id: str, db=Depends(get_db)):
    """发起一次 analyze 运行：新建 AgentState(phase=ANALYZE) 并返回其投影。"""
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在")

    source = db.scalars(
        select(SourceDocument).where(SourceDocument.project_id == project_id)
    ).first()
    if source is None:
        raise HTTPException(status_code=409, detail="请先上传源文档，再发起 analyze")

    run_id = f"run:{project_id}:{uuid.uuid4().hex[:8]}"
    state = AgentState(
        run_id=run_id,
        project_id=project_id,
        phase=Phase.ANALYZE,
        lifecycle_status=RunLifecycleStatus.RUNNING,
        source_artifact_id=source.id,
    )
    persist_run(db, state)
    return to_run_status(state)


@router.get("/api/runs/{run_id}", response_model=RunStatus)
def get_run(run_id: str, db=Depends(get_db)):
    """按 run_id 读回运行状态投影。"""
    try:
        state = load_run(db, run_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="运行不存在")
    return to_run_status(state)

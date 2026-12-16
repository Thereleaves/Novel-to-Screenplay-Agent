"""项目路由。"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select

from apps.api.deps import get_db
from packages.agent import AgentState, to_run_status
from packages.storage.models import AgentRun, Project, SourceDocument

router = APIRouter(prefix="/api/projects", tags=["projects"])


class CreateProjectRequest(BaseModel):
    name: str
    target_format: str = "short_drama"


class DraftSummary(BaseModel):
    source_sha256: str
    lines: int
    scored: int
    legacy: bool
    scoring: bool


class ProjectResponse(BaseModel):
    id: str
    name: str
    target_format: str
    status: str
    current_version: int
    latest_run_id: str | None = None
    draft_summary: DraftSummary | None = None


def _project_response(project, db):
    """Project cards are a read-only projection, never a second run authority."""
    from pathlib import Path

    from apps.api.config import settings
    from apps.api.fulltext_bridge import project_summary
    fulltext = project_summary(Path(settings.project_data_dir).parent, project.id)
    if fulltext:
        return {'id': project.id, 'name': project.name, 'target_format': project.target_format, **fulltext}
    row = db.scalars(select(AgentRun).where(AgentRun.project_id == project.id).order_by(
        AgentRun.created_at.desc(), AgentRun.id.desc(),
    ).limit(1)).first()
    status = "DRAFT"
    source = db.scalars(select(SourceDocument).where(
        SourceDocument.project_id == project.id,
    ).limit(1)).first()
    if source is not None:
        status = "SOURCE_UPLOADED"
    if row is not None:
        # Corrupt/latest records must not silently fall back to an older success.
        status = "FAILED"
        try:
            state = AgentState.model_validate_json(row.checkpoint)
            if state.project_id == project.id and state.run_id == row.id:
                run = to_run_status(state)
                if run.status.value == "COMPLETED":
                    status = "SCREENPLAY_READY" if state.screenplay_artifact_id else "FAILED"
                elif run.review_required and run.status.value != "FAILED":
                    status = "REVIEW_REQUIRED"
                elif run.status.value == "PENDING" and state.structure_artifact_id:
                    status = "ANALYZED"
                else:
                    status = run.status.value
        except ValueError:
            pass
    return {
        "id": project.id, "name": project.name, "target_format": project.target_format,
        "status": status, "current_version": project.current_version,
        "latest_run_id": row.id if row else None,
    }


@router.post("", response_model=ProjectResponse, status_code=201)
def create_project(body: CreateProjectRequest, db=Depends(get_db)):
    pid = "proj_" + uuid.uuid4().hex[:12]
    project = Project(id=pid, name=body.name, target_format=body.target_format)
    db.add(project)
    db.commit()
    return _project_response(project, db)


@router.get("", response_model=list[ProjectResponse])
def list_projects(db=Depends(get_db)):
    projects = db.scalars(select(Project).order_by(Project.created_at.desc())).all()
    return [_project_response(p, db) for p in projects]

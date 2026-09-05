"""项目路由。"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select

from apps.api.deps import get_db
from packages.storage.models import Project

router = APIRouter(prefix="/api/projects", tags=["projects"])


class CreateProjectRequest(BaseModel):
    name: str
    target_format: str = "short_drama"


class ProjectResponse(BaseModel):
    id: str
    name: str
    target_format: str
    status: str
    current_version: int


@router.post("", response_model=ProjectResponse, status_code=201)
def create_project(body: CreateProjectRequest, db=Depends(get_db)):
    pid = "proj_" + uuid.uuid4().hex[:12]
    project = Project(id=pid, name=body.name, target_format=body.target_format)
    db.add(project)
    db.commit()
    return {
        "id": project.id,
        "name": project.name,
        "target_format": project.target_format,
        "status": project.status,
        "current_version": project.current_version,
    }


@router.get("", response_model=list[ProjectResponse])
def list_projects(db=Depends(get_db)):
    projects = db.scalars(select(Project).order_by(Project.created_at.desc())).all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "target_format": p.target_format,
            "status": p.status,
            "current_version": p.current_version,
        }
        for p in projects
    ]

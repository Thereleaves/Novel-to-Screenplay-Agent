"""版本化 JSON 产物读写（对应工程文档 8.3）。

目录布局（相对 ``data_dir``）：

    {data_dir}/{project_id}/artifacts/{artifact_type}/v{version}.json

关系表 ``artifacts`` 只存索引（id/type/version/path/schema_version），
实际内容以 JSON 文件为准。每次 ``save_artifact`` 写入一个新版本，版本号
对同一 (project_id, artifact_type) 单调递增。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from packages.storage.models import Artifact


def _to_jsonable(data: BaseModel | dict[str, Any]) -> Any:
    if isinstance(data, BaseModel):
        return data.model_dump(mode="json")
    return data


def _artifact_path(
    data_dir: str | Path, project_id: str, artifact_type: str, version: int
) -> Path:
    return Path(data_dir) / project_id / "artifacts" / artifact_type / f"v{version}.json"


def save_artifact(
    session: Session,
    *,
    project_id: str,
    artifact_type: str,
    data: BaseModel | dict[str, Any],
    data_dir: str | Path,
    schema_version: str = "0.1",
    status: str = "created",
) -> Artifact:
    """写入一个新版本产物（JSON 文件 + artifacts 表索引），返回 Artifact 行。"""
    existing = session.execute(
        select(Artifact).where(
            Artifact.project_id == project_id, Artifact.type == artifact_type
        )
    ).scalars().all()
    version = max((a.version for a in existing), default=0) + 1

    path = _artifact_path(data_dir, project_id, artifact_type, version)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(_to_jsonable(data), ensure_ascii=False, indent=2), encoding="utf-8"
    )

    artifact = Artifact(
        id=f"{artifact_type}:{project_id}:v{version}",
        project_id=project_id,
        type=artifact_type,
        version=version,
        path=str(path),
        schema_version=schema_version,
        status=status,
    )
    session.add(artifact)
    session.commit()
    session.refresh(artifact)
    return artifact


def read_artifact(session: Session, *, artifact_id: str) -> tuple[Artifact, Any]:
    """按 id 读取产物行并反序列化 JSON，返回 (Artifact, data)。"""
    artifact = session.get(Artifact, artifact_id)
    if artifact is None:
        raise KeyError(f"artifact not found: {artifact_id}")
    data = json.loads(Path(artifact.path).read_text(encoding="utf-8"))
    return artifact, data


def read_latest_artifact(
    session: Session, *, project_id: str, artifact_type: str
) -> tuple[Artifact, Any]:
    """读取 (project_id, type) 的最新版本产物，返回 (Artifact, data)。"""
    artifact = session.execute(
        select(Artifact)
        .where(Artifact.project_id == project_id, Artifact.type == artifact_type)
        .order_by(Artifact.version.desc())
    ).scalars().first()
    if artifact is None:
        raise KeyError(f"no artifact for {project_id}/{artifact_type}")
    data = json.loads(Path(artifact.path).read_text(encoding="utf-8"))
    return artifact, data

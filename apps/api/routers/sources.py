"""源文档上传与解析路由。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import WithJsonSchema
from sqlalchemy import select

from apps.api.config import settings
from apps.api.deps import get_db
from packages.infra.parsing import count_hanzi, parse_file, parse_text
from packages.storage.models import Project, SourceDocument

router = APIRouter(prefix="/api/projects", tags=["sources"])

# Own this wire contract instead of inheriting version-dependent UploadFile
# schema hints. This changes documentation only, not multipart validation.
SourceUpload = Annotated[UploadFile, WithJsonSchema({
    "type": "string",
    "contentMediaType": "application/octet-stream",
    "format": "binary",
})]


@router.post("/{project_id}/sources")
async def create_source(
    project_id: str,
    file: SourceUpload | None = File(default=None),
    text: str = Form(default=""),
    filename: str = Form(default="pasted.txt"),
    db=Depends(get_db),
):
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在")

    existing = db.scalars(
        select(SourceDocument).where(SourceDocument.project_id == project_id)
    ).first()
    if existing is not None:
        raise HTTPException(status_code=409, detail="该项目已上传源文档（P0 每项目仅支持一个）")

    if file is not None:
        data = await file.read()
        doc = parse_file(data, filename=file.filename or filename)
        src_filename = file.filename or filename
    elif text.strip():
        doc = parse_text(text, filename=filename or "pasted.txt")
        src_filename = filename or "pasted.txt"
    else:
        raise HTTPException(status_code=400, detail="请上传文件或粘贴文本")

    hanzi = count_hanzi(doc.text)
    if hanzi > settings.max_source_hanzi:
        raise HTTPException(
            status_code=413,
            detail=f"文本过长（{hanzi} 汉字），P0 单章上限 {settings.max_source_hanzi} 汉字",
        )

    base = Path(settings.project_data_dir) / project_id / "source"
    base.mkdir(parents=True, exist_ok=True)
    norm_path = base / "v001_normalized.txt"
    spans_path = base / "v001_spans.json"
    norm_path.write_text(doc.text, encoding="utf-8")
    spans_path.write_text(
        json.dumps([s.model_dump() for s in doc.spans], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    src = SourceDocument(
        id=f"src:{project_id}:001",
        project_id=project_id,
        filename=src_filename,
        sha256=doc.source_hash,
        text_path=str(norm_path),
        version=1,
    )
    db.add(src)
    db.commit()

    return {
        "source_id": src.id,
        "document_id": doc.document_id,
        "source_hash": doc.source_hash,
        "span_count": len(doc.spans),
        "chapter_count": len(doc.chapters),
        "char_count": len(doc.text),
        "chapters": [c.model_dump() for c in doc.chapters],
    }

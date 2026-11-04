"""Project reentry is derived from the latest owned canonical checkpoint."""
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from apps.api.routers.projects import _project_response
from packages.agent import AgentState
from packages.storage.db import Base
from packages.storage.models import AgentRun, Project, SourceDocument


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(Project(id="p", name="test"))
        session.commit()
        yield session
    engine.dispose()


def insert_run(db, run_id="r", **overrides):
    state = AgentState(run_id=run_id, project_id="p", source_artifact_id="source", **overrides)
    row = AgentRun(id=run_id, project_id="p", checkpoint=state.model_dump_json())
    db.add(row)
    db.commit()
    return row


@pytest.mark.parametrize(("fields", "expected"), [
    ({}, "PENDING"),
    ({"structure_artifact_id": "structure"}, "ANALYZED"),
    ({"lifecycle_status": "RUNNING"}, "RUNNING"),
    ({"pending_review_ids": ["line"]}, "REVIEW_REQUIRED"),
    ({"lifecycle_status": "COMPLETED", "screenplay_artifact_id": "script"}, "SCREENPLAY_READY"),
    ({"lifecycle_status": "FAILED", "errors": [{"code": "X", "message": "failed", "phase": "ADAPT"}]}, "FAILED"),
])
def test_project_status_uses_checkpoint_not_legacy_columns(db, fields, expected):
    insert_run(db, **fields)
    result = _project_response(db.get(Project, "p"), db)
    assert result["status"] == expected
    assert result["latest_run_id"] == "r"


@pytest.mark.parametrize("checkpoint", ["broken", AgentState(
    run_id="wrong", project_id="other", source_artifact_id="s",
    lifecycle_status="COMPLETED", screenplay_artifact_id="script",
).model_dump_json()])
def test_bad_latest_run_never_falls_back_to_old_success(db, checkpoint):
    old = insert_run(db, "old", lifecycle_status="COMPLETED", screenplay_artifact_id="script")
    old.created_at = datetime(2020, 1, 1, tzinfo=UTC)
    db.add(AgentRun(id="new", project_id="p", checkpoint=checkpoint))
    db.commit()
    result = _project_response(db.get(Project, "p"), db)
    assert result["status"] == "FAILED"
    assert result["latest_run_id"] == "new"


def test_uploaded_project_without_run(db):
    project = db.get(Project, "p")
    assert _project_response(project, db)["status"] == "DRAFT"
    db.add(SourceDocument(id="s", project_id="p", filename="a.txt", sha256="hash", text_path="unused"))
    db.commit()
    assert _project_response(project, db)["status"] == "SOURCE_UPLOADED"
    assert _project_response(project, db)["latest_run_id"] is None

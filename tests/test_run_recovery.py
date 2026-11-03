"""Operator fencing is explicit, version-bound and never resumes paid work."""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from packages.agent.state import RunLifecycleStatus
from packages.domain import Phase
from packages.storage.models import AgentRun
from packages.storage.run_recovery import checkpoint_digest, close_interrupted_run
from packages.storage.runs import load_run, persist_run
from tests.test_runtime_api import runtime_env  # noqa: F401


@pytest.fixture
def interrupted(runtime_env):  # noqa: F811
    with Session(runtime_env["engine"]) as session:
        state = runtime_env["state"].model_copy(update={
            "phase": Phase.ADAPT, "lifecycle_status": RunLifecycleStatus.RUNNING,
            "pending_review_ids": [], "task": None, "progress": 0.65,
            "screenplay_artifact_id": None, "rolebook_artifact_ids": [],
        })
        persist_run(session, state)
    return runtime_env, state


def test_explicit_closure_preserves_inputs_and_progress(interrupted):
    env, state = interrupted
    with Session(env["engine"]) as session:
        failed = close_interrupted_run(
            session, run_id=state.run_id,
            expected_checkpoint_sha256=checkpoint_digest(state.model_dump_json()), workers_stopped=True,
        )
        session.commit()
    with Session(env["engine"]) as session:
        restored = load_run(session, state.run_id)
        assert restored == failed
        assert restored.lifecycle_status is RunLifecycleStatus.FAILED
        assert restored.progress == 0.65
        assert restored.structure_artifact_id == state.structure_artifact_id
        assert restored.errors[-1].code == "EXECUTION_INTERRUPTED_BY_OPERATOR"
        assert not restored.errors[-1].retryable
        assert restored.screenplay_artifact_id is None
        with pytest.raises(ValueError, match="CHECKPOINT_CHANGED"):
            close_interrupted_run(session, run_id=state.run_id,
                                  expected_checkpoint_sha256=checkpoint_digest(state.model_dump_json()),
                                  workers_stopped=True)


@pytest.mark.parametrize("damage", ["no_ack", "stale", "completed", "pending", "analyze", "output"])
def test_recovery_rejections_never_modify_state(interrupted, damage):
    env, state = interrupted
    if damage == "completed":
        state.lifecycle_status = RunLifecycleStatus.COMPLETED
    elif damage == "pending":
        state.lifecycle_status = RunLifecycleStatus.PENDING
    elif damage == "analyze":
        state.phase = Phase.ANALYZE
    elif damage == "output":
        state.screenplay_artifact_id = "screenplay:existing:v1"
    with Session(env["engine"]) as session:
        persist_run(session, state)
    digest = "0" * 64 if damage == "stale" else checkpoint_digest(state.model_dump_json())
    with Session(env["engine"]) as session:
        before = session.get(AgentRun, state.run_id).checkpoint
        with pytest.raises(ValueError):
            close_interrupted_run(session, run_id=state.run_id,
                                  expected_checkpoint_sha256=digest, workers_stopped=damage != "no_ack")
        session.rollback()
        assert session.get(AgentRun, state.run_id).checkpoint == before


def invoke(database, run_id, *flags):
    return subprocess.run(
        [sys.executable, "scripts/close_interrupted_run.py", "--database", str(database),
         "--run-id", run_id, *flags], capture_output=True, text=True, timeout=10, check=False,
        env={**os.environ, "PYTHONPATH": ".", "DEEPSEEK_API_KEY": "", "PYTHON_DOTENV_DISABLED": "1"},
    )


def test_cli_readonly_then_explicit_execute(interrupted):
    env, state = interrupted
    database = Path(env["engine"].url.database)
    before = hashlib.sha256(database.read_bytes()).hexdigest()
    preview = invoke(database, state.run_id)
    assert preview.returncode == 0, preview.stderr
    output = json.loads(preview.stdout)
    assert output["mode"] == "READ_ONLY" and output["eligible"]
    assert hashlib.sha256(database.read_bytes()).hexdigest() == before
    assert invoke(database, state.run_id, "--execute").returncode == 2
    assert hashlib.sha256(database.read_bytes()).hexdigest() == before
    result = invoke(database, state.run_id, "--execute", "--confirm-workers-stopped",
                    "--expected-checkpoint-sha256", output["checkpoint_sha256"])
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["status"] == "FAILED"


def test_cli_missing_database_never_creates_file(tmp_path):
    target = tmp_path / "missing.db"
    assert invoke(target, "run:missing").returncode == 1
    assert not target.exists()


def test_stale_session_cannot_close_newer_checkpoint(interrupted):
    from packages.storage.single_scene_runtime import ClaimStaleError

    env, state = interrupted
    with Session(env["engine"]) as stale_session:
        cached = stale_session.get(AgentRun, state.run_id)
        digest = checkpoint_digest(cached.checkpoint)
        with Session(env["engine"]) as other:
            newer = state.model_copy(update={"progress": 0.9})
            persist_run(other, newer)
        with pytest.raises(ClaimStaleError):
            close_interrupted_run(stale_session, run_id=state.run_id,
                                  expected_checkpoint_sha256=digest, workers_stopped=True)
        stale_session.rollback()
    with Session(env["engine"]) as fresh:
        assert load_run(fresh, state.run_id) == newer

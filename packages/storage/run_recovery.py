"""Explicit operator fencing of an interrupted ADAPT run; never retries work."""
from __future__ import annotations

import hashlib

from sqlalchemy.orm import Session

from packages.agent.state import AgentError, AgentState, RunLifecycleStatus
from packages.domain import Phase
from packages.storage.models import AgentRun
from packages.storage.single_scene_runtime import conditional_write_checkpoint


def checkpoint_digest(checkpoint: str) -> str:
    return hashlib.sha256(checkpoint.encode("utf-8")).hexdigest()


def recovery_eligible(state: AgentState) -> bool:
    return (
        state.lifecycle_status is RunLifecycleStatus.RUNNING
        and state.phase is Phase.ADAPT and state.task is None
        and state.structure_artifact_id is not None
        and not state.pending_review_ids
        and state.screenplay_artifact_id is None and not state.rolebook_artifact_ids
    )


def close_interrupted_run(
    session: Session, *, run_id: str, expected_checkpoint_sha256: str,
    workers_stopped: bool,
) -> AgentState:
    """Fence the exact observed claim and terminalize it without publishing.

    Caller must stop all processes that could own the run, not just inspect a
    process-local registry. This acknowledgement is not automatic liveness proof.
    Commit belongs to the caller; no model, file deletion, new run or retry occurs.
    """
    if not workers_stopped:
        raise ValueError("WORKER_STOP_ACK_REQUIRED")
    row = session.get(AgentRun, run_id)
    if row is None:
        raise ValueError("RUN_NOT_FOUND")
    checkpoint = row.checkpoint
    if checkpoint_digest(checkpoint) != expected_checkpoint_sha256:
        raise ValueError("CHECKPOINT_CHANGED")
    state = AgentState.model_validate_json(checkpoint)
    if state.run_id != run_id or not recovery_eligible(state):
        raise ValueError("RECOVERY_NOT_ELIGIBLE")
    failed = AgentState.model_validate({
        **state.model_dump(mode="python"),
        "lifecycle_status": RunLifecycleStatus.FAILED,
        "errors": [*state.errors, AgentError(
            code="EXECUTION_INTERRUPTED_BY_OPERATOR",
            message="Operator closed an interrupted run; no automatic retry or candidate publication.",
            phase=Phase.ADAPT, retryable=False,
        )][-5:],
    })
    conditional_write_checkpoint(
        session, run_id=run_id, expected_checkpoint=checkpoint, state=failed,
    )
    return failed

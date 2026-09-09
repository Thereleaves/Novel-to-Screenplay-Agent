"""Pure deterministic routing and public projection helpers for A2."""

from __future__ import annotations

from packages.agent.state import AgentState, RunLifecycleStatus, RunStatus
from packages.domain import Phase


def needs_review(state: AgentState) -> bool:
    """Return whether unresolved review items exist; no duplicate flag is stored."""

    return bool(state.pending_review_ids)


def next_phase(state: AgentState, *, has_repairable_issues: bool = False) -> Phase:
    """Return the next P0 phase without executing tools or mutating state."""

    routes = {
        Phase.INGEST: Phase.ANALYZE,
        Phase.ADAPT: Phase.DERIVE,
        Phase.DERIVE: Phase.VERIFY,
        Phase.REPAIR: Phase.VERIFY,
        Phase.EXPORT: Phase.EXPORT,
    }
    if state.phase is Phase.ANALYZE:
        return Phase.REVIEW if needs_review(state) else Phase.ADAPT
    if state.phase is Phase.REVIEW:
        return Phase.REVIEW if needs_review(state) else Phase.ADAPT
    if state.phase is Phase.VERIFY:
        return Phase.REPAIR if has_repairable_issues else Phase.EXPORT
    return routes[state.phase]


def _result_artifact_id(state: AgentState) -> str:
    """Project the most advanced primary artifact without storing another pointer."""

    return (
        state.screenplay_artifact_id
        or state.structure_artifact_id
        or state.source_artifact_id
    )


def to_run_status(state: AgentState) -> RunStatus:
    """Return the stable external projection for a serializable internal state."""

    if state.lifecycle_status is RunLifecycleStatus.FAILED:
        status = RunLifecycleStatus.FAILED
    elif state.lifecycle_status is RunLifecycleStatus.COMPLETED:
        status = RunLifecycleStatus.COMPLETED
    elif needs_review(state):
        status = RunLifecycleStatus.WAITING_REVIEW
    elif state.lifecycle_status is RunLifecycleStatus.PENDING:
        status = RunLifecycleStatus.PENDING
    else:
        status = RunLifecycleStatus.RUNNING

    return RunStatus(
        run_id=state.run_id,
        project_id=state.project_id,
        phase=state.phase,
        task=state.task,
        status=status,
        progress=state.progress,
        review_required=needs_review(state),
        result_artifact_id=_result_artifact_id(state),
        error=state.errors[-1] if state.errors else None,
    )

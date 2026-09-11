import pytest

from packages.agent import (
    AgentError,
    AgentState,
    RunLifecycleStatus,
    needs_review,
    next_phase,
    to_run_status,
)
from packages.domain import Phase, Task


def make_state(**overrides: object) -> AgentState:
    data: dict[str, object] = {
        "run_id": "run:demo:0001",
        "project_id": "proj_demo",
        "source_artifact_id": "source:proj_demo:v1",
        "lifecycle_status": RunLifecycleStatus.RUNNING,
    }
    data.update(overrides)
    return AgentState.model_validate(data)


def test_needs_review_uses_pending_review_ids_only() -> None:
    assert needs_review(make_state(pending_review_ids=["review:1"])) is True
    assert needs_review(make_state(pending_review_ids=[])) is False


@pytest.mark.parametrize(
    ("phase", "expected"),
    [
        (Phase.INGEST, Phase.ANALYZE),
        (Phase.ADAPT, Phase.DERIVE),
        (Phase.DERIVE, Phase.VERIFY),
        (Phase.REPAIR, Phase.VERIFY),
        (Phase.EXPORT, Phase.EXPORT),
    ],
)
def test_linear_and_terminal_phase_routes(phase: Phase, expected: Phase) -> None:
    assert next_phase(make_state(phase=phase)) is expected


def test_analyze_routes_to_review_when_pending() -> None:
    state = make_state(phase=Phase.ANALYZE, pending_review_ids=["review:1"])

    assert next_phase(state) is Phase.REVIEW


def test_analyze_bypasses_review_when_clear() -> None:
    assert next_phase(make_state(phase=Phase.ANALYZE)) is Phase.ADAPT


def test_review_waits_while_items_are_pending() -> None:
    state = make_state(phase=Phase.REVIEW, pending_review_ids=["review:1"])

    assert next_phase(state) is Phase.REVIEW


def test_review_advances_when_items_are_cleared() -> None:
    assert next_phase(make_state(phase=Phase.REVIEW)) is Phase.ADAPT


def test_verify_routes_repairable_issues_to_repair() -> None:
    state = make_state(phase=Phase.VERIFY)

    assert next_phase(state, has_repairable_issues=True) is Phase.REPAIR


def test_verify_routes_clean_state_to_export() -> None:
    state = make_state(phase=Phase.VERIFY)

    assert next_phase(state, has_repairable_issues=False) is Phase.EXPORT


def test_next_phase_does_not_mutate_state() -> None:
    state = make_state(phase=Phase.ANALYZE, pending_review_ids=["review:1"])
    before = state.model_dump()

    next_phase(state)

    assert state.model_dump() == before


def test_pending_projection() -> None:
    status = to_run_status(
        make_state(
            lifecycle_status=RunLifecycleStatus.PENDING,
            phase=Phase.INGEST,
            task=Task.PARSE_SOURCE,
            progress=0,
        )
    )

    assert status.status is RunLifecycleStatus.PENDING
    assert status.review_required is False


def test_running_projection() -> None:
    status = to_run_status(
        make_state(phase=Phase.ANALYZE, task=Task.ATTRIBUTE_DIALOGUE, progress=0.4)
    )

    assert status.status is RunLifecycleStatus.RUNNING
    assert status.phase is Phase.ANALYZE
    assert status.task is Task.ATTRIBUTE_DIALOGUE
    assert status.progress == 0.4


def test_extract_structure_task_projects_to_run_status() -> None:
    status = to_run_status(
        make_state(
            phase=Phase.ANALYZE,
            task=Task.EXTRACT_STRUCTURE,
            progress=0.2,
        )
    )

    assert status.phase is Phase.ANALYZE
    assert status.task is Task.EXTRACT_STRUCTURE
    assert status.status is RunLifecycleStatus.RUNNING
    assert status.review_required is False


def test_pending_review_projection() -> None:
    status = to_run_status(
        make_state(phase=Phase.REVIEW, pending_review_ids=["review:1"])
    )

    assert status.status is RunLifecycleStatus.WAITING_REVIEW
    assert status.review_required is True


def test_failed_projection_uses_latest_error() -> None:
    earlier = AgentError(
        code="RETRY",
        message="First attempt failed.",
        phase=Phase.ANALYZE,
        retryable=True,
    )
    fatal = AgentError(
        code="PROVIDER_UNAVAILABLE",
        message="Provider unavailable.",
        phase=Phase.ANALYZE,
        retryable=False,
    )
    status = to_run_status(
        make_state(lifecycle_status=RunLifecycleStatus.FAILED, errors=[earlier, fatal])
    )

    assert status.status is RunLifecycleStatus.FAILED
    assert status.error == fatal


def test_completed_projection_is_explicit_not_phase_derived() -> None:
    still_running = to_run_status(make_state(phase=Phase.EXPORT))
    completed = to_run_status(
        make_state(phase=Phase.EXPORT, lifecycle_status=RunLifecycleStatus.COMPLETED)
    )

    assert still_running.status is RunLifecycleStatus.RUNNING
    assert completed.status is RunLifecycleStatus.COMPLETED


def test_projection_selects_most_advanced_primary_artifact() -> None:
    status = to_run_status(
        make_state(
            structure_artifact_id="structure:proj_demo:v1",
            screenplay_artifact_id="screenplay:proj_demo:v1",
            rolebook_artifact_ids=["rolebook:proj_demo:char:proj_demo:0001:v1"],
        )
    )

    assert status.result_artifact_id == "screenplay:proj_demo:v1"


def test_projection_is_json_round_trip_safe() -> None:
    status = to_run_status(make_state())

    assert type(status).model_validate_json(status.model_dump_json()) == status

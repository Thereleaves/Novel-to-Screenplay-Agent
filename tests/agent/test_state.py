from __future__ import annotations

from typing import get_args

import pytest
from pydantic import ValidationError

from packages.agent import AgentError, AgentState, RunLifecycleStatus, RunStatus
from packages.domain import Phase, Task, ValidationIssue


def make_state(**overrides: object) -> AgentState:
    data: dict[str, object] = {
        "run_id": "run:demo:0001",
        "project_id": "proj_demo",
        "source_artifact_id": "source:proj_demo:v1",
    }
    data.update(overrides)
    return AgentState.model_validate(data)


def make_error(**overrides: object) -> AgentError:
    data: dict[str, object] = {
        "code": "TOOL_TIMEOUT",
        "message": "The provider timed out.",
        "phase": Phase.ANALYZE,
        "task": Task.ATTRIBUTE_DIALOGUE,
        "retryable": True,
    }
    data.update(overrides)
    return AgentError.model_validate(data)


def test_agent_state_valid_construction() -> None:
    state = make_state(phase=Phase.ANALYZE, task=Task.ATTRIBUTE_DIALOGUE)

    assert state.run_id == "run:demo:0001"
    assert state.phase is Phase.ANALYZE
    assert state.task is Task.ATTRIBUTE_DIALOGUE


def test_agent_state_json_dump_and_round_trip() -> None:
    state = make_state(
        phase=Phase.VERIFY,
        lifecycle_status=RunLifecycleStatus.RUNNING,
        retry_count={"adapt_scene": 1},
        prompt_versions={"adapt_scene": "0.1.0"},
    )

    dumped = state.model_dump(mode="json")
    restored = AgentState.model_validate_json(state.model_dump_json())

    assert dumped["phase"] == "VERIFY"
    assert dumped["lifecycle_status"] == "RUNNING"
    assert restored == state


def test_extract_structure_task_survives_agent_state_json_round_trip() -> None:
    state = make_state(
        phase=Phase.ANALYZE,
        task=Task.EXTRACT_STRUCTURE,
        lifecycle_status=RunLifecycleStatus.RUNNING,
        prompt_versions={"structure_extract": "0.1"},
    )

    dumped = state.model_dump(mode="json")
    restored = AgentState.model_validate_json(state.model_dump_json())

    assert dumped["task"] == "EXTRACT_STRUCTURE"
    assert restored == state
    assert restored.task is Task.EXTRACT_STRUCTURE


def test_agent_state_rejects_extra_field() -> None:
    with pytest.raises(ValidationError):
        make_state(unexpected="value")


@pytest.mark.parametrize("retry_count", [{"task": -1}, {"task": -100}])
def test_agent_state_rejects_negative_retry(retry_count: dict[str, int]) -> None:
    with pytest.raises(ValidationError):
        make_state(retry_count=retry_count)


def test_agent_state_mutable_defaults_are_isolated() -> None:
    first = make_state(run_id="run:first")
    second = make_state(run_id="run:second")

    first.pending_review_ids.append("review:1")
    first.retry_count["task"] = 1
    first.prompt_versions["task"] = "0.1"

    assert second.pending_review_ids == []
    assert second.retry_count == {}
    assert second.prompt_versions == {}


def test_agent_state_reuses_shared_phase_task_and_validation_issue() -> None:
    issue = ValidationIssue(
        issue_code="INVALID_REFERENCE",
        severity="ERROR",
        message="Missing source span.",
        affected_ids=["src:missing"],
        repairable=True,
    )
    state = make_state(
        phase=Phase.VERIFY,
        task=Task.VALIDATE_REFERENCES,
        validation_issues=[issue],
    )

    assert type(state.phase) is Phase
    assert type(state.task) is Task
    assert type(state.validation_issues[0]) is ValidationIssue
    assert AgentState.model_fields["phase"].annotation is Phase
    assert Task in get_args(AgentState.model_fields["task"].annotation)
    assert ValidationIssue in get_args(AgentState.model_fields["validation_issues"].annotation)


def test_agent_error_serialization_and_extra_rejection() -> None:
    error = make_error(detail={"attempt": 2, "provider": "mock"})

    assert AgentError.model_validate_json(error.model_dump_json()) == error
    assert error.model_dump(mode="json")["phase"] == "ANALYZE"
    with pytest.raises(ValidationError):
        make_error(exception=RuntimeError("boom"))


def test_agent_error_detail_must_be_json_serializable() -> None:
    with pytest.raises(ValidationError):
        make_error(detail=object())


def test_failed_state_requires_error() -> None:
    with pytest.raises(ValidationError):
        make_state(lifecycle_status=RunLifecycleStatus.FAILED)


def test_waiting_review_state_requires_pending_review() -> None:
    with pytest.raises(ValidationError):
        make_state(lifecycle_status=RunLifecycleStatus.WAITING_REVIEW)


def test_completed_state_rejects_pending_review() -> None:
    with pytest.raises(ValidationError):
        make_state(
            lifecycle_status=RunLifecycleStatus.COMPLETED,
            pending_review_ids=["review:1"],
        )


@pytest.mark.parametrize("progress", [-0.01, 1.01])
def test_agent_state_rejects_invalid_progress(progress: float) -> None:
    with pytest.raises(ValidationError):
        make_state(progress=progress)


def test_run_status_rejects_invalid_progress() -> None:
    with pytest.raises(ValidationError):
        RunStatus(
            run_id="run:demo",
            project_id="proj_demo",
            phase=Phase.INGEST,
            status=RunLifecycleStatus.PENDING,
            progress=1.01,
            review_required=False,
        )


def test_run_status_lifecycle_invariants() -> None:
    with pytest.raises(ValidationError):
        RunStatus(
            run_id="run:demo",
            project_id="proj_demo",
            phase=Phase.REVIEW,
            status=RunLifecycleStatus.WAITING_REVIEW,
            review_required=False,
        )
    with pytest.raises(ValidationError):
        RunStatus(
            run_id="run:demo",
            project_id="proj_demo",
            phase=Phase.EXPORT,
            status=RunLifecycleStatus.COMPLETED,
            review_required=True,
        )

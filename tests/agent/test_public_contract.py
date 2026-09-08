from typing import get_args

from packages.agent import (
    AgentError,
    AgentState,
    RunLifecycleStatus,
    RunStatus,
    needs_review,
    next_phase,
    to_run_status,
)
from packages.domain import Phase, Task, ValidationIssue


def test_stable_public_imports() -> None:
    assert AgentState.__name__ == "AgentState"
    assert AgentError.__name__ == "AgentError"
    assert RunStatus.__name__ == "RunStatus"
    assert RunLifecycleStatus.__name__ == "RunLifecycleStatus"
    assert callable(needs_review)
    assert callable(next_phase)
    assert callable(to_run_status)


def test_runtime_contract_does_not_duplicate_domain_types() -> None:
    assert AgentState.model_fields["phase"].annotation is Phase
    assert Task in get_args(AgentState.model_fields["task"].annotation)
    assert ValidationIssue in get_args(AgentState.model_fields["validation_issues"].annotation)
    assert AgentError.model_fields["phase"].annotation is Phase
    assert RunStatus.model_fields["phase"].annotation is Phase

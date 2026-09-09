"""P0 Agent runtime state and external run-status contracts."""

from __future__ import annotations

from enum import Enum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints, model_validator

from packages.domain import Phase, Task, ValidationIssue

NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
NonNegativeInt = Annotated[int, Field(ge=0)]
Progress = Annotated[float, Field(ge=0.0, le=1.0)]


class AgentRuntimeModel(BaseModel):
    """Strict base model for serializable Agent runtime contracts."""

    model_config = ConfigDict(extra="forbid")


class RunLifecycleStatus(str, Enum):
    """Canonical lifecycle values shared by persistence and API adapters."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    WAITING_REVIEW = "WAITING_REVIEW"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class AgentError(AgentRuntimeModel):
    """A runtime, tool, or workflow failure distinct from artifact validation."""

    code: NonEmptyStr
    message: NonEmptyStr
    phase: Phase
    task: Task | None = None
    retryable: bool = False
    detail: JsonValue | None = None


class AgentState(AgentRuntimeModel):
    """Internal, JSON-serializable state for one P0 Agent run."""

    run_id: NonEmptyStr
    project_id: NonEmptyStr
    phase: Phase = Phase.INGEST
    task: Task | None = None
    lifecycle_status: RunLifecycleStatus = RunLifecycleStatus.PENDING
    progress: Progress = 0.0

    source_artifact_id: NonEmptyStr
    structure_artifact_id: NonEmptyStr | None = None
    screenplay_artifact_id: NonEmptyStr | None = None
    rolebook_artifact_ids: list[NonEmptyStr] = Field(default_factory=list)

    correction_rule_ids: list[NonEmptyStr] = Field(default_factory=list)
    pending_review_ids: list[NonEmptyStr] = Field(default_factory=list)
    validation_issues: list[ValidationIssue] = Field(default_factory=list)
    retry_count: dict[str, NonNegativeInt] = Field(default_factory=dict)
    prompt_versions: dict[str, str] = Field(default_factory=dict)
    errors: list[AgentError] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_lifecycle(self) -> AgentState:
        if self.lifecycle_status is RunLifecycleStatus.FAILED and not self.errors:
            raise ValueError("FAILED lifecycle_status requires at least one AgentError")
        if (
            self.lifecycle_status is RunLifecycleStatus.WAITING_REVIEW
            and not self.pending_review_ids
        ):
            raise ValueError("WAITING_REVIEW lifecycle_status requires pending_review_ids")
        if self.lifecycle_status is RunLifecycleStatus.COMPLETED and self.pending_review_ids:
            raise ValueError("COMPLETED lifecycle_status cannot have pending_review_ids")
        return self


class RunStatus(AgentRuntimeModel):
    """External projection returned by future run API endpoints."""

    run_id: NonEmptyStr
    project_id: NonEmptyStr
    phase: Phase
    task: Task | None = None
    status: RunLifecycleStatus
    progress: Progress = 0.0
    review_required: bool
    result_artifact_id: NonEmptyStr | None = None
    error: AgentError | None = None

    @model_validator(mode="after")
    def validate_lifecycle_projection(self) -> RunStatus:
        if self.status is RunLifecycleStatus.FAILED and self.error is None:
            raise ValueError("FAILED status requires an AgentError")
        if self.status is RunLifecycleStatus.WAITING_REVIEW and not self.review_required:
            raise ValueError("WAITING_REVIEW status requires review_required=true")
        if self.status is RunLifecycleStatus.COMPLETED and self.review_required:
            raise ValueError("COMPLETED status cannot require review")
        return self

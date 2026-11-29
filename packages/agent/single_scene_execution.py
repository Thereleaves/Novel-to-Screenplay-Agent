"""A-owned in-memory ADAPT → DERIVE → VERIFY; publication belongs to C."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator

from packages.agent.quote_repair import CALL_VERSION as QUOTE_REPAIR_VERSION
from packages.agent.state import AgentError, AgentState, NonEmptyStr, RunLifecycleStatus
from packages.agent.validation import (
    derive_rolebook,
    validate_evidence_integrity,
    validate_references,
    validate_rolebook_consistency,
    validate_source_order,
)
from packages.agent.vs1b import VS1BExecutionError, run_vs1b_one_scene
from packages.domain import (
    CanonicalScreenplay,
    Phase,
    ReviewStatus,
    Rolebook,
    ScreenplayBlockType,
    SourceSpan,
    StoryStructure,
    Task,
    ValidationReport,
)
from packages.infra.llm import LLMProvider


class SingleSceneInputError(ValueError):
    """Invalid checkpoint: no trustworthy state exists for a FAILED result."""

    code = "SINGLE_SCENE_STATE_INVALID"

    def __init__(self) -> None:
        super().__init__("Single-scene checkpoint is invalid; execution was not started.")


class _BoundedInvocation:
    """Observe actual logical dispatch, including unclassified helper failures."""

    def __init__(self, provider: LLMProvider, *, allow_quote_repair: bool = True) -> None:
        if type(allow_quote_repair) is not bool:
            raise ValueError("QUOTE_REPAIR_POLICY_MUST_BE_BOOLEAN")
        self.provider = provider
        self.max_calls = 2 if allow_quote_repair else 1
        self.logical_calls: Literal[0, 1, 2] = 0

    async def generate_json(self, **kwargs: Any) -> BaseModel:
        if self.logical_calls >= self.max_calls or (
            self.logical_calls == 1 and kwargs.get("prompt_version") != QUOTE_REPAIR_VERSION
        ):
            raise RuntimeError("Single-scene execution permits generation and one quote correction")
        self.logical_calls += 1
        return await self.provider.generate_json(**kwargs)

    async def generate_text(self, **kwargs: Any) -> str:
        raise RuntimeError("Single-scene execution requires structured output")


class SingleSceneCandidate(BaseModel):
    """A complete unpublished bundle, bound to the caller's claimed input version."""

    model_config = ConfigDict(extra="forbid")

    run_id: NonEmptyStr
    source_artifact_id: NonEmptyStr
    structure_artifact_id: NonEmptyStr
    scene_id: NonEmptyStr
    target_format: NonEmptyStr
    narrative_request_binding: str | None = None
    screenplay: CanonicalScreenplay
    rolebooks: list[Rolebook]
    validation: ValidationReport

    @model_validator(mode="after")
    def validate_bundle(self) -> SingleSceneCandidate:
        if not self.validation.passed:
            raise ValueError("A candidate must pass VERIFY")
        if len(self.screenplay.scenes) != 1:
            raise ValueError("A candidate must contain exactly one screenplay scene")
        if self.screenplay.scenes[0].source_scene_id != self.scene_id:
            raise ValueError("Candidate scene binding mismatch")
        speakers = list(
            dict.fromkeys(
                block.speaker_id
                for block in self.screenplay.scenes[0].blocks
                if block.block_type is ScreenplayBlockType.DIALOGUE
            )
        )
        if [book.character_id for book in self.rolebooks] != speakers:
            raise ValueError("Candidate must cover each dialogue speaker exactly once")
        if not validate_rolebook_consistency(
            screenplay=self.screenplay, rolebooks=self.rolebooks
        ).passed:
            raise ValueError("Candidate rolebooks must match deterministic derivation")
        return self


class SingleSceneExecutionResult(BaseModel):
    """Only READY_TO_PUBLISH exposes a candidate; it never marks a run completed."""

    model_config = ConfigDict(extra="forbid")

    outcome: Literal["BLOCKED_REVIEW", "FAILED", "READY_TO_PUBLISH"]
    state: AgentState
    logical_calls: Literal[0, 1, 2]
    candidate: SingleSceneCandidate | None = None
    validation: ValidationReport | None = None  # Failure diagnostics, not published results.

    @model_validator(mode="after")
    def validate_outcome(self) -> SingleSceneExecutionResult:
        if self.outcome == "READY_TO_PUBLISH":
            if self.candidate is None or self.logical_calls not in (1, 2):
                raise ValueError("READY_TO_PUBLISH requires a complete bounded-call candidate")
            if (
                self.state.phase is not Phase.VERIFY
                or self.state.lifecycle_status is not RunLifecycleStatus.RUNNING
                or self.state.task is not None
                or self.state.pending_review_ids
                or self.state.screenplay_artifact_id
                or self.state.rolebook_artifact_ids
            ):
                raise ValueError("A candidate cannot claim publication or bypass review")
            if (
                self.candidate.run_id != self.state.run_id
                or self.candidate.screenplay.project_id != self.state.project_id
                or self.candidate.source_artifact_id != self.state.source_artifact_id
                or self.candidate.structure_artifact_id != self.state.structure_artifact_id
            ):
                raise ValueError("Candidate checkpoint binding mismatch")
        else:
            if self.candidate is not None:
                raise ValueError("Non-success outcomes must not expose a candidate")
            if self.outcome == "FAILED":
                if self.state.lifecycle_status is not RunLifecycleStatus.FAILED:
                    raise ValueError("FAILED requires a failed checkpoint")
            elif (
                self.logical_calls != 0
                or self.state.phase is not Phase.REVIEW
                or self.state.lifecycle_status is not RunLifecycleStatus.WAITING_REVIEW
            ):
                raise ValueError("BLOCKED_REVIEW requires a zero-call paused checkpoint")
        return self


def _with_state(state: AgentState, **updates: object) -> AgentState:
    return AgentState.model_validate({**state.model_dump(mode="python"), **updates})


def _failure(
    state: AgentState,
    *,
    code: str,
    logical_calls: Literal[0, 1, 2],
    cause_type: str | None = None,
    block_ordinal: int | None = None,
    quote_rule: str | None = None,
    validation: ValidationReport | None = None,
) -> SingleSceneExecutionResult:
    # Do not persist str/repr(exc), raw responses, messages or original source text.
    error = AgentError(
        code=code,
        message="Single-scene execution failed; no candidate was published.",
        phase=state.phase,
        task=state.task,
        retryable=False,
        detail={"logical_calls": logical_calls, "cause_type": cause_type,
                **({"block_ordinal": block_ordinal} if block_ordinal is not None else {}),
                **({"quote_rule": quote_rule} if quote_rule is not None else {})},
    )
    failed = _with_state(
        state,
        task=None,
        lifecycle_status=RunLifecycleStatus.FAILED,
        errors=[*state.errors, error],
        validation_issues=validation.issues if validation else state.validation_issues,
    )
    return SingleSceneExecutionResult(
        outcome="FAILED",
        state=failed,
        logical_calls=logical_calls,
        validation=validation,
    )


def _validate(
    structure: StoryStructure,
    spans: list[SourceSpan],
    screenplay: CanonicalScreenplay,
    rolebooks: list[Rolebook],
) -> ValidationReport:
    reports = (
        validate_references(
            source_spans=spans, structure=structure, screenplay=screenplay, rolebooks=rolebooks
        ),
        validate_evidence_integrity(source_spans=spans, structure=structure, screenplay=screenplay),
        validate_rolebook_consistency(screenplay=screenplay, rolebooks=rolebooks),
        validate_source_order(source_spans=spans, structure=structure, screenplay=screenplay),
    )
    return ValidationReport(issues=[issue for report in reports for issue in report.issues])


async def execute_single_scene(
    provider: LLMProvider,
    structure: StoryStructure,
    source_spans: list[SourceSpan],
    *,
    state: AgentState,
    structure_artifact_id: str,
    scene_id: str,
    target_format: str,
    narrative_review: dict | None = None,
    allow_quote_repair: bool = True,
) -> SingleSceneExecutionResult:
    """Prepare a verified candidate after C's claim; no I/O or silent relabeling.

    C must load the exact artifact named here and recheck its version before
    atomic publication. Typed inputs are copied before awaiting the Provider.
    Cancellation propagates to C's job cleanup, rather than becoming success.
    The legacy bounded model QUOTE correction defaults to enabled; a trial with
    first-failure-stop must explicitly disable it (and Provider-internal retries).
    """
    invalid_state = False
    try:
        current = AgentState.model_validate(state.model_dump(mode="python", warnings=False))
    except Exception:  # noqa: BLE001 -- Do not expose checkpoint validation payloads.
        invalid_state = True
    if invalid_state:
        # Raise outside the handler so the error retains no sensitive exception context.
        raise SingleSceneInputError
    try:
        if type(allow_quote_repair) is not bool:
            raise ValueError("QUOTE_REPAIR_POLICY_MUST_BE_BOOLEAN")
        canonical = StoryStructure.model_validate(structure.model_dump(mode="python", warnings=False))
        spans = [
            SourceSpan.model_validate(span.model_dump(mode="python", warnings=False))
            for span in source_spans
        ]
    except Exception as exc:  # noqa: BLE001 -- Safe input boundary; cancellation propagates.
        return _failure(
            current,
            code="SINGLE_SCENE_CONTEXT_INVALID",
            logical_calls=0,
            cause_type=type(exc).__name__,
        )
    invocation = _BoundedInvocation(provider, allow_quote_repair=allow_quote_repair)
    calls: Literal[0, 1] = 0
    try:
        if (
            not structure_artifact_id
            or current.structure_artifact_id != structure_artifact_id
            or len(canonical.scenes) != 1
            or canonical.scenes[0].id != scene_id
            or current.phase not in {Phase.ADAPT, Phase.REVIEW}
            or current.lifecycle_status
            in {
                RunLifecycleStatus.FAILED,
                RunLifecycleStatus.COMPLETED,
            }
        ):
            return _failure(current, code="SINGLE_SCENE_CONTEXT_INVALID", logical_calls=0)

        pending = list(
            dict.fromkeys(
                [
                    *current.pending_review_ids,
                    *(
                        line.id
                        for line in canonical.dialogues
                        if line.review_status is ReviewStatus.PENDING
                    ),
                ]
            )
        )
        if pending:
            return SingleSceneExecutionResult(
                outcome="BLOCKED_REVIEW",
                logical_calls=0,
                state=_with_state(
                    current,
                    phase=Phase.REVIEW,
                    task=None,
                    lifecycle_status=RunLifecycleStatus.WAITING_REVIEW,
                    pending_review_ids=pending,
                ),
            )
        if (
            current.phase is not Phase.ADAPT
            or current.lifecycle_status is not RunLifecycleStatus.RUNNING
            or current.task is not None
            or current.screenplay_artifact_id
            or current.rolebook_artifact_ids
        ):
            return _failure(current, code="SINGLE_SCENE_CLAIM_INVALID", logical_calls=0)

        screenplay = CanonicalScreenplay(
            id=f"screenplay:{current.project_id}:{current.run_id}",
            project_id=current.project_id,
            scenes=[],
        )
        preflight = _validate(canonical, spans, screenplay, [])
        if not preflight.passed:
            return _failure(
                current,
                code="SINGLE_SCENE_INPUT_VALIDATION_FAILED",
                logical_calls=0,
                validation=preflight,
            )

        current = _with_state(current, task=Task.ADAPT_SCENE)
        adapted = await run_vs1b_one_scene(
            invocation,
            canonical,
            spans,
            scene_id=scene_id,
            state=current,
            target_format=target_format,
            narrative_review=narrative_review,
            allow_quote_repair=allow_quote_repair,
        )
        calls = invocation.logical_calls
        current = adapted.state
        if adapted.task_status == "NOT_RUN":
            return SingleSceneExecutionResult(
                outcome="BLOCKED_REVIEW",
                state=current,
                logical_calls=0,
            )
        assert adapted.screenplay_scene is not None
        screenplay.scenes = [adapted.screenplay_scene]
        current = _with_state(current, phase=Phase.DERIVE, task=Task.DERIVE_ROLEBOOK)
        speakers = list(
            dict.fromkeys(
                block.speaker_id
                for block in adapted.screenplay_scene.blocks
                if block.block_type is ScreenplayBlockType.DIALOGUE
            )
        )
        rolebooks = [derive_rolebook(screenplay, speaker) for speaker in speakers]
        current = _with_state(current, phase=Phase.VERIFY, task=Task.VALIDATE_REFERENCES)
        report = _validate(canonical, spans, screenplay, rolebooks)
        if not report.passed:
            return _failure(
                current, code="SINGLE_SCENE_VERIFY_FAILED", logical_calls=calls, validation=report
            )
        candidate = SingleSceneCandidate(
            run_id=current.run_id,
            source_artifact_id=current.source_artifact_id,
            structure_artifact_id=structure_artifact_id,
            scene_id=scene_id,
            target_format=target_format,
            screenplay=screenplay,
            rolebooks=rolebooks,
            validation=report,
            narrative_request_binding=(current.prompt_versions.get("narrative-request-binding")
                                       if narrative_review is not None else None),
        )
        current = _with_state(current, task=None, validation_issues=report.issues)
        return SingleSceneExecutionResult(
            outcome="READY_TO_PUBLISH",
            state=current,
            logical_calls=calls,
            candidate=candidate,
        )
    except VS1BExecutionError as exc:
        return _failure(
            current,
            code=exc.code,
            logical_calls=invocation.logical_calls,
            cause_type=exc.cause_type,
            block_ordinal=exc.block_ordinal,
            quote_rule=exc.quote_rule,
        )
    except Exception as exc:  # noqa: BLE001 -- Safe workflow boundary, not cancellation handling.
        return _failure(
            current,
            code="SINGLE_SCENE_STAGE_FAILED",
            logical_calls=invocation.logical_calls,
            cause_type=type(exc).__name__,
        )

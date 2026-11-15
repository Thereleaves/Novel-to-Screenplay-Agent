"""One bounded VS1B scene run over the frozen Provider and Prompt contracts.

There is no CLI, persistence, whole-project loop, or real Provider diagnostic in
this module. The integration is exercised with a test-only recording Provider.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from packages.agent import quote_repair
from packages.agent.screenplay_content import ScreenplayContentError
from packages.agent.screenplay_normalization import (
    EVIDENCE_NORMALIZATION_VERSION,
    BlockEvidenceRequiredError,
    EvidenceIDNormalization,
    QuoteFidelityError,
    RawScreenplayScene,
    normalize_duplicate_evidence,
    normalize_screenplay_scene,
    prepare_adapt_scene,
)
from packages.agent.state import AgentState
from packages.domain import Scene, ScreenplayScene, SourceSpan, StoryStructure, Task
from packages.infra.llm import LLMOutputTruncatedError, LLMProvider
from packages.prompts import screenplay_generate_v0_1


class VS1BExecutionError(RuntimeError):
    """Safe first-error classification without source or raw response content."""

    def __init__(
        self,
        code: str,
        *,
        scene_id: str,
        logical_calls: int,
        cause: BaseException,
    ) -> None:
        self.code = code
        self.scene_id = scene_id
        self.logical_calls = logical_calls
        self.cause_type = type(cause).__name__
        self.block_ordinal = cause.block_ordinal if isinstance(cause, BlockEvidenceRequiredError) else None
        super().__init__(
            f"{code} (task={Task.ADAPT_SCENE.value}, scene={scene_id}, "
            f"logical_calls={logical_calls}, cause={self.cause_type})"
        )


class VS1BResult(BaseModel):
    """One-scene in-memory result; no full CanonicalScreenplay is implied."""

    model_config = ConfigDict(extra="forbid")

    task_status: Literal["NOT_RUN", "SUCCEEDED"]
    state: AgentState
    screenplay_scene: ScreenplayScene | None = None
    logical_calls: Literal[0, 1, 2]
    normalization_repairs: list[EvidenceIDNormalization] = Field(default_factory=list)


def _selected_scene(structure: StoryStructure, scene_id: str) -> Scene:
    scenes = [scene for scene in structure.scenes if scene.id == scene_id]
    if len(scenes) != 1:
        raise ValueError(f"Expected one canonical Scene: {scene_id}")
    return scenes[0]


async def run_vs1b_one_scene(
    provider: LLMProvider,
    structure: StoryStructure,
    source_spans: list[SourceSpan],
    *,
    scene_id: str,
    state: AgentState,
    target_format: str,
) -> VS1BResult:
    """Plan → generation → at most one QUOTE correction → strict normalization."""

    try:
        scene = _selected_scene(structure, scene_id)
        plan = prepare_adapt_scene(
            state,
            scene=scene,
            structure=structure,
            source_spans=source_spans,
            target_format=target_format,
        )
    except (TypeError, ValueError, ValidationError) as exc:
        raise VS1BExecutionError(
            "VS1B_CONTEXT_INVALID", scene_id=scene_id, logical_calls=0, cause=exc
        ) from exc

    if plan.task_status == "NOT_RUN":
        return VS1BResult(
            task_status="NOT_RUN", state=plan.state, logical_calls=0
        )
    assert plan.messages is not None
    prompt_version = (
        f"{screenplay_generate_v0_1.PROMPT_ID}@"
        f"{screenplay_generate_v0_1.PROMPT_VERSION}"
    )
    messages = plan.messages
    original = None
    issues = []
    normalization_repairs = []
    for calls in (1, 2):
        try:
            response = await provider.generate_json(
                stage=Task.ADAPT_SCENE.value,
                messages=messages,
                response_model=RawScreenplayScene,
                model_tier=screenplay_generate_v0_1.MODEL_TIER,
                prompt_version=prompt_version if calls == 1 else quote_repair.CALL_VERSION,
                trace=[],
            )
        except LLMOutputTruncatedError as exc:
            # Incomplete JSON is not a transport failure or a repair candidate.
            # Preserve the fail-closed boundary; never retry with a larger budget here.
            raise VS1BExecutionError(
                "VS1B_OUTPUT_TRUNCATED", scene_id=scene_id, logical_calls=calls, cause=exc
            ) from exc
        except (ValidationError, ValueError) as exc:
            raise VS1BExecutionError(
                "VS1B_RAW_VALIDATION_FAILED", scene_id=scene_id, logical_calls=calls, cause=exc
            ) from exc
        except Exception as exc:
            raise VS1BExecutionError(
                "VS1B_PROVIDER_FAILED", scene_id=scene_id, logical_calls=calls, cause=exc
            ) from exc

        try:
            if not isinstance(response, BaseModel):
                raise TypeError("Provider.generate_json() must return a Pydantic BaseModel")
            candidate = RawScreenplayScene.model_validate(response.model_dump(mode="python"))
        except (TypeError, ValidationError, ValueError) as exc:
            raise VS1BExecutionError(
                "VS1B_RAW_VALIDATION_FAILED", scene_id=scene_id, logical_calls=calls, cause=exc
            ) from exc

        try:
            if original is not None:
                quote_repair.validate_repair_scope(original, candidate, issues)
            candidate, repairs = normalize_duplicate_evidence(candidate, response_call=calls)
            normalization_repairs.extend(repairs)
            screenplay_scene = normalize_screenplay_scene(
                candidate, scene=scene, structure=structure, source_spans=source_spans,
                project_id=state.project_id, target_format=target_format,
            )
        except (TypeError, ValidationError, ValueError) as exc:
            if calls == 1 and isinstance(exc, QuoteFidelityError):
                issues = quote_repair.quote_issues(
                    candidate,
                    [line for line in structure.dialogues if line.scene_id == scene_id],
                    source_spans,
                )
                if issues:
                    original = candidate.model_copy(deep=True)
                    messages = quote_repair.repair_messages(plan.messages, original, issues)
                    continue
            raise VS1BExecutionError(
                exc.code if isinstance(exc, (ScreenplayContentError, BlockEvidenceRequiredError))
                else "VS1B_NORMALIZATION_FAILED",
                scene_id=scene_id, logical_calls=calls, cause=exc
            ) from exc
        break

    data = plan.state.model_dump(mode="python")
    if calls == 2:
        data["prompt_versions"] = {
            **data["prompt_versions"], quote_repair.PROMPT_ID: quote_repair.PROMPT_VERSION,
        }
    data["task"] = None
    if normalization_repairs:
        data["prompt_versions"] = {**data["prompt_versions"],
            "screenplay_evidence_normalization": EVIDENCE_NORMALIZATION_VERSION}
    return VS1BResult(
        task_status="SUCCEEDED",
        state=AgentState.model_validate(data),
        screenplay_scene=screenplay_scene,
        logical_calls=calls,
        normalization_repairs=normalization_repairs,
    )

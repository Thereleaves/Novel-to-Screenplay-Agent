"""Minimal VS1A orchestration for real structure extraction.

The orchestration joins the existing C Provider protocol, B runtime prompt assets,
and A5.1a/A5.1b deterministic normalization.  It deliberately stops before
screenplay generation and keeps transport, prompt semantics, and shared Domain
contracts in their owner modules.
"""

from __future__ import annotations

from collections.abc import Sequence
from enum import Enum
from typing import Annotated, Protocol, TypeVar

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_serializer

from packages.agent.dialogue_normalization import (
    DialogueNormalizationResult,
    RawDialogueSet,
    assemble_story_structure,
    normalize_dialogue_set,
)
from packages.agent.dialogue_replay import AttributionReplay
from packages.agent.state import AgentState, RunLifecycleStatus
from packages.agent.structure_normalization import (
    RawStoryStructure,
    StructureCoreNormalizationResult,
    normalize_structure_core,
)
from packages.agent.structure_review import StructureReviewSnapshot
from packages.agent.transitions import needs_review, next_phase
from packages.domain import Character, Phase, Scene, SourceSpan, StoryStructure, Task
from packages.infra.llm import LLMCallRecord, LLMProvider, ModelTier
from packages.prompts import dialogue_attribute_v0_1, structure_extract_v0_1

NonNegativeOptionalInt = Annotated[int | None, Field(ge=0)]
ResponseModelT = TypeVar("ResponseModelT", bound=BaseModel)


class _HasID(Protocol):
    id: str


ItemWithIDT = TypeVar("ItemWithIDT", bound=_HasID)


class VS1AMode(str, Enum):
    """Supported checkpoints of the structure-only VS1A pipeline."""

    STRUCTURE = "structure"
    ONE_SCENE = "one-scene"
    FULL = "full"


class VS1AExecutionError(RuntimeError):
    """Safe stage-local failure that does not embed source or model output."""

    def __init__(
        self,
        code: str,
        *,
        task: Task,
        scene_id: str | None = None,
        cause: BaseException | None = None,
    ) -> None:
        self.code = code
        self.task = task
        self.scene_id = scene_id
        self.cause_type = type(cause).__name__ if cause is not None else None
        scene_suffix = f", scene={scene_id}" if scene_id is not None else ""
        cause_suffix = f", cause={self.cause_type}" if self.cause_type is not None else ""
        super().__init__(f"{code} (task={task.value}{scene_suffix}{cause_suffix})")


class VS1ACallTrace(BaseModel):
    """One logical Provider call with only observable telemetry."""

    model_config = ConfigDict(extra="forbid")

    phase: Phase
    task: Task
    prompt_version: str
    model_tier: ModelTier
    scene_id: str | None = None
    model: str | None = None
    latency_ms: NonNegativeOptionalInt = None
    input_tokens: NonNegativeOptionalInt = None
    output_tokens: NonNegativeOptionalInt = None
    repaired: bool | None = None
    retry_count: NonNegativeOptionalInt = None


class VS1AResult(BaseModel):
    """In-memory result of one VS1A checkpoint run."""

    model_config = ConfigDict(extra="forbid")

    mode: VS1AMode
    structure_core: StructureCoreNormalizationResult
    dialogue_results: list[DialogueNormalizationResult] = Field(default_factory=list)
    story_structure: StoryStructure | None = None
    pending_review_ids: list[str] = Field(default_factory=list)
    call_traces: list[VS1ACallTrace] = Field(default_factory=list)
    state: AgentState
    final_phase: Phase
    structure_review_snapshot: StructureReviewSnapshot | None = None
    attribution_replay: AttributionReplay | None = None

    @model_serializer(mode="wrap")
    def _omit_absent_replay(self, handler):
        value = handler(self)
        if self.attribution_replay is None:
            value.pop("attribution_replay", None)
        return value


def _prompt_version(prompt_id: str, version: str) -> str:
    return f"{prompt_id}@{version}"


def _logger_cursor(provider: LLMProvider) -> int | None:
    records = getattr(getattr(provider, "logger", None), "records", None)
    return len(records) if isinstance(records, list) else None


def _provider_records(
    provider: LLMProvider,
    *,
    cursor: int | None,
    trace_buffer: list[LLMCallRecord],
) -> list[LLMCallRecord]:
    if trace_buffer:
        return list(trace_buffer)
    records = getattr(getattr(provider, "logger", None), "records", None)
    if cursor is None or not isinstance(records, list):
        return []
    return [record for record in records[cursor:] if isinstance(record, LLMCallRecord)]


def _call_trace(
    *,
    task: Task,
    prompt_version: str,
    model_tier: ModelTier,
    scene_id: str | None,
    records: list[LLMCallRecord],
) -> VS1ACallTrace:
    repaired: bool | None = None
    if records:
        if any(record.repaired for record in records):
            repaired = True
        elif not any(record.stage.endswith(":repair") for record in records):
            repaired = False
    return VS1ACallTrace(
        phase=Phase.ANALYZE,
        task=task,
        prompt_version=prompt_version,
        model_tier=model_tier,
        scene_id=scene_id,
        model=records[-1].model if records else None,
        latency_ms=sum(record.latency_ms for record in records) if records else None,
        input_tokens=sum(record.prompt_tokens for record in records) if records else None,
        output_tokens=sum(record.completion_tokens for record in records) if records else None,
        repaired=repaired,
        # C's current Provider contract does not expose an exact retry count.
        retry_count=None,
    )


def _strict_response(response: BaseModel, response_model: type[ResponseModelT]) -> ResponseModelT:
    if not isinstance(response, BaseModel):
        raise TypeError("Provider.generate_json() must return a Pydantic BaseModel")
    return response_model.model_validate(response.model_dump(mode="python"))


async def _generate_json(
    provider: LLMProvider,
    *,
    task: Task,
    messages: list[dict[str, str]],
    response_model: type[ResponseModelT],
    model_tier: ModelTier,
    prompt_version: str,
    scene_id: str | None,
    provider_error_code: str,
    raw_error_code: str,
) -> tuple[ResponseModelT, VS1ACallTrace]:
    cursor = _logger_cursor(provider)
    trace_buffer: list[LLMCallRecord] = []
    try:
        response = await provider.generate_json(
            stage=task.value,
            messages=messages,
            response_model=response_model,
            model_tier=model_tier,
            prompt_version=prompt_version,
            trace=trace_buffer,
        )
    except (ValidationError, ValueError) as exc:
        raise VS1AExecutionError(
            raw_error_code,
            task=task,
            scene_id=scene_id,
            cause=exc,
        ) from exc
    except Exception as exc:
        raise VS1AExecutionError(
            provider_error_code,
            task=task,
            scene_id=scene_id,
            cause=exc,
        ) from exc

    try:
        validated = _strict_response(response, response_model)
    except (TypeError, ValidationError, ValueError) as exc:
        raise VS1AExecutionError(
            raw_error_code,
            task=task,
            scene_id=scene_id,
            cause=exc,
        ) from exc

    records = _provider_records(provider, cursor=cursor, trace_buffer=trace_buffer)
    return validated, _call_trace(
        task=task,
        prompt_version=prompt_version,
        model_tier=model_tier,
        scene_id=scene_id,
        records=records,
    )


def _unique_index(
    items: Sequence[ItemWithIDT],
    *,
    label: str,
) -> dict[str, ItemWithIDT]:
    result: dict[str, ItemWithIDT] = {}
    for item in items:
        if item.id in result:
            raise ValueError(f"{label} must use unique IDs: {item.id}")
        result[item.id] = item
    return result


def _scene_inputs(
    scene: Scene,
    *,
    characters: list[Character],
    source_spans: list[SourceSpan],
) -> tuple[list[Character], list[SourceSpan]]:
    if len(scene.cast_ids) != len(set(scene.cast_ids)):
        raise ValueError(f"Scene {scene.id} cast_ids must be unique")
    if len(scene.source_span_ids) != len(set(scene.source_span_ids)):
        raise ValueError(f"Scene {scene.id} source_span_ids must be unique")

    character_by_id = _unique_index(characters, label="characters")
    span_by_id = _unique_index(source_spans, label="source_spans")
    try:
        cast = [character_by_id[character_id] for character_id in scene.cast_ids]
    except KeyError as exc:
        raise ValueError(f"Scene {scene.id} references an unknown cast ID: {exc.args[0]}") from exc
    try:
        spans = [span_by_id[span_id] for span_id in scene.source_span_ids]
    except KeyError as exc:
        raise ValueError(f"Scene {scene.id} references an unknown SourceSpan: {exc.args[0]}") from exc

    return list(cast), list(spans)  # exact canonical Scene order and full coverage


def _select_one_scene(scenes: list[Scene]) -> Scene:
    if not scenes:
        raise ValueError("VS1A one-scene mode requires at least one canonical Scene")
    return next((scene for scene in scenes if len(scene.cast_ids) >= 2), scenes[0])


def _merge_pending(
    structure_pending: list[str],
    dialogue_results: list[DialogueNormalizationResult],
) -> list[str]:
    ordered = [
        *structure_pending,
        *(
            pending_id
            for result in dialogue_results
            for pending_id in result.pending_review_ids
        ),
    ]
    return list(dict.fromkeys(ordered))


def _state_for_call(
    state: AgentState,
    *,
    task: Task,
    prompt_id: str,
    prompt_version: str,
) -> AgentState:
    versions = dict(state.prompt_versions)
    versions[prompt_id] = prompt_version
    return state.model_copy(
        deep=True,
        update={
            "phase": Phase.ANALYZE,
            "task": task,
            "lifecycle_status": RunLifecycleStatus.RUNNING,
            "prompt_versions": versions,
        },
    )


async def run_vs1a(
    provider: LLMProvider,
    source_spans: list[SourceSpan],
    *,
    chapter_id: str,
    state: AgentState,
    mode: VS1AMode = VS1AMode.FULL,
    single_scene_only: bool = False,
    reject_structure_review: bool = False,
    pause_structure_review: bool = False,
    require_structure_review: bool = False,
) -> VS1AResult:
    """Run one VS1A checkpoint and stop before any screenplay task."""

    mode = VS1AMode(mode)
    if type(require_structure_review) is not bool:
        raise ValueError("require_structure_review must be a bool")
    if (pause_structure_review or require_structure_review) and (reject_structure_review or single_scene_only):
        raise ValueError("pause and reject structure-review policies are mutually exclusive")

    structure_prompt_version = _prompt_version(
        structure_extract_v0_1.PROMPT_ID,
        structure_extract_v0_1.PROMPT_VERSION,
    )
    working_state = _state_for_call(
        state,
        task=Task.EXTRACT_STRUCTURE,
        prompt_id=structure_extract_v0_1.PROMPT_ID,
        prompt_version=structure_extract_v0_1.PROMPT_VERSION,
    )
    structure_raw, structure_trace = await _generate_json(
        provider,
        task=Task.EXTRACT_STRUCTURE,
        messages=structure_extract_v0_1.build_messages(source_spans),
        response_model=RawStoryStructure,
        model_tier=structure_extract_v0_1.MODEL_TIER,
        prompt_version=structure_prompt_version,
        scene_id=None,
        provider_error_code="VS1A_STRUCTURE_PROVIDER_FAILED",
        raw_error_code="VS1A_STRUCTURE_RAW_VALIDATION_FAILED",
    )
    try:
        structure_core = normalize_structure_core(
            structure_raw,
            source_spans,
            project_id=working_state.project_id,
            chapter_id=chapter_id,
        )
    except Exception as exc:
        raise VS1AExecutionError(
            "VS1A_STRUCTURE_NORMALIZATION_FAILED",
            task=Task.EXTRACT_STRUCTURE,
            cause=exc,
        ) from exc

    # Preserve the legacy single-scene gate for callers that opt into it.
    if single_scene_only and len(structure_core.structure.scenes) != 1:
        raise VS1AExecutionError("ANALYZE_SINGLE_SCENE_REQUIRED", task=Task.EXTRACT_STRUCTURE)
    if (single_scene_only or reject_structure_review) and structure_core.pending_review_ids:
        raise VS1AExecutionError(
            "ANALYZE_STRUCTURE_REVIEW_UNSUPPORTED", task=Task.EXTRACT_STRUCTURE
        )

    call_traces = [structure_trace]
    # A high confidence score is not approval of scene boundaries or narrative
    # layers. Opt-in callers inspect even a technically valid core before paying
    # for per-scene attribution. Do not invent low-confidence review IDs.
    if require_structure_review or (pause_structure_review and (
        structure_core.pending_review_ids or structure_core.unresolved
    )):
        snapshot = StructureReviewSnapshot(
            project_id=working_state.project_id, chapter_id=chapter_id,
            raw=structure_raw.model_copy(deep=True),
            source_spans=[span.model_copy(deep=True) for span in source_spans],
        )
        structure_core = snapshot.normalized()
        pending = list(structure_core.pending_review_ids)
        paused = working_state.model_copy(deep=True, update={
            "phase": Phase.REVIEW,
            "lifecycle_status": RunLifecycleStatus.WAITING_REVIEW if pending else RunLifecycleStatus.PENDING,
            "pending_review_ids": pending,
        })
        return VS1AResult(
            mode=mode, structure_core=structure_core, story_structure=structure_core.structure,
            pending_review_ids=pending, call_traces=call_traces, state=paused,
            final_phase=Phase.REVIEW, structure_review_snapshot=snapshot,
        )
    return await _attribute_structure(
        provider, source_spans, structure_core=structure_core, working_state=working_state,
        mode=mode, call_traces=call_traces,
    )


async def continue_structure_analysis(
    provider: LLMProvider, snapshot: StructureReviewSnapshot, *, state: AgentState,
) -> VS1AResult:
    """Continue the reviewed core without repeating EXTRACT or changing IDs."""
    core = snapshot.normalized()
    if snapshot.project_id != state.project_id or core.pending_review_ids or core.unresolved:
        raise ValueError("structure review is not ready for dialogue attribution")
    return await _attribute_structure(
        provider, snapshot.source_spans, structure_core=core, working_state=state,
        mode=VS1AMode.FULL, call_traces=[],
    )


async def _attribute_structure(
    provider: LLMProvider, source_spans: list[SourceSpan], *,
    structure_core: StructureCoreNormalizationResult, working_state: AgentState,
    mode: VS1AMode, call_traces: list[VS1ACallTrace],
) -> VS1AResult:
    dialogue_results: list[DialogueNormalizationResult] = []
    if mode is VS1AMode.STRUCTURE:
        pending = _merge_pending(structure_core.pending_review_ids, dialogue_results)
        working_state = working_state.model_copy(deep=True, update={"pending_review_ids": pending})
        return VS1AResult(
            mode=mode,
            structure_core=structure_core,
            pending_review_ids=pending,
            call_traces=call_traces,
            state=working_state,
            final_phase=Phase.ANALYZE,
        )

    scenes = structure_core.structure.scenes
    selected_scenes = [_select_one_scene(scenes)] if mode is VS1AMode.ONE_SCENE else list(scenes)
    dialogue_prompt_version = _prompt_version(
        dialogue_attribute_v0_1.PROMPT_ID,
        dialogue_attribute_v0_1.PROMPT_VERSION,
    )
    for scene in selected_scenes:
        try:
            cast, scene_spans = _scene_inputs(
                scene,
                characters=structure_core.structure.characters,
                source_spans=source_spans,
            )
            messages = dialogue_attribute_v0_1.build_messages(scene, cast, scene_spans)
        except Exception as exc:
            raise VS1AExecutionError(
                "VS1A_DIALOGUE_CONTEXT_INVALID",
                task=Task.ATTRIBUTE_DIALOGUE,
                scene_id=scene.id,
                cause=exc,
            ) from exc

        working_state = _state_for_call(
            working_state,
            task=Task.ATTRIBUTE_DIALOGUE,
            prompt_id=dialogue_attribute_v0_1.PROMPT_ID,
            prompt_version=dialogue_attribute_v0_1.PROMPT_VERSION,
        )
        dialogue_raw, dialogue_trace = await _generate_json(
            provider,
            task=Task.ATTRIBUTE_DIALOGUE,
            messages=messages,
            response_model=RawDialogueSet,
            model_tier=dialogue_attribute_v0_1.MODEL_TIER,
            prompt_version=dialogue_prompt_version,
            scene_id=scene.id,
            provider_error_code="VS1A_DIALOGUE_PROVIDER_FAILED",
            raw_error_code="VS1A_DIALOGUE_RAW_VALIDATION_FAILED",
        )
        try:
            dialogue_result = normalize_dialogue_set(
                dialogue_raw,
                scene,
                structure_core.structure.characters,
                source_spans,
            )
        except Exception as exc:
            raise VS1AExecutionError(
                "VS1A_DIALOGUE_NORMALIZATION_FAILED",
                task=Task.ATTRIBUTE_DIALOGUE,
                scene_id=scene.id,
                cause=exc,
            ) from exc
        dialogue_results.append(dialogue_result)
        call_traces.append(dialogue_trace)

    pending = _merge_pending(structure_core.pending_review_ids, dialogue_results)
    working_state = working_state.model_copy(deep=True, update={"pending_review_ids": pending})
    if mode is VS1AMode.ONE_SCENE:
        return VS1AResult(
            mode=mode,
            structure_core=structure_core,
            dialogue_results=dialogue_results,
            pending_review_ids=pending,
            call_traces=call_traces,
            state=working_state,
            final_phase=Phase.ANALYZE,
        )

    try:
        story_structure = assemble_story_structure(structure_core, dialogue_results)
    except Exception as exc:
        raise VS1AExecutionError(
            "VS1A_STRUCTURE_ASSEMBLY_FAILED",
            task=Task.ATTRIBUTE_DIALOGUE,
            cause=exc,
        ) from exc

    review_required = needs_review(working_state)
    final_phase = next_phase(working_state)
    lifecycle = (
        RunLifecycleStatus.WAITING_REVIEW
        if review_required
        else RunLifecycleStatus.RUNNING
    )
    final_state = working_state.model_copy(
        deep=True,
        update={
            "phase": final_phase,
            "task": None,
            "lifecycle_status": lifecycle,
        },
    )
    return VS1AResult(
        mode=mode,
        structure_core=structure_core,
        dialogue_results=dialogue_results,
        story_structure=story_structure,
        pending_review_ids=pending,
        call_traces=call_traces,
        state=final_state,
        final_phase=final_phase,
    )

"""Thin offline-testable orchestration seam for the VS1A-S0 structure pipeline."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from packages.agent.dialogue_normalization import (
    DialogueNormalizationResult,
    RawDialogueSet,
    assemble_story_structure,
    normalize_dialogue_set,
)
from packages.agent.state import AgentState, RunLifecycleStatus
from packages.agent.structure_normalization import (
    RawStoryStructure,
    StructureCoreNormalizationResult,
    normalize_structure_core,
)
from packages.agent.transitions import needs_review, next_phase
from packages.domain import Character, Phase, Scene, SourceSpan, StoryStructure, Task
from packages.infra.llm import LLMProvider, ModelTier
from packages.prompts import dialogue_attribute_v0_1, structure_extract_v0_1

ResponseT = TypeVar("ResponseT", bound=BaseModel)


class _HasID(Protocol):
    id: str


ItemT = TypeVar("ItemT", bound=_HasID)


class VS1AS0Result(BaseModel):
    """Canonical result produced by the complete offline-testable S0 seam."""

    model_config = ConfigDict(extra="forbid")

    structure_core: StructureCoreNormalizationResult
    dialogue_results: list[DialogueNormalizationResult] = Field(default_factory=list)
    story_structure: StoryStructure
    pending_review_ids: list[str] = Field(default_factory=list)
    state: AgentState
    final_phase: Phase


def _prompt_version(prompt_id: str, version: str) -> str:
    return f"{prompt_id}@{version}"


def _index_unique(items: Sequence[ItemT], *, label: str) -> dict[str, ItemT]:
    result: dict[str, ItemT] = {}
    for item in items:
        if item.id in result:
            raise ValueError(f"{label} must use unique IDs: {item.id}")
        result[item.id] = item
    return result


def _scene_inputs(
    scene: Scene,
    *,
    characters: Sequence[Character],
    source_spans: Sequence[SourceSpan],
) -> tuple[list[Character], list[SourceSpan]]:
    """Recover the exact canonical cast and spans for one Scene, in Scene order."""

    if len(scene.cast_ids) != len(set(scene.cast_ids)):
        raise ValueError(f"Scene {scene.id} cast_ids must be unique")
    if len(scene.source_span_ids) != len(set(scene.source_span_ids)):
        raise ValueError(f"Scene {scene.id} source_span_ids must be unique")

    characters_by_id = _index_unique(characters, label="characters")
    spans_by_id = _index_unique(source_spans, label="source_spans")
    try:
        cast = [characters_by_id[character_id] for character_id in scene.cast_ids]
    except KeyError as exc:
        raise ValueError(
            f"Scene {scene.id} references an unknown Character: {exc.args[0]}"
        ) from exc
    try:
        spans = [spans_by_id[span_id] for span_id in scene.source_span_ids]
    except KeyError as exc:
        raise ValueError(
            f"Scene {scene.id} references an unknown SourceSpan: {exc.args[0]}"
        ) from exc
    return cast, spans


def _merge_pending(
    structure_pending: Sequence[str],
    dialogue_results: Sequence[DialogueNormalizationResult],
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


def _state_for_task(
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


async def _generate_json(
    provider: LLMProvider,
    *,
    task: Task,
    messages: list[dict[str, str]],
    response_model: type[ResponseT],
    model_tier: ModelTier,
    prompt_version: str,
) -> ResponseT:
    response = await provider.generate_json(
        stage=task.value,
        messages=messages,
        response_model=response_model,
        model_tier=model_tier,
        prompt_version=prompt_version,
        trace=None,
    )
    if not isinstance(response, BaseModel):
        raise TypeError("Provider.generate_json() must return a Pydantic model")
    return response_model.model_validate(response.model_dump(mode="python"))


async def run_vs1a_s0(
    provider: LLMProvider,
    source_spans: list[SourceSpan],
    *,
    chapter_id: str,
    state: AgentState,
) -> VS1AS0Result:
    """Run structure plus every canonical Scene dialogue call, stopping before ADAPT."""

    working_state = _state_for_task(
        state,
        task=Task.EXTRACT_STRUCTURE,
        prompt_id=structure_extract_v0_1.PROMPT_ID,
        prompt_version=structure_extract_v0_1.PROMPT_VERSION,
    )
    raw_structure = await _generate_json(
        provider,
        task=Task.EXTRACT_STRUCTURE,
        messages=structure_extract_v0_1.build_messages(source_spans),
        response_model=RawStoryStructure,
        model_tier=structure_extract_v0_1.MODEL_TIER,
        prompt_version=_prompt_version(
            structure_extract_v0_1.PROMPT_ID,
            structure_extract_v0_1.PROMPT_VERSION,
        ),
    )
    structure_core = normalize_structure_core(
        raw_structure,
        source_spans,
        project_id=working_state.project_id,
        chapter_id=chapter_id,
    )

    dialogue_results: list[DialogueNormalizationResult] = []
    for scene in structure_core.structure.scenes:
        cast, scene_spans = _scene_inputs(
            scene,
            characters=structure_core.structure.characters,
            source_spans=source_spans,
        )
        working_state = _state_for_task(
            working_state,
            task=Task.ATTRIBUTE_DIALOGUE,
            prompt_id=dialogue_attribute_v0_1.PROMPT_ID,
            prompt_version=dialogue_attribute_v0_1.PROMPT_VERSION,
        )
        raw_dialogue = await _generate_json(
            provider,
            task=Task.ATTRIBUTE_DIALOGUE,
            messages=dialogue_attribute_v0_1.build_messages(scene, cast, scene_spans),
            response_model=RawDialogueSet,
            model_tier=dialogue_attribute_v0_1.MODEL_TIER,
            prompt_version=_prompt_version(
                dialogue_attribute_v0_1.PROMPT_ID,
                dialogue_attribute_v0_1.PROMPT_VERSION,
            ),
        )
        dialogue_results.append(
            normalize_dialogue_set(
                raw_dialogue,
                scene,
                structure_core.structure.characters,
                source_spans,
            )
        )

    story_structure = assemble_story_structure(structure_core, dialogue_results)
    pending = _merge_pending(structure_core.pending_review_ids, dialogue_results)
    working_state = working_state.model_copy(
        deep=True,
        update={"pending_review_ids": pending},
    )
    review_required = needs_review(working_state)
    final_phase = next_phase(working_state)
    final_state = working_state.model_copy(
        deep=True,
        update={
            "phase": final_phase,
            "task": None,
            "lifecycle_status": (
                RunLifecycleStatus.WAITING_REVIEW
                if review_required
                else RunLifecycleStatus.RUNNING
            ),
        },
    )
    return VS1AS0Result(
        structure_core=structure_core,
        dialogue_results=dialogue_results,
        story_structure=story_structure,
        pending_review_ids=pending,
        state=final_state,
        final_phase=final_phase,
    )

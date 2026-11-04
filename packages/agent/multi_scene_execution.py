"""Offline sequential candidate orchestration. Never publishes or marks completion."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Literal

from packages.agent.multi_scene_plan import MultiScenePlan, build_multi_scene_plan
from packages.agent.single_scene_execution import _validate, execute_single_scene
from packages.agent.state import AgentState, RunLifecycleStatus
from packages.agent.validation import derive_rolebook
from packages.domain import (
    CanonicalScreenplay,
    Phase,
    Rolebook,
    ScreenplayBlockType,
    SourceSpan,
    StoryStructure,
    ValidationReport,
)
from packages.infra.llm import LLMProvider


@dataclass(frozen=True)
class MultiSceneCandidate:
    """In-memory only; future storage must recheck version/claim and validate again."""
    plan: MultiScenePlan
    source_artifact_id: str
    target_format: str
    screenplay: CanonicalScreenplay
    rolebooks: tuple[Rolebook, ...]
    validation: ValidationReport


@dataclass(frozen=True)
class MultiSceneResult:
    outcome: Literal["BLOCKED_REVIEW", "FAILED", "READY_CANDIDATE"]
    plan: MultiScenePlan
    logical_calls: int
    verified_scene_ids: tuple[str, ...] = ()
    failed_scene_id: str | None = None
    error_code: str | None = None
    candidate: MultiSceneCandidate | None = None


async def execute_multi_scene(
    provider: LLMProvider, structure: StoryStructure, source_spans: list[SourceSpan],
    *, state: AgentState, structure_artifact_id: str, target_format: str,
    before_scene: Callable[[str], Awaitable[None]] | None = None,
    after_scene: Callable[[str], Awaitable[None]] | None = None,
) -> MultiSceneResult:
    """Run all scenes; hooks may fence execution but never publish partial output.

    after_scene fires only after that scene verifies, before aggregate validation.
    Hook errors propagate to the owning runner without exposing a candidate.
    """
    # Plan validation is synchronous and rejects malformed inputs before any await.
    plan = build_multi_scene_plan(
        structure, source_spans, state=state, structure_artifact_id=structure_artifact_id,
    )
    if plan.status == "BLOCKED_REVIEW":
        return MultiSceneResult("BLOCKED_REVIEW", plan, 0)
    if (not isinstance(target_format, str) or not target_format.strip()
            or state.screenplay_artifact_id or state.rolebook_artifact_ids or state.task):
        return MultiSceneResult("FAILED", plan, 0, error_code="INVALID_EXECUTION_CONTEXT")
    # Snapshot all inputs before the first Provider await; never reread caller objects.
    story = StoryStructure.model_validate(structure.model_dump(mode="python"))
    spans = [SourceSpan.model_validate(s.model_dump(mode="python")) for s in source_spans]
    base = AgentState.model_validate(state.model_dump(mode="python"))
    scenes = {scene.id: scene for scene in story.scenes}
    completed = []
    verified: list[str] = []
    calls = 0
    for item in plan.scenes:
        if before_scene is not None:
            await before_scene(item.scene_id)
        scene_structure = StoryStructure(
            characters=story.characters, scenes=[scenes[item.scene_id]],
            dialogues=[line for line in story.dialogues if line.scene_id == item.scene_id],
        )
        scene_state = AgentState.model_validate({
            **base.model_dump(mode="python"), "phase": Phase.ADAPT,
            "lifecycle_status": RunLifecycleStatus.RUNNING, "task": None,
        })
        result = await execute_single_scene(
            provider, scene_structure,
            [s for s in spans if s.id in item.source_span_ids],
            state=scene_state, structure_artifact_id=structure_artifact_id,
            scene_id=item.scene_id, target_format=target_format,
        )
        calls += result.logical_calls
        if result.outcome != "READY_TO_PUBLISH":
            return MultiSceneResult(
                "FAILED", plan, calls, tuple(verified), item.scene_id,
                result.state.errors[-1].code if result.state.errors else "SCENE_NOT_READY",
            )
        completed.append(result.candidate.screenplay.scenes[0])
        verified.append(item.scene_id)
        if after_scene is not None:
            await after_scene(item.scene_id)
    # Derive whole-run rolebooks anew: concatenating per-scene books would duplicate
    # character IDs and leave all scene_order values at zero.
    try:
        screenplay = CanonicalScreenplay(
            id=f"screenplay:{base.project_id}:{base.run_id}",
            project_id=base.project_id, scenes=completed,
        )
        speakers = list(dict.fromkeys(
            block.speaker_id for scene in completed for block in scene.blocks
            if block.block_type is ScreenplayBlockType.DIALOGUE
        ))
        books = [derive_rolebook(screenplay, speaker) for speaker in speakers]
        report = _validate(story, spans, screenplay, books)
        if not report.passed:
            return MultiSceneResult(
                "FAILED", plan, calls, tuple(verified), error_code="AGGREGATE_VERIFY_FAILED",
            )
        candidate = MultiSceneCandidate(
            plan, base.source_artifact_id, target_format, screenplay, tuple(books), report,
        )
    except Exception:  # noqa: BLE001 -- Do not expose source-bearing diagnostics.
        return MultiSceneResult(
            "FAILED", plan, calls, tuple(verified), error_code="AGGREGATE_FAILED",
        )
    return MultiSceneResult("READY_CANDIDATE", plan, calls, tuple(verified), candidate=candidate)

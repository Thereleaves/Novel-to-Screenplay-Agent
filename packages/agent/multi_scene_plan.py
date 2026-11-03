"""Offline multi-scene preflight only; not a scheduler or publication contract.

P0 policy: one immutable structure version, disjoint paragraph ranges, sequential
scene order, and whole-run review gate. No source text, Provider, IDs, or I/O are
created here. Production single-scene resume remains unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from typing import Literal

from packages.agent.state import AgentState, RunLifecycleStatus
from packages.domain import Phase, ReviewStatus, SourceSpan, SpeakerType, StoryStructure


class MultiScenePlanError(ValueError):
    """Safe diagnostics: never include source material or validation payloads."""


@dataclass(frozen=True)
class ScenePlanItem:
    scene_id: str
    source_span_ids: tuple[str, ...]
    line_ids: tuple[str, ...]
    cast_ids: tuple[str, ...]


@dataclass(frozen=True)
class MultiScenePlan:
    run_id: str
    project_id: str
    structure_artifact_id: str
    status: Literal["READY", "BLOCKED_REVIEW"]
    scenes: tuple[ScenePlanItem, ...]
    pending_review_ids: tuple[str, ...]


def _require(condition: bool, code: str) -> None:
    if not condition:
        raise MultiScenePlanError(code)


def build_multi_scene_plan(
    structure: StoryStructure,
    source_spans: list[SourceSpan],
    *,
    state: AgentState,
    structure_artifact_id: str,
) -> MultiScenePlan:
    """Validate references and order; READY never means approved for publication."""
    invalid = False
    try:
        story = StoryStructure.model_validate(structure.model_dump(mode="python", warnings=False))
        spans = [SourceSpan.model_validate(s.model_dump(mode="python", warnings=False))
                 for s in source_spans]
        current = AgentState.model_validate(state.model_dump(mode="python", warnings=False))
    except Exception:  # noqa: BLE001 -- redact Pydantic/source diagnostics.
        invalid = True
    if invalid:
        raise MultiScenePlanError("INVALID_INPUT")
    _require(bool(structure_artifact_id)
             and current.structure_artifact_id == structure_artifact_id, "STALE_STRUCTURE")
    _require(current.phase in {Phase.REVIEW, Phase.ADAPT}
             and current.lifecycle_status in {RunLifecycleStatus.PENDING,
                                              RunLifecycleStatus.WAITING_REVIEW}, "INVALID_STATE")
    _require(bool(story.scenes) and bool(spans), "EMPTY_INPUT")
    for values in (story.scenes, story.characters, story.dialogues, spans):
        _require(len({v.id for v in values}) == len(values), "DUPLICATE_ID")
    _require(len({s.document_id for s in spans}) == 1, "MULTIPLE_DOCUMENTS")
    coordinates = {s.id: (s.chapter_index, s.paragraph_index) for s in spans}
    _require(len(set(coordinates.values())) == len(spans), "AMBIGUOUS_COORDINATES")
    characters = {c.id for c in story.characters}
    scene_map = {s.id: s for s in story.scenes}
    ordered = []
    for scene in story.scenes:
        citations = scene.source_span_ids
        _require(bool(citations) and len(set(citations)) == len(citations)
                 and set(citations) <= coordinates.keys(), "INVALID_SCENE_EVIDENCE")
        _require(len(set(scene.cast_ids)) == len(scene.cast_ids)
                 and set(scene.cast_ids) <= characters, "INVALID_CAST")
        ordered.append((min(coordinates[s] for s in citations),
                        max(coordinates[s] for s in citations), scene))
    ordered.sort(key=lambda item: item[0])
    for previous, following in pairwise(ordered):
        _require(previous[1] < following[0], "OVERLAPPING_SCENE_RANGES")
    pending = set(current.pending_review_ids)
    _require(pending <= {line.id for line in story.dialogues}, "UNKNOWN_REVIEW_ID")
    for line in story.dialogues:
        _require(line.scene_id in scene_map, "ORPHAN_LINE")
        scene = scene_map[line.scene_id]
        _require(bool(line.source_span_ids)
                 and set(line.source_span_ids) <= set(scene.source_span_ids), "INVALID_LINE_EVIDENCE")
        if line.speaker_type is SpeakerType.CHARACTER:
            _require(line.speaker_id in scene.cast_ids, "INVALID_SPEAKER")
        else:
            _require(line.speaker_id is None, "INVALID_SPEAKER")
        if line.review_status is ReviewStatus.PENDING or line.speaker_type is SpeakerType.UNKNOWN:
            pending.add(line.id)
    return MultiScenePlan(
        current.run_id, current.project_id, structure_artifact_id,
        "BLOCKED_REVIEW" if pending else "READY",
        tuple(ScenePlanItem(
            scene.id, tuple(sorted(scene.source_span_ids, key=coordinates.__getitem__)),
            tuple(line.id for line in story.dialogues if line.scene_id == scene.id),
            tuple(scene.cast_ids),
        ) for _, _, scene in ordered),
        tuple(sorted(pending)),
    )

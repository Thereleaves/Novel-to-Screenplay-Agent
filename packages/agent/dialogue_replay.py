"""Explicit offline re-normalization of captured attribution, never a Provider.

Checksums detect corruption and bind an operator-selected capture to its source
context; they are not authentication or proof of semantic correctness. Versions
describe the captured requests, not fresh calls or the current prompt template.
"""
from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING, Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_serializer

from packages.agent.dialogue_normalization import (
    DialogueNormalizationResult,
    RawDialogueSet,
    assemble_story_structure,
    normalize_dialogue_set,
)
from packages.agent.state import RunLifecycleStatus
from packages.agent.structure_normalization import StructureCoreNormalizationResult
from packages.domain import Phase, SourceSpan, Task
from packages.prompts.dialogue_attribute_v0_1 import build_payload

if TYPE_CHECKING:
    from packages.agent.vs1a import VS1AResult

Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
AttributionVersion = Annotated[str, StringConstraints(pattern=(
    r'^dialogue_attribute@v\d+\.\d+\.\d+(\+chapter-context@v0\.(1|2-units|3-units))?$'))]


def _digest(value: dict) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


class CapturedAttribution(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["UNNORMALIZED_MODEL_OUTPUT"]
    stage: Literal["ATTRIBUTE_DIALOGUE"]
    prompt_version: AttributionVersion
    response: RawDialogueSet
    published: Literal[False]


class AttributionRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    scene_id: str = Field(min_length=1)
    prompt_version: AttributionVersion
    messages: list[dict[str, str]] = Field(min_length=2, max_length=2)


class AttributionUnitContext(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    version: int = Field(ge=1, le=1)
    project_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    source_artifact_id: str = Field(min_length=1)
    source_sha256: Digest
    unit_index: int = Field(ge=1)
    accepted_structure_sha256: Digest
    prior_chapter_context: dict


class SavedSceneAttribution(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    scene_id: str = Field(min_length=1)
    # Opaque provenance label: never opened as a path by the replay mechanism.
    capture_name: str = Field(min_length=1)
    capture_sha256: Digest
    capture_json: str = Field(min_length=1)
    context_sha256: Digest
    request: AttributionRequest | None = None
    request_sha256: Digest | None = None

    @model_serializer(mode='wrap')
    def serialize_legacy(self, handler):
        data = handler(self)
        for key in ('request', 'request_sha256'):
            if getattr(self, key) is None:
                data.pop(key, None)
        return data

    def captured(self) -> CapturedAttribution:
        if hashlib.sha256(self.capture_json.encode("utf-8")).hexdigest() != self.capture_sha256:
            raise ValueError("SAVED_ATTRIBUTION_CAPTURE_CHANGED")
        return CapturedAttribution.model_validate_json(self.capture_json)


class AttributionReplay(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    mode: Literal["OFFLINE_SAVED_ATTRIBUTION"] = "OFFLINE_SAVED_ATTRIBUTION"
    model_calls: Literal[0] = 0
    publication_allowed: Literal[False] = False
    records: list[SavedSceneAttribution] = Field(min_length=1)
    unit_context: AttributionUnitContext | None = None

    @model_serializer(mode='wrap')
    def serialize_legacy(self, handler):
        data = handler(self)
        if self.unit_context is None:
            data.pop('unit_context', None)
        return data


def scene_context_sha256(core: StructureCoreNormalizationResult, spans: list[SourceSpan],
                         scene_id: str) -> str:
    """Bind the complete local scene, canonical cast and ordered source paragraphs."""
    scene = next((scene for scene in core.structure.scenes if scene.id == scene_id), None)
    if scene is None:
        raise ValueError("SAVED_ATTRIBUTION_UNKNOWN_SCENE")
    characters = {c.id: c for c in core.structure.characters}
    source = {s.id: s for s in spans}
    return _digest({"scene": scene.model_dump(mode="json"),
        "characters": [characters[cid].model_dump(mode="json") for cid in scene.cast_ids],
        "source_spans": [source[sid].model_dump(mode="json") for sid in scene.source_span_ids]})


def normalize_saved_attribution(core: StructureCoreNormalizationResult, spans: list[SourceSpan],
                                replay: AttributionReplay) -> list[DialogueNormalizationResult]:
    # Revalidate mutable Pydantic objects rather than trusting model_copy updates.
    replay = AttributionReplay.model_validate(replay.model_dump(mode="json"))
    if core.pending_review_ids or core.unresolved:
        raise ValueError("STRUCTURE_NOT_READY")
    scenes = core.structure.scenes
    if [record.scene_id for record in replay.records] != [scene.id for scene in scenes]:
        raise ValueError("SAVED_ATTRIBUTION_EXACT_SCENE_ORDER_REQUIRED")
    results = []
    for scene, record in zip(scenes, replay.records, strict=True):
        if record.context_sha256 != scene_context_sha256(core, spans, scene.id):
            raise ValueError("SAVED_ATTRIBUTION_CONTEXT_CHANGED")
        captured = record.captured()
        if replay.unit_context is None:
            if '+' in captured.prompt_version or record.request is not None or record.request_sha256 is not None:
                raise ValueError('SAVED_ATTRIBUTION_UNIT_CONTEXT_REQUIRED')
        else:
            request = record.request
            context = replay.unit_context.prior_chapter_context
            if (request is None or record.request_sha256 != _digest(request.model_dump(mode='json'))
                    or request.scene_id != scene.id or request.prompt_version != captured.prompt_version
                    or not isinstance(context.get('version'), str)
                    or not captured.prompt_version.endswith('+' + context.get('version', ''))
                    or any(set(m) != {'role', 'content'} or not m['content'].strip() for m in request.messages)
                    or [m['role'] for m in request.messages] != ['system', 'user']):
                raise ValueError('SAVED_ATTRIBUTION_REQUEST_BINDING_CHANGED')
            characters = [c for c in core.structure.characters if c.id in scene.cast_ids]
            expected = build_payload(scene, characters, [s for s in spans if s.id in scene.source_span_ids])
            expected['prior_chapter_context'] = context
            if json.loads(request.messages[1]['content']) != expected:
                raise ValueError('SAVED_ATTRIBUTION_REQUEST_PAYLOAD_CHANGED')
        results.append(normalize_dialogue_set(captured.response, scene, core.structure.characters, spans))
    return results


def replay_attribution(candidate: VS1AResult, spans: list[SourceSpan],
                       replay: AttributionReplay) -> VS1AResult:
    """Atomic assembly from a reviewed pre-attribution boundary; no auto-accept."""
    from packages.agent.vs1a import VS1AResult

    snapshot = candidate.structure_review_snapshot
    if (snapshot is None or snapshot.source_spans != spans
            or snapshot.normalized() != candidate.structure_core
            or candidate.dialogue_results or candidate.attribution_replay is not None
            or any(t.task is Task.ATTRIBUTE_DIALOGUE for t in candidate.call_traces)):
        raise ValueError("SAVED_ATTRIBUTION_REQUIRES_PRE_ATTRIBUTION_BOUNDARY")
    replay = AttributionReplay.model_validate(replay.model_dump(mode="json"))
    results = normalize_saved_attribution(candidate.structure_core, spans, replay)
    story = assemble_story_structure(candidate.structure_core, results)
    pending = list(dict.fromkeys(pid for result in results for pid in result.pending_review_ids))
    versions = dict(candidate.state.prompt_versions)
    # A single global prompt version cannot truthfully describe mixed captures.
    # Each original version remains in the checked capture, not fresh call traces.
    versions.pop("dialogue_attribute", None)
    phase = Phase.REVIEW if pending else Phase.ADAPT
    state = candidate.state.model_copy(deep=True, update={
        "phase": phase, "task": None, "pending_review_ids": pending, "prompt_versions": versions,
        "lifecycle_status": RunLifecycleStatus.WAITING_REVIEW if pending else RunLifecycleStatus.RUNNING})
    return VS1AResult(mode="full", structure_core=candidate.structure_core.model_copy(deep=True),
        dialogue_results=results, story_structure=story, pending_review_ids=pending,
        call_traces=[t.model_copy(deep=True) for t in candidate.call_traces], state=state,
        final_phase=phase, attribution_replay=replay)


def validate_saved_attribution(candidate: VS1AResult, spans: list[SourceSpan]) -> None:
    """Recheck stored raw normalization even after explicit speaker/metadata review."""
    replay = candidate.attribution_replay
    if replay is None:
        return  # Legacy captures are readable, not silently re-certified.
    if (candidate.structure_review_snapshot is not None
            or "dialogue_attribute" in candidate.state.prompt_versions
            or any(t.task is Task.ATTRIBUTE_DIALOGUE for t in candidate.call_traces)):
        raise ValueError("SAVED_ATTRIBUTION_FALSE_LIVE_PROVENANCE")
    if normalize_saved_attribution(candidate.structure_core, spans, replay) != candidate.dialogue_results:
        raise ValueError("SAVED_ATTRIBUTION_NORMALIZATION_CHANGED")

"""VS1B review gate and deterministic raw-to-canonical screenplay normalization.

This module prepares a single scene for the B-owned Prompt asset and validates
one raw response. It never calls a Provider or persists an artifact.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.agent.state import AgentState, RunLifecycleStatus
from packages.agent.validation import validate_evidence_integrity, validate_references
from packages.domain import (
    CanonicalScreenplay,
    Character,
    DialogueLine,
    Phase,
    ReviewStatus,
    Scene,
    ScreenplayBlock,
    ScreenplayBlockType,
    ScreenplayScene,
    SourceSpan,
    SpeakerType,
    StoryStructure,
    Task,
    TransformationType,
    make_screenplay_block_id,
)
from packages.prompts import screenplay_generate_v0_1

RawBlockType = Literal[
    "SCENE_HEADING", "ACTION", "DIALOGUE", "PARENTHETICAL", "TRANSITION"
]
RawTransformationType = Literal[
    "QUOTE", "PARAPHRASE", "VISUALIZE", "COMPRESS", "ADDITION"
]


class _RawScreenplayModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


class RawBlock(_RawScreenplayModel):
    block_type: RawBlockType
    speaker_id: str | None = None
    line_id: str | None = None
    text: str
    source_span_ids: list[str] = Field(default_factory=list)
    transformation_type: RawTransformationType
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    rationale: str | None = None
    reasoning: str | None = None


class RawScreenplayScene(_RawScreenplayModel):
    schema_version: Literal["0.1"] = "0.1"
    source_scene_id: str
    blocks: list[RawBlock]


class QuoteFidelityError(ValueError):
    """Typed trigger for bounded correction; never includes source or model text."""


class AdaptScenePlan(BaseModel):
    """A pre-Provider decision; NOT_RUN contains no messages to send."""

    model_config = ConfigDict(extra="forbid")

    task_status: Literal["READY", "NOT_RUN"]
    state: AgentState
    messages: list[dict[str, str]] | None = None


def _scene_context(
    scene: Scene,
    structure: StoryStructure,
    source_spans: Sequence[SourceSpan],
) -> tuple[list[Character], list[DialogueLine], list[SourceSpan]]:
    matching = [item for item in structure.scenes if item.id == scene.id]
    if len(matching) != 1 or matching[0] != scene:
        raise ValueError(f"Scene is not the unique canonical structure scene: {scene.id}")
    if len(set(scene.cast_ids)) != len(scene.cast_ids):
        raise ValueError(f"Scene cast contains duplicate IDs: {scene.id}")
    if len(set(scene.source_span_ids)) != len(scene.source_span_ids):
        raise ValueError(f"Scene evidence contains duplicate IDs: {scene.id}")

    character_ids = [item.id for item in structure.characters]
    span_ids = [item.id for item in source_spans]
    if len(set(character_ids)) != len(character_ids):
        raise ValueError("Canonical structure contains duplicate Character IDs")
    if len(set(span_ids)) != len(span_ids):
        raise ValueError("Source context contains duplicate SourceSpan IDs")
    characters_by_id = {item.id: item for item in structure.characters}
    spans_by_id = {item.id: item for item in source_spans}
    missing_cast = sorted(set(scene.cast_ids) - characters_by_id.keys())
    missing_spans = sorted(set(scene.source_span_ids) - spans_by_id.keys())
    if missing_cast or missing_spans:
        raise ValueError(
            f"Scene context is incomplete: cast={missing_cast}, spans={missing_spans}"
        )
    cast = [characters_by_id[item_id] for item_id in scene.cast_ids]
    dialogues = [item for item in structure.dialogues if item.scene_id == scene.id]
    spans = [spans_by_id[item_id] for item_id in scene.source_span_ids]
    return cast, dialogues, spans


def _state_with(state: AgentState, **changes: object) -> AgentState:
    data = state.model_dump(mode="python")
    data.update(changes)
    return AgentState.model_validate(data)


def prepare_adapt_scene(
    state: AgentState,
    *,
    scene: Scene,
    structure: StoryStructure,
    source_spans: Sequence[SourceSpan],
    target_format: str,
) -> AdaptScenePlan:
    """Pause before message construction whenever review remains unresolved."""

    if state.phase not in {Phase.REVIEW, Phase.ADAPT}:
        raise ValueError("ADAPT_SCENE requires REVIEW or ADAPT phase")
    if state.lifecycle_status in {RunLifecycleStatus.FAILED, RunLifecycleStatus.COMPLETED}:
        raise ValueError("ADAPT_SCENE requires an active run")
    if not scene.id.startswith(f"scene:{state.project_id}:"):
        raise ValueError(f"Scene belongs to another project: {scene.id}")

    matching = [item for item in structure.scenes if item.id == scene.id]
    if len(matching) != 1 or matching[0] != scene:
        raise ValueError(f"Scene is not the unique canonical structure scene: {scene.id}")
    dialogues = [item for item in structure.dialogues if item.scene_id == scene.id]
    pending = list(
        dict.fromkeys(
            [
                *state.pending_review_ids,
                *(line.id for line in dialogues if line.review_status is ReviewStatus.PENDING),
            ]
        )
    )
    if pending:
        paused = _state_with(
            state,
            phase=Phase.REVIEW,
            task=None,
            lifecycle_status=RunLifecycleStatus.WAITING_REVIEW,
            pending_review_ids=pending,
        )
        return AdaptScenePlan(task_status="NOT_RUN", state=paused)

    cast, dialogues, spans = _scene_context(scene, structure, source_spans)
    messages = screenplay_generate_v0_1.build_messages(
        scene, cast, dialogues, spans, target_format=target_format
    )
    versions = dict(state.prompt_versions)
    versions[screenplay_generate_v0_1.PROMPT_ID] = screenplay_generate_v0_1.PROMPT_VERSION
    ready = _state_with(
        state,
        phase=Phase.ADAPT,
        task=Task.ADAPT_SCENE,
        lifecycle_status=RunLifecycleStatus.RUNNING,
        prompt_versions=versions,
    )
    return AdaptScenePlan(task_status="READY", state=ready, messages=messages)


def _quote_fingerprint(text: str) -> str:
    """``QUOTE`` 保真比对用指纹：去除全部空白后精确比对。

    只忽略不可见空白（含全角空格），不做标点或全半角转换——``QUOTE`` 的语义承诺是
    逐字引用，缺失句末标点属实质偏差。容差口径与影响见
    ``notes/handoffs/B_QUOTE_FIDELITY_GUARD_HANDOFF.md``。
    """
    return "".join(text.split())


def normalize_screenplay_scene(
    candidate: RawScreenplayScene,
    *,
    scene: Scene,
    structure: StoryStructure,
    source_spans: Sequence[SourceSpan],
    project_id: str,
    target_format: str,
) -> ScreenplayScene:
    """Normalize one ready raw scene; input context remains the sole ID authority."""

    if not isinstance(candidate, RawScreenplayScene):
        raise TypeError("candidate must be a RawScreenplayScene")
    if not scene.id.startswith(f"scene:{project_id}:"):
        raise ValueError(f"Scene belongs to another project: {scene.id}")
    cast, dialogues, spans = _scene_context(scene, structure, source_spans)
    screenplay_generate_v0_1.build_payload(
        scene, cast, dialogues, spans, target_format=target_format
    )
    if candidate.source_scene_id != scene.id:
        raise ValueError("Raw screenplay source_scene_id does not match the invocation Scene")
    if not candidate.blocks:
        raise ValueError("A ready raw screenplay scene must contain at least one block")
    if candidate.blocks[0].block_type != ScreenplayBlockType.SCENE_HEADING.value:
        raise ValueError("The first screenplay block must be SCENE_HEADING")

    lines_by_id = {line.id: line for line in dialogues}
    span_quotes = {span.id: _quote_fingerprint(span.normalized_text) for span in spans}
    seen_lines: set[str] = set()
    scene_span_ids = set(scene.source_span_ids)
    known_span_ids = {span.id for span in source_spans}
    cast_ids = set(scene.cast_ids)
    screenplay_scene_id = f"screenplay-scene:{scene.id.removeprefix('scene:')}"
    blocks: list[ScreenplayBlock] = []
    for ordinal, raw in enumerate(candidate.blocks, start=1):
        block_id = make_screenplay_block_id(screenplay_scene_id, ordinal)
        if len(raw.source_span_ids) != len(set(raw.source_span_ids)):
            raise ValueError(f"Duplicate evidence in raw block: {ordinal}")
        unknown = sorted(set(raw.source_span_ids) - known_span_ids)
        outside = sorted((set(raw.source_span_ids) & known_span_ids) - scene_span_ids)
        if unknown or outside:
            raise ValueError(f"Invalid evidence in raw block {ordinal}: {unknown + outside}")
        if not raw.source_span_ids and (
            raw.transformation_type != TransformationType.ADDITION.value
            or raw.rationale is None
            or not raw.rationale.strip()
        ):
            raise ValueError(f"Evidence-free block {ordinal} requires justified ADDITION")
        if raw.speaker_id is not None and raw.speaker_id not in cast_ids:
            raise ValueError(f"Speaker outside Scene cast in raw block: {ordinal}")

        if raw.line_id is None:
            if raw.block_type == ScreenplayBlockType.DIALOGUE.value:
                raise ValueError(f"DIALOGUE block {ordinal} requires line_id")
            if raw.transformation_type == TransformationType.QUOTE.value:
                quote = _quote_fingerprint(raw.text)
                # IV-Q-01: a source quote is one contiguous excerpt, not joined
                # fragments or a rewrite. Only explicitly cited spans qualify.
                if not quote or not any(
                    quote in span_quotes[span_id] for span_id in raw.source_span_ids
                ):
                    raise QuoteFidelityError(
                        f"Unbound QUOTE is not a contiguous cited source excerpt: block {ordinal}"
                    )
        else:
            line = lines_by_id.get(raw.line_id)
            if line is None:
                raise ValueError(f"Unknown input line_id in raw block: {raw.line_id}")
            if raw.line_id in seen_lines:
                raise ValueError(f"Duplicate input line_id in raw blocks: {raw.line_id}")
            seen_lines.add(raw.line_id)
            if (
                raw.transformation_type == TransformationType.QUOTE.value
                and _quote_fingerprint(raw.text) != _quote_fingerprint(line.text)
            ):
                # QUOTE 的语义承诺是逐字引用；改写内容不得冒充 QUOTE。
                # 适用范围为任何引用 line_id 的块（含承载旁白的 ACTION 块）。
                raise QuoteFidelityError(
                    f"QUOTE block text does not match the input line: {raw.line_id}"
                )
            if line.speaker_type is SpeakerType.CHARACTER:
                if raw.block_type != ScreenplayBlockType.DIALOGUE.value:
                    raise ValueError(f"Character line must be DIALOGUE: {raw.line_id}")
                if raw.speaker_id != line.speaker_id:
                    raise ValueError(f"Speaker drift in raw block: {raw.line_id}")
                if raw.confidence != line.confidence:
                    raise ValueError(f"Confidence drift in raw block: {raw.line_id}")
            elif (
                raw.block_type != ScreenplayBlockType.ACTION.value
                or raw.speaker_id is not None
            ):
                raise ValueError(f"Narrator/inner-voice line must be ACTION: {raw.line_id}")

        blocks.append(
            ScreenplayBlock(
                id=block_id,
                scene_id=screenplay_scene_id,
                block_type=raw.block_type,
                line_id=raw.line_id,
                speaker_id=raw.speaker_id,
                text=raw.text,
                source_span_ids=list(raw.source_span_ids),
                transformation_type=raw.transformation_type,
                confidence=raw.confidence,
                rationale=raw.rationale,
            )
        )

    missing_lines = sorted(lines_by_id.keys() - seen_lines)
    if missing_lines:
        raise ValueError(f"Raw screenplay omitted input line_ids: {missing_lines}")
    result = ScreenplayScene(
        id=screenplay_scene_id,
        source_scene_id=scene.id,
        cast_ids=list(scene.cast_ids),
        blocks=blocks,
    )
    validation_screenplay = CanonicalScreenplay(
        id=f"screenplay:{project_id}:vs1b-validation",
        project_id=project_id,
        scenes=[result],
    )
    # These validators inspect every Scene and DialogueLine in the supplied
    # structure. A one-scene run only receives this scene's SourceSpans, so
    # validate the corresponding canonical slice instead of treating other
    # scenes' evidence as missing.
    validation_structure = StoryStructure(
        characters=cast,
        scenes=[scene],
        dialogues=dialogues,
    )
    references = validate_references(
        source_spans=spans,
        structure=validation_structure,
        screenplay=validation_screenplay,
    )
    evidence = validate_evidence_integrity(
        source_spans=spans,
        structure=validation_structure,
        screenplay=validation_screenplay,
    )
    if not references.passed or not evidence.passed:
        codes = sorted(
            {issue.issue_code for report in (references, evidence) for issue in report.issues}
        )
        raise ValueError(f"A3 screenplay validation failed: {codes}")
    return result

"""Deterministic A5.1b dialogue normalization and structure assembly."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator

from packages.agent.dialogue_source_form import (
    invented_speech_placeholder,
    reported_subject_was_cut,
    source_form_review_reasons,
)
from packages.agent.indirect_relay import unquoted_prior_relay
from packages.agent.speaker_evidence import explicit_speaker_ids
from packages.agent.structure_normalization import (
    RawConfidence,
    RawNonBlankStr,
    StructureCoreNormalizationResult,
    _index_source_spans,
    _require_known_spans,
)
from packages.domain import (
    Character,
    DialogueLine,
    EvidenceLevel,
    ReviewStatus,
    Scene,
    SourceSpan,
    SpeakerType,
    StoryStructure,
    make_dialogue_line_id,
)

RawSpeakerType = Literal["CHARACTER", "NARRATOR", "INNER_VOICE", "UNKNOWN"]
RawEvidenceLevel = Literal["E1", "E2", "E3", "E4", "E5"]


class _RawDialogueModel(BaseModel):
    """Strict base for B-owned raw dialogue output."""

    model_config = ConfigDict(extra="forbid", strict=True)


class AlternativeSpeaker(_RawDialogueModel):
    character_id: RawNonBlankStr
    probability: RawConfidence


class RawDialogueLine(_RawDialogueModel):
    text: str
    span_ids: list[RawNonBlankStr] = Field(min_length=1)
    speaker_id: RawNonBlankStr | None = None
    speaker_type: RawSpeakerType
    evidence_level: RawEvidenceLevel
    confidence: RawConfidence
    cue_before: str | None = None
    emotion: str | None = None
    reasoning: RawNonBlankStr
    alternative_speakers: list[AlternativeSpeaker] = Field(default_factory=list)
    review_reason: str | None = None


class RawDialogueSet(_RawDialogueModel):
    schema_version: Literal["0.1"] = "0.1"
    lines: list[RawDialogueLine]


class DialogueReviewPayload(BaseModel):
    """Adapter-local raw metadata keyed by the final canonical line ID."""

    model_config = ConfigDict(extra="forbid")

    line_id: str
    alternatives: list[AlternativeSpeaker] = Field(default_factory=list)
    review_reason: str | None = None
    reasoning: str
    source_attribution_conflict: bool = False
    source_form_review_reasons: list[Literal[
        'NON_CHARACTER_LOW_CONFIDENCE', 'NON_CHARACTER_INFERRED_TYPE',
        'INNER_VOICE_SOURCE_CUE_UNVERIFIED', 'UNQUOTED_SPEECH_FORM_UNVERIFIED',
    ]] = Field(default_factory=list)

    @model_serializer(mode='wrap')
    def serialize_compatible(self, handler):
        data = handler(self)
        if not self.source_form_review_reasons:
            data.pop('source_form_review_reasons', None)
        return data


class DialogueNormalizationResult(BaseModel):
    """Canonical per-scene dialogue plus deterministic review routing."""

    model_config = ConfigDict(extra="forbid")

    scene_id: str
    dialogue_lines: list[DialogueLine] = Field(default_factory=list)
    pending_review_ids: list[str] = Field(default_factory=list)
    review_payloads: list[DialogueReviewPayload] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_internal_consistency(self) -> DialogueNormalizationResult:
        line_ids = [line.id for line in self.dialogue_lines]
        if len(line_ids) != len(set(line_ids)):
            raise ValueError("dialogue_lines must use unique IDs")
        if any(line.scene_id != self.scene_id for line in self.dialogue_lines):
            raise ValueError("every dialogue line must use result.scene_id")
        expected_pending = [
            line.id
            for line in self.dialogue_lines
            if line.review_status is ReviewStatus.PENDING
        ]
        if self.pending_review_ids != expected_pending:
            raise ValueError("pending_review_ids must match PENDING dialogue lines in order")
        if [payload.line_id for payload in self.review_payloads] != line_ids:
            raise ValueError("review_payloads must match dialogue_lines in order")
        return self


def _validate_scene_context(
    scene: Scene,
    characters: Sequence[Character],
    source_spans: Sequence[SourceSpan],
) -> tuple[set[str], dict[str, int]]:
    span_indexes = _index_source_spans(source_spans)
    character_ids = [character.id for character in characters]
    if len(character_ids) != len(set(character_ids)):
        raise ValueError("characters must use unique IDs")
    if len(scene.cast_ids) != len(set(scene.cast_ids)):
        raise ValueError("scene.cast_ids must be unique")
    unknown_cast = [item for item in scene.cast_ids if item not in set(character_ids)]
    if unknown_cast:
        raise ValueError(f"scene.cast_ids references unknown Character: {unknown_cast[0]}")
    if not scene.source_span_ids:
        raise ValueError("scene.source_span_ids must not be empty")
    if len(scene.source_span_ids) != len(set(scene.source_span_ids)):
        raise ValueError("scene.source_span_ids must be unique")
    _require_known_spans(
        scene.source_span_ids,
        span_indexes=span_indexes,
        context="scene.source_span_ids",
    )
    ranks = [span_indexes[span_id] for span_id in scene.source_span_ids]
    if ranks != sorted(ranks):
        raise ValueError("scene.source_span_ids must follow source order")
    return set(scene.cast_ids), span_indexes


def _validate_raw_line(
    line: RawDialogueLine,
    *,
    raw_index: int,
    scene_span_ids: set[str],
    cast_ids: set[str],
    span_indexes: dict[str, int],
) -> None:
    context = f"lines[{raw_index}].span_ids"
    _require_known_spans(line.span_ids, span_indexes=span_indexes, context=context)
    if len(line.span_ids) != len(set(line.span_ids)):
        raise ValueError(f"{context} must be unique")
    outside_scene = [span_id for span_id in line.span_ids if span_id not in scene_span_ids]
    if outside_scene:
        raise ValueError(f"{context} references SourceSpan outside current Scene: {outside_scene[0]}")
    ranks = [span_indexes[span_id] for span_id in line.span_ids]
    if ranks != sorted(ranks):
        raise ValueError(f"{context} must follow source order")

    if line.speaker_type == "CHARACTER":
        if line.speaker_id is None:
            raise ValueError(f"lines[{raw_index}] CHARACTER requires speaker_id")
        if line.speaker_id not in cast_ids:
            raise ValueError(f"lines[{raw_index}].speaker_id is not in scene.cast_ids")
    elif line.speaker_id is not None:
        raise ValueError(
            f"lines[{raw_index}] {line.speaker_type} requires speaker_id to be null"
        )

    for alternative_index, alternative in enumerate(line.alternative_speakers):
        if alternative.character_id not in cast_ids:
            raise ValueError(
                f"lines[{raw_index}].alternative_speakers[{alternative_index}] "
                "is not in scene.cast_ids"
            )


def _review_status(line: RawDialogueLine) -> ReviewStatus:
    if line.speaker_type == "UNKNOWN":
        return ReviewStatus.PENDING
    if line.speaker_type == "CHARACTER" and line.confidence < 0.70:
        return ReviewStatus.PENDING
    return ReviewStatus.NOT_REQUIRED


def normalize_dialogue_set(
    candidate: RawDialogueSet,
    scene: Scene,
    characters: Sequence[Character],
    source_spans: Sequence[SourceSpan],
) -> DialogueNormalizationResult:
    """Normalize one scene's raw dialogue using canonical scene context as authority."""

    if not isinstance(candidate, RawDialogueSet):
        raise TypeError("candidate must be a RawDialogueSet")
    if not isinstance(scene, Scene):
        raise TypeError("scene must be a Scene")

    cast_ids, span_indexes = _validate_scene_context(scene, characters, source_spans)
    scene_span_ids = set(scene.source_span_ids)
    spans_by_id = {span.id: span.normalized_text for span in source_spans}
    indexed_lines: list[tuple[int, RawDialogueLine]] = []
    for raw_index, line in enumerate(candidate.lines):
        _validate_raw_line(
            line,
            raw_index=raw_index,
            scene_span_ids=scene_span_ids,
            cast_ids=cast_ids,
            span_indexes=span_indexes,
        )
        if invented_speech_placeholder(line.text, [spans_by_id[sid] for sid in line.span_ids]):
            raise ValueError("INVENTED_SPEECH_PLACEHOLDER")
        if unquoted_prior_relay(line.text, [spans_by_id[sid] for sid in line.span_ids]):
            # Speaker reassignment cannot turn indirect narration into a direct
            # utterance. Stop the stage instead of silently dropping/relabeling it.
            raise ValueError("INDIRECT_RELAY_NOT_DIRECT_SPEECH")
        if reported_subject_was_cut(line.text, [spans_by_id[sid] for sid in line.span_ids]):
            # Relabeling or speaker reassignment cannot restore a chopped subject.
            raise ValueError("REPORTED_SPEECH_SUBJECT_TRUNCATED")
        indexed_lines.append((raw_index, line))
    indexed_lines.sort(
        key=lambda item: (
            min(span_indexes[span_id] for span_id in item[1].span_ids),
            item[0],
        )
    )

    dialogue_lines: list[DialogueLine] = []
    review_payloads: list[DialogueReviewPayload] = []
    for ordinal, (_raw_index, raw_line) in enumerate(indexed_lines, start=1):
        line_id = make_dialogue_line_id(scene.id, ordinal)
        form_reasons = source_form_review_reasons(raw_line.text, raw_line.speaker_type,
            raw_line.evidence_level, raw_line.confidence,
            [spans_by_id[sid] for sid in raw_line.span_ids])
        conflict = raw_line.speaker_type == "CHARACTER" and bool(
            explicit_speaker_ids(
                raw_line.text, [spans_by_id[sid] for sid in raw_line.span_ids],
                characters, cast_ids,
            ) - {raw_line.speaker_id}
        )
        dialogue_lines.append(
            DialogueLine(
                id=line_id,
                scene_id=scene.id,
                speaker_id=raw_line.speaker_id,
                speaker_type=SpeakerType(raw_line.speaker_type),
                text=raw_line.text,
                emotion=raw_line.emotion,
                cue_before=raw_line.cue_before,
                source_span_ids=list(raw_line.span_ids),
                evidence_level=EvidenceLevel(raw_line.evidence_level),
                confidence=raw_line.confidence,
                review_status=ReviewStatus.PENDING if conflict or form_reasons else _review_status(raw_line),
            )
        )
        review_payloads.append(
            DialogueReviewPayload(
                line_id=line_id,
                alternatives=[item.model_copy(deep=True) for item in raw_line.alternative_speakers],
                review_reason=(
                    "SOURCE_SPEAKER_CONFLICT: 原文紧邻引文的明确说话人线索与人物 ID 不一致，请核对原文。"
                    if conflict else (
                        'SOURCE_FORM_REVIEW: ' + ', '.join(form_reasons) + '；请核对原文的话语类型，不能仅凭模型标签免复核。'
                        if form_reasons else raw_line.review_reason
                    )
                ),
                reasoning=raw_line.reasoning,
                source_attribution_conflict=conflict,
                source_form_review_reasons=form_reasons,
            )
        )

    pending_review_ids = [
        line.id
        for line in dialogue_lines
        if line.review_status is ReviewStatus.PENDING
    ]
    return DialogueNormalizationResult(
        scene_id=scene.id,
        dialogue_lines=dialogue_lines,
        pending_review_ids=pending_review_ids,
        review_payloads=review_payloads,
    )


def _validate_structure_core(structure: StoryStructure) -> tuple[set[str], dict[str, Scene]]:
    if structure.dialogues:
        raise ValueError("structure_core must not already contain dialogues")
    character_ids = [character.id for character in structure.characters]
    if len(character_ids) != len(set(character_ids)):
        raise ValueError("structure_core characters must use unique IDs")
    character_id_set = set(character_ids)
    scene_ids = [scene.id for scene in structure.scenes]
    if len(scene_ids) != len(set(scene_ids)):
        raise ValueError("structure_core scenes must use unique IDs")
    for scene in structure.scenes:
        if not scene.source_span_ids:
            raise ValueError(f"scene {scene.id} must reference at least one SourceSpan")
        if len(scene.source_span_ids) != len(set(scene.source_span_ids)):
            raise ValueError(f"scene {scene.id} source_span_ids must be unique")
        unknown_cast = [item for item in scene.cast_ids if item not in character_id_set]
        if unknown_cast:
            raise ValueError(f"scene {scene.id} references unknown Character: {unknown_cast[0]}")
    return character_id_set, {scene.id: scene for scene in structure.scenes}


def assemble_story_structure(
    structure_core: StructureCoreNormalizationResult,
    dialogue_results: Sequence[DialogueNormalizationResult],
) -> StoryStructure:
    """Assemble canonical dialogue onto the unchanged A5.1a structure core."""

    if not isinstance(structure_core, StructureCoreNormalizationResult):
        raise TypeError("structure_core must be a StructureCoreNormalizationResult")
    character_ids, scenes_by_id = _validate_structure_core(structure_core.structure)
    result_by_scene: dict[str, DialogueNormalizationResult] = {}
    for result in dialogue_results:
        if not isinstance(result, DialogueNormalizationResult):
            raise TypeError("dialogue_results must contain DialogueNormalizationResult values")
        if result.scene_id in result_by_scene:
            raise ValueError(f"duplicate dialogue result for Scene: {result.scene_id}")
        if result.scene_id not in scenes_by_id:
            raise ValueError(f"dialogue result references unknown Scene: {result.scene_id}")
        result_by_scene[result.scene_id] = result

    missing = [scene_id for scene_id in scenes_by_id if scene_id not in result_by_scene]
    if missing:
        raise ValueError(f"missing dialogue result for Scene: {missing[0]}")

    dialogues: list[DialogueLine] = []
    dialogue_ids: set[str] = set()
    for scene in structure_core.structure.scenes:
        result = result_by_scene[scene.id]
        conflicts = {payload.line_id for payload in result.review_payloads
                     if payload.source_attribution_conflict}
        form_pending = {payload.line_id for payload in result.review_payloads
                        if payload.source_form_review_reasons}
        scene_span_ids = set(scene.source_span_ids)
        cast_ids = set(scene.cast_ids)
        for ordinal, line in enumerate(result.dialogue_lines, start=1):
            expected_id = make_dialogue_line_id(scene.id, ordinal)
            if line.id != expected_id:
                raise ValueError(f"dialogue ID must equal {expected_id!r}")
            if line.id in dialogue_ids:
                raise ValueError(f"duplicate DialogueLine id: {line.id}")
            dialogue_ids.add(line.id)
            if line.scene_id != scene.id:
                raise ValueError(f"dialogue {line.id} references the wrong Scene")
            if not line.source_span_ids:
                raise ValueError(f"dialogue {line.id} must reference at least one SourceSpan")
            if len(line.source_span_ids) != len(set(line.source_span_ids)):
                raise ValueError(f"dialogue {line.id} source_span_ids must be unique")
            if not set(line.source_span_ids).issubset(scene_span_ids):
                raise ValueError(f"dialogue {line.id} references SourceSpan outside owning Scene")
            if line.speaker_type is SpeakerType.CHARACTER:
                if line.speaker_id not in character_ids:
                    raise ValueError(f"dialogue {line.id} references unknown Character speaker")
                if line.speaker_id not in cast_ids:
                    raise ValueError(f"dialogue {line.id} speaker is outside owning Scene cast")
            elif line.speaker_id is not None:
                raise ValueError(f"dialogue {line.id} non-character speaker_id must be null")
            expected_review = (
                ReviewStatus.PENDING
                if line.speaker_type is SpeakerType.UNKNOWN
                or line.id in form_pending
                or (
                    line.speaker_type is SpeakerType.CHARACTER
                    and (line.confidence < 0.70 or line.id in conflicts)
                )
                else ReviewStatus.NOT_REQUIRED
            )
            if line.review_status is not expected_review:
                raise ValueError(f"dialogue {line.id} has inconsistent review_status")
            dialogues.append(line.model_copy(deep=True))

    return StoryStructure(
        characters=[item.model_copy(deep=True) for item in structure_core.structure.characters],
        scenes=[item.model_copy(deep=True) for item in structure_core.structure.scenes],
        dialogues=dialogues,
        schema_version=structure_core.structure.schema_version,
    )

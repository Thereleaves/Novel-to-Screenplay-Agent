"""Explicit, source-bound metadata decisions; not automatic continuity inference."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

from packages.agent.screenplay_content import validate_generated_text
from packages.domain import Scene, SourceSpan, StoryStructure, TimeOfDay


class MetadataCitation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    span_id: str = Field(min_length=1, max_length=200)
    quote: str = Field(min_length=1, max_length=2000, pattern=r"\S")


class SceneMetadataDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    scene_id: str = Field(min_length=1, max_length=200)
    field: Literal["location", "time_of_day", "summary"]
    value: str | None
    citations: list[MetadataCitation] = Field(default_factory=list, max_length=8)
    continuation_scene_id: str | None = Field(default=None, min_length=1, max_length=200)
    reason: str = Field(min_length=1, max_length=1000, pattern=r"\S")

    @model_validator(mode="after")
    def validate_value(self):
        if self.field == "time_of_day":
            if self.value not in {v.value for v in TimeOfDay}:
                raise ValueError("INVALID_SCENE_TIME")
        elif self.field == "summary":
            if not self.value or not self.value.strip() or len(self.value) > 2000:
                raise ValueError("INVALID_SCENE_SUMMARY")
            if self.continuation_scene_id is not None:
                raise ValueError("SUMMARY_CONTINUATION_NOT_ALLOWED")
        elif self.value is not None and (not self.value.strip() or self.value != self.value.strip()
                                         or len(self.value) > 200 or "\n" in self.value or "\r" in self.value):
            raise ValueError("INVALID_SCENE_LOCATION")
        for text in (self.value or "", self.reason):
            validate_generated_text(text, cited_texts=[], transformation="ADDITION")
        return self


class SceneCastDecision(BaseModel):
    """Explicit interpretation, not proof of physical presence or absence."""
    model_config = ConfigDict(extra="forbid", strict=True)
    scene_id: str = Field(min_length=1, max_length=200)
    field: Literal["cast_ids"]
    expected_cast_ids: list[str] = Field(max_length=200)
    value: list[str] = Field(max_length=200)
    citations: list[MetadataCitation] = Field(min_length=1, max_length=8)
    reason: str = Field(min_length=1, max_length=1000, pattern=r"\S")
    reviewer: Literal["AGENT", "HUMAN"]

    @model_validator(mode="after")
    def validate_lists(self):
        for values in (self.expected_cast_ids, self.value):
            if len(set(values)) != len(values) or any(not v.strip() or len(v) > 200 for v in values):
                raise ValueError("INVALID_CAST_IDS")
        validate_generated_text(self.reason, cited_texts=[], transformation="ADDITION")
        return self


def parse_metadata_decision(value):
    return TypeAdapter(SceneMetadataDecision | SceneCastDecision).validate_python(value)


def apply_metadata_decision(story: StoryStructure, decision: SceneMetadataDecision | SceneCastDecision, *,
                            current_spans: list[SourceSpan], previous: Scene | None,
                            all_spans: list[SourceSpan]) -> tuple[StoryStructure, object]:
    """Validate coordinates/excerpts, not whether a human's interpretation is true.

    Prior evidence is only for an explicitly identified continuation of the last
    accepted scene, in the same original chapter, at the next paragraph boundary.
    It stays in the review receipt, never in current scene/line evidence lists.
    """
    decision = parse_metadata_decision(decision.model_dump(mode="json"))
    scene = next((s for s in story.scenes if s.id == decision.scene_id), None)
    if scene is None:
        raise ValueError("UNKNOWN_METADATA_SCENE")
    source = {s.id: s for s in all_spans}
    allowed = set(scene.source_span_ids)
    if not allowed <= {s.id for s in current_spans}:
        raise ValueError("METADATA_SOURCE_MISMATCH")
    if isinstance(decision, SceneMetadataDecision) and decision.field == "summary":
        # Narrow correction: restore one complete original paragraph rather than
        # allowing an unsupported new interpretation through a metadata field.
        if (len(decision.citations) != 1 or decision.citations[0].span_id not in allowed
                or decision.value != decision.citations[0].quote
                or decision.value != source[decision.citations[0].span_id].normalized_text):
            raise ValueError("EXACT_SUMMARY_SOURCE_REQUIRED")
        if decision.value == scene.summary:
            raise ValueError("SUMMARY_REVIEW_NO_CHANGE")
    if isinstance(decision, SceneCastDecision):
        if scene.cast_ids != decision.expected_cast_ids:
            raise ValueError("STALE_SCENE_CAST")
        if scene.cast_ids == decision.value:
            raise ValueError("CAST_REVIEW_NO_CHANGE")
        if not set(decision.value) <= {c.id for c in story.characters}:
            raise ValueError("UNKNOWN_CAST_CHARACTER")
        speakers = {d.speaker_id for d in story.dialogues
                    if d.scene_id == scene.id and d.speaker_id is not None}
        if not speakers <= set(decision.value):
            raise ValueError("CAST_REVIEW_REMOVES_SPEAKER")
        if len({c.span_id for c in decision.citations}) != len(decision.citations):
            raise ValueError("DUPLICATE_METADATA_CITATION")
        for citation in decision.citations:
            if citation.span_id not in allowed or citation.quote not in source[citation.span_id].normalized_text:
                raise ValueError("INVALID_METADATA_CITATION")
        result = story.model_copy(deep=True)
        next(s for s in result.scenes if s.id == scene.id).cast_ids = list(decision.value)
        return StoryStructure.model_validate(result.model_dump()), list(scene.cast_ids)
    if decision.continuation_scene_id is not None:
        if (previous is None or decision.continuation_scene_id != previous.id
                or not story.scenes or scene.id != story.scenes[0].id):
            raise ValueError("INVALID_CONTINUATION_SCENE")
        last = source[previous.source_span_ids[-1]]
        first = source[scene.source_span_ids[0]]
        if (last.document_id != first.document_id or last.chapter_index != first.chapter_index
                or last.paragraph_index + 1 != first.paragraph_index):
            raise ValueError("CONTINUATION_NOT_ADJACENT_SAME_CHAPTER")
        expected = getattr(previous, decision.field)
        if (expected is None or expected == TimeOfDay.UNKNOWN or decision.value != expected
                or (decision.field == "time_of_day" and (
                    not scene.location or scene.location != previous.location))):
            raise ValueError("CONTINUATION_METADATA_MISMATCH")
        allowed |= set(previous.source_span_ids)
        if not any(c.span_id in previous.source_span_ids for c in decision.citations):
            raise ValueError("CONTINUATION_EVIDENCE_REQUIRED")
    unknown = decision.value is None or (decision.field == "time_of_day" and decision.value == "UNKNOWN")
    if not unknown and not decision.citations:
        raise ValueError("METADATA_EVIDENCE_REQUIRED")
    if len({c.span_id for c in decision.citations}) != len(decision.citations):
        raise ValueError("DUPLICATE_METADATA_CITATION")
    for citation in decision.citations:
        if citation.span_id not in allowed or citation.quote not in source[citation.span_id].normalized_text:
            raise ValueError("INVALID_METADATA_CITATION")
    result = story.model_copy(deep=True)
    updated = next(s for s in result.scenes if s.id == decision.scene_id)
    before = getattr(updated, decision.field)
    setattr(updated, decision.field, TimeOfDay(decision.value) if decision.field == "time_of_day" else decision.value)
    return StoryStructure.model_validate(result.model_dump()), before

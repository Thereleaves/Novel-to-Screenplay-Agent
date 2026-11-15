"""Explicit, source-bound metadata decisions; not automatic continuity inference."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from packages.agent.screenplay_content import validate_generated_text
from packages.domain import Scene, SourceSpan, StoryStructure, TimeOfDay


class MetadataCitation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    span_id: str = Field(min_length=1, max_length=200)
    quote: str = Field(min_length=1, max_length=2000, pattern=r"\S")


class SceneMetadataDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    scene_id: str = Field(min_length=1, max_length=200)
    field: Literal["location", "time_of_day"]
    value: str | None
    citations: list[MetadataCitation] = Field(default_factory=list, max_length=8)
    continuation_scene_id: str | None = Field(default=None, min_length=1, max_length=200)
    reason: str = Field(min_length=1, max_length=1000, pattern=r"\S")

    @model_validator(mode="after")
    def validate_value(self):
        if self.field == "time_of_day":
            if self.value not in {v.value for v in TimeOfDay}:
                raise ValueError("INVALID_SCENE_TIME")
        elif self.value is not None and (not self.value.strip() or self.value != self.value.strip()
                                         or len(self.value) > 200 or "\n" in self.value or "\r" in self.value):
            raise ValueError("INVALID_SCENE_LOCATION")
        for text in (self.value or "", self.reason):
            validate_generated_text(text, cited_texts=[], transformation="ADDITION")
        return self


def apply_metadata_decision(story: StoryStructure, decision: SceneMetadataDecision, *,
                            current_spans: list[SourceSpan], previous: Scene | None,
                            all_spans: list[SourceSpan]) -> tuple[StoryStructure, object]:
    """Validate coordinates/excerpts, not whether a human's interpretation is true.

    Prior evidence is only for an explicitly identified continuation of the last
    accepted scene, in the same original chapter, at the next paragraph boundary.
    It stays in the review receipt, never in current scene/line evidence lists.
    """
    decision = SceneMetadataDecision.model_validate(decision.model_dump(mode="json"))
    scene = next((s for s in story.scenes if s.id == decision.scene_id), None)
    if scene is None:
        raise ValueError("UNKNOWN_METADATA_SCENE")
    source = {s.id: s for s in all_spans}
    allowed = set(scene.source_span_ids)
    if not allowed <= {s.id for s in current_spans}:
        raise ValueError("METADATA_SOURCE_MISMATCH")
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

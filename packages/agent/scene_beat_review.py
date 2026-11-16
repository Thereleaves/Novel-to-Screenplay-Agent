"""Explicit whole-paragraph scene-beat replacement; provenance, not semantic approval."""
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from packages.domain import SourceSpan, StoryStructure


class SceneBeatDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scene_id: str = Field(min_length=1, max_length=200)
    beat_index: StrictInt = Field(ge=0)
    before: str = Field(min_length=1, max_length=20000)
    span_id: str = Field(min_length=1, max_length=200)
    quote: str = Field(min_length=1, max_length=20000)
    reason: str = Field(min_length=1, max_length=1000, pattern=r"\S")


def apply_beat_decision(story: StoryStructure, spans: list[SourceSpan], decision: SceneBeatDecision):
    revised = story.model_copy(deep=True)
    scene = next((s for s in revised.scenes if s.id == decision.scene_id), None)
    if (scene is None or decision.beat_index >= len(scene.beats)
            or scene.beats[decision.beat_index] != decision.before):
        raise ValueError("BEAT_TARGET_MISMATCH")
    source = next((s for s in spans if s.id == decision.span_id), None)
    if (source is None or decision.span_id not in scene.source_span_ids
            or decision.quote != source.normalized_text or not decision.quote.strip()):
        raise ValueError("EXACT_SCENE_SOURCE_REQUIRED")
    if decision.quote == decision.before:
        raise ValueError("BEAT_REVIEW_NO_CHANGE")
    scene.beats[decision.beat_index] = decision.quote
    return revised

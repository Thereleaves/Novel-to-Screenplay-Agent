"""Source-bound removal of explicit global traits, never inferred personality."""
from __future__ import annotations

import hashlib
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.domain import SourceSpan, StoryStructure


def _digest(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


class ProfileCitation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    span_id: str = Field(min_length=1, max_length=200)
    quote: str = Field(min_length=1, pattern=r"\S")


class TraitRemoval(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    character_id: str = Field(min_length=1, max_length=200)
    expected_trait: str = Field(min_length=1, pattern=r"\S")
    action: Literal["REMOVE_FROM_GLOBAL_PROFILE"]
    reviewer: Literal["AGENT", "HUMAN"]
    reason: str = Field(min_length=1, max_length=2000, pattern=r"\S")
    citations: list[ProfileCitation] = Field(min_length=1, max_length=8)


class CharacterProfileReview(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    context_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    decisions: list[TraitRemoval] = Field(min_length=1, max_length=100)


def profile_context(story: StoryStructure, spans: list[SourceSpan]) -> str:
    return _digest({"story": story.model_dump(mode="json"),
                    "source": [s.model_dump(mode="json") for s in spans]})


def apply_profile_review(story: StoryStructure, spans: list[SourceSpan], value: dict):
    """Atomically remove selected tags; exact evidence is not semantic proof."""
    parsed = CharacterProfileReview.model_validate(value)
    if parsed.context_fingerprint != profile_context(story, spans):
        raise ValueError("STALE_CHARACTER_PROFILE_REVIEW")
    source = {s.id: s for s in spans}
    characters = {c.id: c for c in story.characters}
    if (not spans or len(source) != len(spans) or len(characters) != len(story.characters)
            or [sid for scene in story.scenes for sid in scene.source_span_ids] != list(source)):
        raise ValueError("PROFILE_SOURCE_SCOPE_MISMATCH")
    targets = [(d.character_id, d.expected_trait) for d in parsed.decisions]
    if len(set(targets)) != len(targets):
        raise ValueError("DUPLICATE_PROFILE_DECISION")
    for decision in parsed.decisions:
        character = characters.get(decision.character_id)
        if character is None or character.traits.count(decision.expected_trait) != 1:
            raise ValueError("PROFILE_OLD_VALUE_MISMATCH")
        citations = decision.citations
        if (len({c.span_id for c in citations}) != len(citations)
                or any(c.span_id not in source or c.quote != source[c.span_id].normalized_text
                       for c in citations)):
            raise ValueError("PROFILE_EXACT_SOURCE_CITATION_REQUIRED")
    result = story.model_copy(deep=True)
    for character in result.characters:
        character.traits = [trait for trait in character.traits if (character.id, trait) not in targets]
    result = StoryStructure.model_validate(result.model_dump(mode="json"))
    return result, {"review": parsed.model_dump(mode="json"),
        "before_structure_sha256": _digest(story.model_dump(mode="json")),
        "after_structure_sha256": _digest(result.model_dump(mode="json")),
        "semantic_verification": "EXPLICIT_REVIEWER_JUDGMENT"}


def replay_profile_review(story: StoryStructure, spans: list[SourceSpan], receipt: dict):
    result, expected = apply_profile_review(story, spans, receipt["review"])
    if receipt != expected:
        raise ValueError("PROFILE_REVIEW_RECEIPT_CHANGED")
    return result

"""Private, version-bound structure review foundation (not yet an HTTP flow).

Keep the raw candidate: normalization removes disputed aliases and cast mentions.
Re-normalize after an explicit ownership decision instead of guessing lost cast.
No Provider, persistence, confidence rewrite or blanket pending-list removal.
"""
from __future__ import annotations

import hashlib
import json

from pydantic import BaseModel, ConfigDict, Field

from packages.agent.structure_normalization import (
    RawStoryStructure,
    StructureCoreNormalizationResult,
    normalize_structure_core,
)
from packages.domain import SourceSpan


class StructureReviewSnapshot(BaseModel):
    """Internal snapshot; deliberately separate from canonical StoryStructure."""

    model_config = ConfigDict(extra="forbid")

    project_id: str = Field(min_length=1)
    chapter_id: str = Field(min_length=1)
    version: int = Field(default=1, ge=1)
    raw: RawStoryStructure
    source_spans: list[SourceSpan] = Field(min_length=1)
    confirmed_review_ids: list[str] = Field(default_factory=list)

    def normalized(self) -> StructureCoreNormalizationResult:
        result = normalize_structure_core(
            self.raw, self.source_spans, project_id=self.project_id, chapter_id=self.chapter_id,
        )
        for index, item in enumerate(result.unresolved):
            if item.kind == "ENTITY_UNSURE":
                result.pending_review_ids.append(f"structure-issue:{self.project_id}:{index}")
        # Confirmations only acknowledge low confidence, never missing entities or aliases.
        if self.confirmed_review_ids:
            if result.unresolved or not set(self.confirmed_review_ids) <= set(result.pending_review_ids):
                raise ValueError("confirmation cannot hide unresolved structure facts")
            result.pending_review_ids = [item for item in result.pending_review_ids
                                         if item not in self.confirmed_review_ids]
        return result

    def fingerprint(self) -> str:
        payload = json.dumps(self.model_dump(mode="json"), sort_keys=True, ensure_ascii=False,
                             separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def resolve_alias_conflict(
    snapshot: StructureReviewSnapshot, *, expected_fingerprint: str,
    alias: str, target_character_id: str,
) -> StructureReviewSnapshot:
    """Resolve precisely one contested alias and retain all other review causes.

    Storage must later CAS the persisted fingerprint; this pure function checks
    the supplied snapshot only and does not claim concurrency protection itself.
    """
    # Reparse even model_copy/model_construct inputs before evaluating a decision.
    current = StructureReviewSnapshot.model_validate(snapshot.model_dump(mode="json"))
    if expected_fingerprint != current.fingerprint():
        raise ValueError("stale structure review snapshot")
    alias = " ".join(alias.split())
    if not alias:
        raise ValueError("alias must be non-blank")
    core = current.normalized()
    conflicts = [item for item in core.unresolved
                 if item.kind == "ALIAS_CONFLICT" and item.mention == alias]
    if not conflicts:
        raise ValueError("alias has no pending ownership conflict")
    characters = core.structure.characters
    target_index = next((i for i, character in enumerate(characters)
                         if character.id == target_character_id), None)
    if target_index is None:
        raise ValueError("target character is not in this snapshot")
    # Moving a canonical name would require an entity merge/rename policy.
    if any(character.canonical_name == alias for character in characters):
        raise ValueError("canonical-name conflicts require separate entity review")
    target_name = characters[target_index].canonical_name
    candidate_mentions = {" ".join(name.split()) for item in conflicts for name in item.candidates}
    candidates = {
        " ".join(character.mention.split()) for character in current.raw.characters
        if candidate_mentions.intersection(
            " ".join(value.split()) for value in [character.mention, *character.aliases]
        )
    }
    if target_name not in candidates:
        raise ValueError("target is not an alias conflict candidate")

    updated = current.model_copy(deep=True)
    for character in updated.raw.characters:
        character.aliases = [value for value in character.aliases
                             if " ".join(value.split()) != alias]
    updated.raw.characters[target_index].aliases.append(alias)
    updated.raw.unresolved = [item for item in updated.raw.unresolved if not (
        item.kind == "ALIAS_CONFLICT" and " ".join(item.mention.split()) == alias
    )]
    updated.version += 1
    updated = StructureReviewSnapshot.model_validate(updated.model_dump(mode="json"))
    result = updated.normalized()
    if any(item.kind == "ALIAS_CONFLICT" and item.mention == alias for item in result.unresolved):
        raise ValueError("alias ownership remains unresolved")
    return updated


def confirm_structure_item(
    snapshot: StructureReviewSnapshot, *, expected_fingerprint: str, review_id: str,
) -> StructureReviewSnapshot:
    current = StructureReviewSnapshot.model_validate(snapshot.model_dump(mode="json"))
    if current.fingerprint() != expected_fingerprint:
        raise ValueError("stale structure review snapshot")
    core = current.normalized()
    if core.unresolved or review_id not in core.pending_review_ids:
        raise ValueError("resolve alias/entity conflicts before confirming low confidence")
    current.confirmed_review_ids.append(review_id)
    current.version += 1
    current.normalized()
    return current

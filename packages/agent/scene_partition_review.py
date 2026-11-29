"""Explicit paragraph-bound scene partition review, not an automatic scene detector.

Pure foundation: no session mutation, gate release, attribution or publication.
The caller owns the source and snapshot. Quotations prove provenance, not meaning.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.agent.chapter_units import _quote_groups
from packages.agent.scene_metadata_review import MetadataCitation
from packages.agent.structure_normalization import RawScene
from packages.agent.structure_review import StructureReviewSnapshot
from packages.domain import SourceSpan


class PartitionCast(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str = Field(min_length=1, pattern=r"\S")
    citations: list[MetadataCitation] = Field(min_length=1, max_length=8)
    antecedent_citations: list[MetadataCitation] = Field(default_factory=list, max_length=4)
    reason: str = Field(min_length=1, max_length=1000, pattern=r"\S")


class ScenePartitionPart(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    start_span_id: str = Field(min_length=1)
    end_span_id: str = Field(min_length=1)
    summary: str = Field(min_length=1, max_length=2000, pattern=r"\S")
    # Unknown time is deliberate: a merged scene's original time is not inherited.
    location: str | None = Field(default=None, min_length=1, max_length=200, pattern=r"\S")
    cast: list[PartitionCast] = Field(max_length=200)
    citations: list[MetadataCitation] = Field(min_length=1, max_length=8)
    boundary_reason: str = Field(min_length=1, max_length=1000, pattern=r"\S")


class ScenePartitionDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    scene_index: int = Field(ge=0)
    parts: list[ScenePartitionPart] = Field(min_length=2, max_length=30)
    reviewer: Literal["AGENT", "HUMAN"]
    reason: str = Field(min_length=1, max_length=1000, pattern=r"\S")
    character_confirmations: list[PartitionCharacterConfirmation] = Field(default_factory=list, max_length=200)


class PartitionCharacterConfirmation(BaseModel):
    """Identity acknowledgement only, never a claim of scene presence."""
    model_config = ConfigDict(extra="forbid", strict=True)
    character_id: str = Field(min_length=1)
    citations: list[MetadataCitation] = Field(min_length=1, max_length=8)
    reason: str = Field(min_length=1, max_length=1000, pattern=r"\S")


ScenePartitionDecision.model_rebuild()


def partition_scene(snapshot: StructureReviewSnapshot, *, source_spans: list[SourceSpan],
                    decision: ScenePartitionDecision,
                    expected_fingerprint: str) -> tuple[StructureReviewSnapshot, dict]:
    current = StructureReviewSnapshot.model_validate(snapshot.model_dump(mode="json"))
    decision = ScenePartitionDecision.model_validate(decision.model_dump(mode="json"))
    if current.fingerprint() != expected_fingerprint:
        raise ValueError("STALE_PARTITION_CONTEXT")
    if current.source_spans != source_spans:
        raise ValueError("PARTITION_SOURCE_MISMATCH")
    current.normalized()
    if current.confirmed_review_ids:
        raise ValueError("PARTITION_REQUIRES_UNCONFIRMED_SNAPSHOT")
    if decision.scene_index >= len(current.raw.scenes):
        raise ValueError("UNKNOWN_PARTITION_SCENE")
    original = current.raw.scenes[decision.scene_index]
    source = {s.id: s for s in current.source_spans}
    positions = {s.id: i for i, s in enumerate(current.source_spans)}
    start, end = positions[original.start_span_id], positions[original.end_span_id]
    # Scan the whole unit: do not cut an unclosed or cross-paragraph quotation.
    safe_starts = {g[0].id for g in _quote_groups(current.source_spans)}
    owners: dict[str, list[str]] = {}
    for char in current.raw.characters:
        for name in [char.mention, *char.aliases]:
            owners.setdefault(name, []).append(char.mention)

    def verify(citations, allowed):
        if len({c.span_id for c in citations}) != len(citations):
            raise ValueError("DUPLICATE_PARTITION_CITATION")
        for citation in citations:
            if citation.span_id not in allowed or citation.quote not in source[citation.span_id].normalized_text:
                raise ValueError("INVALID_PARTITION_CITATION")

    cursor = start
    replacements = []
    for part in decision.parts:
        if part.start_span_id not in positions or part.end_span_id not in positions:
            raise ValueError("UNKNOWN_PARTITION_SPAN")
        first, last = positions[part.start_span_id], positions[part.end_span_id]
        if first != cursor or not first <= last <= end:
            raise ValueError("PARTITION_EXACT_COVERAGE_REQUIRED")
        if part.start_span_id not in safe_starts:
            raise ValueError("PARTITION_CUTS_QUOTATION")
        ids = [s.id for s in current.source_spans[first:last + 1]]
        verify(part.citations, ids)
        if part.start_span_id not in {c.span_id for c in part.citations}:
            raise ValueError("PARTITION_BOUNDARY_CITATION_REQUIRED")
        if part.location is not None and not any(part.location in c.quote for c in part.citations):
            raise ValueError("PARTITION_LOCATION_NOT_CITED")
        cast_names = []
        for cast in part.cast:
            if cast.name not in owners or len(set(owners[cast.name])) != 1:
                raise ValueError("AMBIGUOUS_PARTITION_CAST")
            canonical = owners[cast.name][0]
            if cast.name != canonical or canonical in cast_names:
                raise ValueError("PARTITION_CANONICAL_CAST_REQUIRED")
            verify(cast.citations, ids)
            verify(cast.antecedent_citations, [s.id for s in current.source_spans[:first]])
            aliases = [name for name, targets in owners.items() if set(targets) == {canonical}]
            if not any(name in c.quote for name in aliases
                       for c in cast.citations + cast.antecedent_citations):
                raise ValueError("PARTITION_CAST_NAME_NOT_CITED")
            cast_names.append(canonical)
        evidence = list(dict.fromkeys([c.span_id for c in part.citations] +
                                     [c.span_id for cast in part.cast for c in cast.citations]))
        replacements.append(RawScene(
            start_span_id=part.start_span_id, end_span_id=part.end_span_id,
            summary=part.summary, location=part.location, time_of_day="UNKNOWN",
            beats=[], boundary_reason=part.boundary_reason, cast_mentions=cast_names,
            confidence=original.confidence, evidence_span_ids=evidence))
        cursor = last + 1
    if cursor != end + 1:
        raise ValueError("PARTITION_EXACT_COVERAGE_REQUIRED")
    if cursor < len(current.source_spans) and current.source_spans[cursor].id not in safe_starts:
        raise ValueError("PARTITION_CUTS_QUOTATION")
    updated = current.model_copy(deep=True)
    updated.raw.scenes[decision.scene_index:decision.scene_index + 1] = replacements
    core = updated.normalized()
    confirmations = decision.character_confirmations
    if len({item.character_id for item in confirmations}) != len(confirmations):
        raise ValueError("DUPLICATE_PARTITION_CONFIRMATION")
    if confirmations and core.unresolved:
        raise ValueError("UNRESOLVED_PARTITION_IDENTITY")
    for item in confirmations:
        character = next((c for c in core.structure.characters if c.id == item.character_id), None)
        if character is None or item.character_id not in core.pending_review_ids:
            raise ValueError("UNKNOWN_PARTITION_CONFIRMATION")
        verify(item.citations, source)
        if not any(character.canonical_name in c.quote for c in item.citations):
            raise ValueError("PARTITION_CONFIRMATION_NAME_NOT_CITED")
        updated.confirmed_review_ids.append(item.character_id)
    updated.version += 1
    updated.normalized()
    encoded = decision.model_dump(mode="json")
    if not confirmations:
        encoded.pop("character_confirmations")  # Preserve existing frozen receipts.
    receipt = {"version": 1, "before": current.model_dump(mode="json"),
               "decision": encoded, "after_fingerprint": updated.fingerprint(),
               "semantic_verification": "EXPLICIT_REVIEWER_JUDGMENT"}
    return updated, receipt


def replay_scene_partition(snapshot: StructureReviewSnapshot, *, source_spans: list[SourceSpan],
                           receipt: dict) -> StructureReviewSnapshot:
    if not isinstance(receipt, dict) or set(receipt) != {
        "version", "before", "decision", "after_fingerprint", "semantic_verification"
    }:
        raise ValueError("INVALID_PARTITION_RECEIPT")
    updated, expected = partition_scene(
        snapshot, source_spans=source_spans,
        decision=ScenePartitionDecision.model_validate(receipt["decision"]),
        expected_fingerprint=snapshot.fingerprint())
    if receipt != expected:
        raise ValueError("PARTITION_RECEIPT_MISMATCH")
    return updated

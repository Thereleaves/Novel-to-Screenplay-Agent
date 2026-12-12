"""Explicit paragraph-bound scene partition review, not an automatic scene detector.

Pure foundation: no session mutation, gate release, attribution or publication.
The caller owns the source and snapshot. Quotations prove provenance, not meaning.
"""
from __future__ import annotations

import hashlib
import json
from itertools import pairwise
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from packages.agent.chapter_units import _quote_groups
from packages.agent.scene_metadata_review import MetadataCitation
from packages.agent.structure_normalization import RawCharacter, RawScene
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


class PartitionSceneConfirmation(BaseModel):
    """Explicit acknowledgement of one new part; never a confidence increase."""
    model_config = ConfigDict(extra="forbid", strict=True)
    part_index: int = Field(ge=0)
    citations: list[MetadataCitation] = Field(min_length=1, max_length=8)
    reason: str = Field(min_length=1, max_length=1000, pattern=r"\S")


class SceneRepartitionDecision(ScenePartitionDecision):
    """Additive range contract. Legacy single-scene request encoding stays intact."""
    end_scene_index: int = Field(ge=0)
    parts: list[ScenePartitionPart] = Field(min_length=1, max_length=30)
    scene_confirmations: list[PartitionSceneConfirmation] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def adjacent_range(self):
        if self.end_scene_index <= self.scene_index:
            raise ValueError("PARTITION_ADJACENT_RANGE_REQUIRED")
        return self


class SceneRestatementDecision(ScenePartitionDecision):
    """Source-bound revision before attribution without pretending to split a scene.

    Coverage stays identical. Time becomes UNKNOWN, not an assertion that all
    source events happen together. Source-risk checks still run afterwards.
    """
    revision_kind: Literal["RESTATE_SINGLE_SCENE"]
    parts: list[ScenePartitionPart] = Field(min_length=1, max_length=1)


class PartitionAddedCharacter(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str = Field(min_length=1, max_length=120, pattern=r"\S")
    entity_kind: Literal["INDIVIDUAL", "GROUP"]
    citations: list[MetadataCitation] = Field(min_length=1, max_length=8)
    reason: str = Field(min_length=1, max_length=1000, pattern=r"\S")


class SceneRepartitionWithEntitiesDecision(SceneRepartitionDecision):
    """Explicit missing-role additions, atomic with the source-range revision."""
    added_characters: list[PartitionAddedCharacter] = Field(min_length=1, max_length=20)


class PartitionExcludedCharacter(BaseModel):
    """Explicit rejection of an uncast, unmentioned context-only raw entity."""
    model_config = ConfigDict(extra="forbid", strict=True)
    character_index: int = Field(ge=0)
    expected_name: str = Field(min_length=1, pattern=r"\S")
    citations: list[MetadataCitation] = Field(min_length=1, max_length=200)
    reason: str = Field(min_length=8, max_length=1000, pattern=r"\S")


class SceneRepartitionWithExclusionsDecision(SceneRepartitionDecision):
    excluded_characters: list[PartitionExcludedCharacter] = Field(min_length=1, max_length=20)


class PartitionCharacterLabelReview(PartitionExcludedCharacter):
    """Keep the entity, remove ambiguous aliases and explicitly resolve its issue."""
    remove_aliases: list[str] = Field(default_factory=list)
    resolve_entity_issue: bool = False
    confirm_low_confidence: bool = False


class SceneRepartitionWithLabelReviewsDecision(SceneRepartitionDecision):
    character_reviews: list[PartitionCharacterLabelReview] = Field(min_length=1, max_length=200)


def parse_partition_decision(value: dict) -> ScenePartitionDecision:
    model = ScenePartitionDecision
    if isinstance(value, dict):
        if value.get("revision_kind") == "CORRECT_STRUCTURE":
            from packages.agent.structure_correction_review import StructureCorrectionDecision
            model = StructureCorrectionDecision
        elif "revision_kind" in value:
            model = SceneRestatementDecision
        elif "character_reviews" in value:
            model = SceneRepartitionWithLabelReviewsDecision
        elif "excluded_characters" in value:
            model = SceneRepartitionWithExclusionsDecision
        elif "added_characters" in value:
            model = SceneRepartitionWithEntitiesDecision
        elif "end_scene_index" in value:
            model = SceneRepartitionDecision
    return model.model_validate(value)


def partition_scene(snapshot: StructureReviewSnapshot, *, source_spans: list[SourceSpan],
                    decision: ScenePartitionDecision | SceneRepartitionDecision,
                    expected_fingerprint: str) -> tuple[StructureReviewSnapshot, dict]:
    current = StructureReviewSnapshot.model_validate(snapshot.model_dump(mode="json"))
    # JSON serialization may turn an invalid constructed bool into int 1.
    # Validate Python values before serializing the durable decision.
    decision = parse_partition_decision(decision.model_dump(mode="python"))
    if current.fingerprint() != expected_fingerprint:
        raise ValueError("STALE_PARTITION_CONTEXT")
    if current.source_spans != source_spans:
        raise ValueError("PARTITION_SOURCE_MISMATCH")
    current.normalized()
    if current.confirmed_review_ids:
        raise ValueError("PARTITION_REQUIRES_UNCONFIRMED_SNAPSHOT")
    if getattr(decision, 'revision_kind', None) == 'CORRECT_STRUCTURE':
        from packages.agent.structure_correction_review import correct_structure
        return correct_structure(current, source_spans=source_spans, decision=decision,
                                 expected_fingerprint=expected_fingerprint)
    original_snapshot = current.model_copy(deep=True)
    label_confirmations = []
    if isinstance(decision, SceneRepartitionWithLabelReviewsDecision):
        indexes = [d.character_index for d in decision.character_reviews]
        if len(set(indexes)) != len(indexes):
            raise ValueError('DUPLICATE_CHARACTER_LABEL_REVIEW')
        for item in decision.character_reviews:
            if item.character_index >= len(current.raw.characters):
                raise ValueError('UNKNOWN_CHARACTER_LABEL_REVIEW')
            char = current.raw.characters[item.character_index]
            if item.expected_name != char.mention or [(c.span_id, c.quote) for c in item.citations] != [
                    (s.id, s.normalized_text) for s in source_spans]:
                raise ValueError('CHARACTER_LABEL_SOURCE_OR_NAME_CHANGED')
            if (len(set(item.remove_aliases)) != len(item.remove_aliases)
                    or not set(item.remove_aliases) <= set(char.aliases)):
                raise ValueError('CHARACTER_LABEL_ALIAS_NOT_OWNED')
            if any(set(item.remove_aliases).intersection(s.cast_mentions) for s in current.raw.scenes):
                raise ValueError('CHARACTER_LABEL_ALIAS_USED_BY_CAST')
            char.aliases = [a for a in char.aliases if a not in item.remove_aliases]
            if item.resolve_entity_issue:
                matches = [u for u in current.raw.unresolved if u.kind == 'ENTITY_UNSURE'
                           and u.mention == char.mention and not u.candidates]
                if len(matches) != 1:
                    raise ValueError('CHARACTER_LABEL_EXACT_ENTITY_ISSUE_REQUIRED')
                current.raw.unresolved.remove(matches[0])
            if item.confirm_low_confidence:
                label_confirmations.append(item.character_index)
    end_index = decision.end_scene_index if isinstance(decision, SceneRepartitionDecision) else decision.scene_index
    if decision.scene_index >= len(current.raw.scenes) or end_index >= len(current.raw.scenes):
        raise ValueError("UNKNOWN_PARTITION_SCENE")
    originals = current.raw.scenes[decision.scene_index:end_index + 1]
    source = {s.id: s for s in current.source_spans}
    positions = {s.id: i for i, s in enumerate(current.source_spans)}
    ranges = [(positions[s.start_span_id], positions[s.end_span_id], s.confidence) for s in originals]
    start, end = ranges[0][0], ranges[-1][1]
    if any(first > last for first, last, _ in ranges) or any(
        left[1] + 1 != right[0] for left, right in pairwise(ranges)
    ):
        raise ValueError("PARTITION_ADJACENT_SOURCE_REQUIRED")
    # Scan the whole unit: do not cut an unclosed or cross-paragraph quotation.
    safe_starts = {g[0].id for g in _quote_groups(current.source_spans)}
    excluded_indexes, excluded_issues = set(), set()
    if isinstance(decision, SceneRepartitionWithExclusionsDecision):
        for item in decision.excluded_characters:
            if item.character_index in excluded_indexes or item.character_index >= len(current.raw.characters):
                raise ValueError('INVALID_PARTITION_EXCLUSION_TARGET')
            char = current.raw.characters[item.character_index]
            names = {char.mention, *char.aliases}
            if item.expected_name != char.mention:
                raise ValueError('PARTITION_EXCLUSION_NAME_CHANGED')
            if any(n in s.normalized_text for n in names for s in source_spans):
                raise ValueError('PARTITION_EXCLUSION_MENTIONED_IN_SOURCE')
            if any(names.intersection(s.cast_mentions) for s in current.raw.scenes):
                raise ValueError('PARTITION_EXCLUSION_CAST_REFERENCED')
            if any(names.intersection([c.mention, *c.aliases]) for i, c in enumerate(current.raw.characters)
                   if i != item.character_index):
                raise ValueError('PARTITION_EXCLUSION_AMBIGUOUS_NAME')
            # Full unit coverage, not selected snippets or only a suspect model citation.
            if [(c.span_id, c.quote) for c in item.citations] != [
                    (s.id, s.normalized_text) for s in source_spans]:
                raise ValueError('PARTITION_EXCLUSION_FULL_SOURCE_REQUIRED')
            for i, issue in enumerate(current.raw.unresolved):
                if names.intersection([issue.mention, *issue.candidates]):
                    if issue.kind != 'ENTITY_UNSURE' or issue.mention not in names or issue.candidates:
                        raise ValueError('PARTITION_EXCLUSION_OTHER_ISSUE')
                    excluded_issues.add(i)
            excluded_indexes.add(item.character_index)
    owners: dict[str, list[str]] = {}
    for i, char in enumerate(current.raw.characters):
        if i in excluded_indexes:
            continue
        for name in [char.mention, *char.aliases]:
            owners.setdefault(name, []).append(char.mention)

    def verify(citations, allowed):
        if len({c.span_id for c in citations}) != len(citations):
            raise ValueError("DUPLICATE_PARTITION_CITATION")
        for citation in citations:
            if citation.span_id not in allowed or citation.quote not in source[citation.span_id].normalized_text:
                raise ValueError("INVALID_PARTITION_CITATION")

    additions = []
    if isinstance(decision, SceneRepartitionWithEntitiesDecision):
        occupied = {" ".join(name.split()) for name in owners}
        # This append-only contract must not silently fix an existing identity
        # dispute or a raw cast reference that currently has no canonical owner.
        referenced = {" ".join(name.split()) for scene in current.raw.scenes for name in scene.cast_mentions}
        referenced.update(" ".join(name.split()) for issue in current.raw.unresolved
                          for name in [issue.mention, *issue.candidates])
        used = {cast.name for part in decision.parts for cast in part.cast}
        selected_ids = [s.id for s in current.source_spans[start:end + 1]]
        for item in decision.added_characters:
            if item.name != " ".join(item.name.split()):
                raise ValueError("PARTITION_ADDED_NAME_MUST_BE_NORMALIZED")
            if item.name in occupied or item.name in referenced:
                raise ValueError("PARTITION_ADDED_NAME_CONFLICT")
            if item.name not in used:
                raise ValueError("PARTITION_ADDED_CHARACTER_MUST_PARTICIPATE")
            verify(item.citations, selected_ids)
            if not any(item.name in c.quote for c in item.citations):
                raise ValueError("PARTITION_ADDED_NAME_NOT_CITED")
            additions.append(RawCharacter(mention=item.name, aliases=[], traits=[], role_type=None,
                confidence=0.0, evidence_span_ids=[c.span_id for c in item.citations]))
            occupied.add(item.name)
            owners[item.name] = [item.name]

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
            confidence=min(confidence for a, b, confidence in ranges if a <= last and first <= b),
            evidence_span_ids=evidence))
        cursor = last + 1
    if cursor != end + 1:
        raise ValueError("PARTITION_EXACT_COVERAGE_REQUIRED")
    if cursor < len(current.source_spans) and current.source_spans[cursor].id not in safe_starts:
        raise ValueError("PARTITION_CUTS_QUOTATION")
    updated = current.model_copy(deep=True)
    updated.raw.characters = [c for i, c in enumerate(updated.raw.characters) if i not in excluded_indexes]
    updated.raw.unresolved = [u for i, u in enumerate(updated.raw.unresolved) if i not in excluded_issues]
    updated.raw.characters.extend(additions)
    updated.raw.scenes[decision.scene_index:end_index + 1] = replacements
    core = updated.normalized()
    if label_confirmations and core.unresolved:
        raise ValueError('UNRESOLVED_CHARACTER_LABEL_REVIEW')
    for index in label_confirmations:
        cid = core.structure.characters[index].id
        if cid not in core.pending_review_ids:
            raise ValueError('CHARACTER_LABEL_NOT_PENDING')
        updated.confirmed_review_ids.append(cid)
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
    if isinstance(decision, SceneRepartitionDecision):
        scene_confirmations = decision.scene_confirmations
        if len({item.part_index for item in scene_confirmations}) != len(scene_confirmations):
            raise ValueError("DUPLICATE_PARTITION_CONFIRMATION")
        if scene_confirmations and core.unresolved:
            raise ValueError("UNRESOLVED_PARTITION_IDENTITY")
        for item in scene_confirmations:
            if item.part_index >= len(replacements):
                raise ValueError("UNKNOWN_PARTITION_CONFIRMATION")
            part = decision.parts[item.part_index]
            scene = next(s for s in core.structure.scenes
                         if s.source_span_ids[0] == part.start_span_id and s.source_span_ids[-1] == part.end_span_id)
            if scene.id not in core.pending_review_ids or scene.confidence is None or scene.confidence >= 0.70:
                raise ValueError("UNKNOWN_PARTITION_CONFIRMATION")
            verify(item.citations, scene.source_span_ids)
            updated.confirmed_review_ids.append(scene.id)
    updated.version += 1
    updated.normalized()
    encoded = decision.model_dump(mode="json")
    if not confirmations:
        encoded.pop("character_confirmations")  # Preserve existing frozen receipts.
    receipt_version = (6 if isinstance(decision, SceneRestatementDecision)
                       else 5 if isinstance(decision, SceneRepartitionWithLabelReviewsDecision)
                       else 4 if isinstance(decision, SceneRepartitionWithExclusionsDecision)
                       else 3 if isinstance(decision, SceneRepartitionWithEntitiesDecision)
                       else 2 if isinstance(decision, SceneRepartitionDecision) else 1)
    receipt = {"version": receipt_version,
               "before": original_snapshot.model_dump(mode="json"),
               "decision": encoded, "after_fingerprint": updated.fingerprint(),
               "semantic_verification": "EXPLICIT_REVIEWER_JUDGMENT"}
    if receipt_version in (3, 4, 5, 6):
        # Group/individual interpretation and reasons do not change raw schema.
        # Bind them separately without changing any legacy receipt bytes.
        receipt["decision_fingerprint"] = hashlib.sha256(json.dumps(
            encoded, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    return updated, receipt


def replay_scene_partition(snapshot: StructureReviewSnapshot, *, source_spans: list[SourceSpan],
                           receipt: dict) -> StructureReviewSnapshot:
    if not isinstance(receipt, dict) or "version" not in receipt:
        raise ValueError("INVALID_PARTITION_RECEIPT")
    keys = {"version", "before", "decision", "after_fingerprint", "semantic_verification"}
    if receipt.get("version") in (3, 4, 5, 6, 7):
        keys.add("decision_fingerprint")
    if (set(receipt) != keys or type(receipt["version"]) is not int
            or receipt["version"] not in (1, 2, 3, 4, 5, 6, 7)):
        raise ValueError("INVALID_PARTITION_RECEIPT")
    updated, expected = partition_scene(
        snapshot, source_spans=source_spans,
        decision=parse_partition_decision(receipt["decision"]),
        expected_fingerprint=snapshot.fingerprint())
    if receipt != expected:
        raise ValueError("PARTITION_RECEIPT_MISMATCH")
    return updated

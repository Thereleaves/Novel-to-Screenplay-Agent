"""Pure, source-bound split proposal; does not release a session or publish results.

Names must come from the disputed character, not be invented by the reviewer.
Exact citations prove provenance only, not the semantic correctness of a split.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from packages.agent.scene_metadata_review import MetadataCitation
from packages.agent.structure_normalization import RawCharacter
from packages.agent.structure_review import StructureReviewSnapshot
from packages.domain import SourceSpan


class SplitIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str = Field(min_length=1, pattern=r"\S")
    aliases: list[str] = Field(default_factory=list)
    citations: list[MetadataCitation] = Field(min_length=1, max_length=8)


class SplitSceneCast(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    scene_index: int = Field(ge=0)
    names: list[str] = Field(min_length=1, max_length=2)


class EntitySeparationDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    review_id: str = Field(min_length=1)
    character_index: int = Field(ge=0)
    identities: list[SplitIdentity] = Field(min_length=2, max_length=2)
    retired_aliases: list[str] = Field(default_factory=list)
    scene_casts: list[SplitSceneCast]
    reason: str = Field(min_length=1, max_length=1000, pattern=r"\S")


def separate_entity(snapshot: StructureReviewSnapshot, *, source_spans: list[SourceSpan],
                    decision: EntitySeparationDecision,
                    expected_fingerprint: str) -> tuple[StructureReviewSnapshot, dict]:
    current = StructureReviewSnapshot.model_validate(snapshot.model_dump(mode="json"))
    decision = EntitySeparationDecision.model_validate(decision.model_dump(mode="json"))
    if current.fingerprint() != expected_fingerprint:
        raise ValueError("STALE_SEPARATION_CONTEXT")
    # Caller supplies the authoritative current-unit source, not receipt-owned text.
    if current.source_spans != source_spans:
        raise ValueError("SEPARATION_SOURCE_MISMATCH")
    current.normalized()
    if current.confirmed_review_ids:
        raise ValueError("SEPARATION_REQUIRES_UNCONFIRMED_SNAPSHOT")
    issues = [(i, issue) for i, issue in enumerate(current.raw.unresolved)
              if decision.review_id == f"structure-issue:{current.project_id}:{i}"
              and issue.kind == "ENTITY_UNSURE"]
    if len(issues) != 1 or decision.character_index >= len(current.raw.characters):
        raise ValueError("UNKNOWN_SEPARATION_TARGET")
    issue_index, issue = issues[0]
    original = current.raw.characters[decision.character_index]
    old_names = [original.mention, *original.aliases]
    if issue.mention not in old_names:
        raise ValueError("SEPARATION_ISSUE_OWNER_MISMATCH")
    assigned = [n for identity in decision.identities for n in [identity.name, *identity.aliases]]
    partition = assigned + decision.retired_aliases
    if (len(set(old_names)) != len(old_names) or len(set(partition)) != len(partition)
            or set(partition) != set(old_names)
            or decision.identities[0].name != original.mention):
        raise ValueError("INVALID_SEPARATION_NAME_PARTITION")
    others = {n for i, char in enumerate(current.raw.characters)
              if i != decision.character_index for n in [char.mention, *char.aliases]}
    if others.intersection(old_names):
        raise ValueError("SEPARATION_HAS_OTHER_OWNERS")
    source = {s.id: s for s in source_spans}
    cited = set()
    for identity in decision.identities:
        ids = [c.span_id for c in identity.citations]
        if len(set(ids)) != len(ids):
            raise ValueError("DUPLICATE_SEPARATION_CITATION")
        for citation in identity.citations:
            if (citation.span_id not in source
                    or citation.quote not in source[citation.span_id].normalized_text):
                raise ValueError("INVALID_SEPARATION_CITATION")
        if not any(identity.name in c.quote for c in identity.citations):
            raise ValueError("SEPARATION_NAME_NOT_CITED")
        cited.update(ids)
    if not set(issue.span_ids) <= cited:
        raise ValueError("SEPARATION_ISSUE_EVIDENCE_REQUIRED")
    affected = {i for i, scene in enumerate(current.raw.scenes)
                if set(scene.cast_mentions).intersection(old_names)}
    if (len(decision.scene_casts) != len(affected)
            or {s.scene_index for s in decision.scene_casts} != affected):
        raise ValueError("SEPARATION_CAST_COVERAGE_REQUIRED")
    names = {identity.name for identity in decision.identities}
    positions = {s.id: i for i, s in enumerate(source_spans)}
    updated = current.model_copy(deep=True)
    for cast in decision.scene_casts:
        if len(set(cast.names)) != len(cast.names) or not set(cast.names) <= names:
            raise ValueError("INVALID_SEPARATION_CAST")
        scene = updated.raw.scenes[cast.scene_index]
        for identity in decision.identities:
            if identity.name in cast.names and not any(
                positions[scene.start_span_id] <= positions[c.span_id] <= positions[scene.end_span_id]
                for c in identity.citations
            ):
                raise ValueError("SEPARATION_CAST_SOURCE_REQUIRED")
        scene.cast_mentions = [n for n in scene.cast_mentions if n not in old_names] + cast.names
    for i, identity in enumerate(decision.identities):
        # Do not copy potentially conflated traits/role to either person.
        character = RawCharacter(mention=identity.name, aliases=identity.aliases,
                                 confidence=original.confidence,
                                 evidence_span_ids=[c.span_id for c in identity.citations])
        if i == 0:
            updated.raw.characters[decision.character_index] = character
        else:
            updated.raw.characters.append(character)
    del updated.raw.unresolved[issue_index]
    updated.version += 1
    updated.normalized()
    receipt = {"version": 1, "before": current.model_dump(mode="json"),
               "decision": decision.model_dump(mode="json"),
               "after_fingerprint": updated.fingerprint(),
               "semantic_verification": "EXPLICIT_REVIEWER_JUDGMENT"}
    return updated, receipt


def replay_entity_separation(snapshot: StructureReviewSnapshot, *, source_spans: list[SourceSpan],
                             receipt: dict) -> StructureReviewSnapshot:
    if not isinstance(receipt, dict) or set(receipt) != {
        "version", "before", "decision", "after_fingerprint", "semantic_verification"
    }:
        raise ValueError("INVALID_SEPARATION_RECEIPT")
    updated, expected = separate_entity(
        snapshot, source_spans=source_spans,
        decision=EntitySeparationDecision.model_validate(receipt["decision"]),
        expected_fingerprint=snapshot.fingerprint())
    if receipt != expected:
        raise ValueError("SEPARATION_RECEIPT_MISMATCH")
    return updated

"""Source-bound identity review foundation, not an automatic identity resolver.

This pure API does not publish, persist, or release a chapter-session gate.
Callers must CAS the session and enforce the returned identity at reconciliation.
Exact quotations establish provenance, not the truth of a reviewer's interpretation.
"""
from __future__ import annotations

import hashlib
import json

from pydantic import BaseModel, ConfigDict, Field

from packages.agent.scene_metadata_review import MetadataCitation
from packages.agent.structure_review import StructureReviewSnapshot
from packages.domain import SourceSpan, StoryStructure, make_character_id


class EntityIdentityDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    review_id: str = Field(min_length=1)
    local_character_id: str = Field(min_length=1)
    target_character_id: str | None = Field(min_length=1)
    citations: list[MetadataCitation] = Field(min_length=1, max_length=8)
    reason: str = Field(min_length=1, max_length=1000, pattern=r"\S")


def _digest(value: dict) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(",", ":")).encode()).hexdigest()


def identity_context_fingerprint(snapshot: StructureReviewSnapshot, *,
                                 accepted: StoryStructure, source_spans: list[SourceSpan]) -> str:
    """Bind a decision to the exact candidate, accepted registry and source corpus."""
    return _digest({"snapshot": snapshot.model_dump(mode="json"),
                    "accepted": accepted.model_dump(mode="json"),
                    "source_spans": [s.model_dump(mode="json") for s in source_spans]})


def resolve_entity_identity(snapshot: StructureReviewSnapshot, *,
                            accepted: StoryStructure, source_spans: list[SourceSpan],
                            decision: EntityIdentityDecision,
                            expected_context_fingerprint: str) -> tuple[StructureReviewSnapshot, dict]:
    """Resolve exactly one explicit raw ENTITY_UNSURE against an existing identity or an explicit NEW mapping.

Only current-unit or already accepted earlier source may be cited. The narrow
first contract requires the mention and target canonical name in one quotation;
co-occurrence alone is NOT semantic verification. The reason is an explicit
reviewer judgment. Generated missing-cast issues and identity merges are excluded.
"""
    current = StructureReviewSnapshot.model_validate(snapshot.model_dump(mode="json"))
    accepted = StoryStructure.model_validate(accepted.model_dump(mode="json"))
    spans = [SourceSpan.model_validate(s.model_dump(mode="json")) for s in source_spans]
    decision = EntityIdentityDecision.model_validate(decision.model_dump(mode="json"))
    binding = identity_context_fingerprint(current, accepted=accepted, source_spans=spans)
    if binding != expected_context_fingerprint:
        raise ValueError("STALE_ENTITY_CONTEXT")
    source = {s.id: s for s in spans}
    coordinates = [(s.chapter_index, s.paragraph_index) for s in spans]
    if (not spans or len(source) != len(spans) or len({s.document_id for s in spans}) != 1
            or coordinates != sorted(set(coordinates))):
        raise ValueError("INVALID_ENTITY_SOURCE")
    if any(source.get(s.id) != s for s in current.source_spans):
        raise ValueError("ENTITY_SOURCE_MISMATCH")
    first = min((s.chapter_index, s.paragraph_index) for s in current.source_spans)
    allowed = {s.id for s in current.source_spans}
    for scene in accepted.scenes:
        for sid in scene.source_span_ids:
            span = source.get(sid)
            if span is None or (span.chapter_index, span.paragraph_index) >= first:
                raise ValueError("INVALID_ACCEPTED_ENTITY_SOURCE")
            allowed.add(sid)
    if [c.id for c in accepted.characters] != [make_character_id(current.project_id, i + 1)
                                               for i in range(len(accepted.characters))]:
        raise ValueError("FOREIGN_ENTITY_REGISTRY")
    core = current.normalized()
    matches = [(i, issue) for i, issue in enumerate(core.unresolved)
               if f"structure-issue:{current.project_id}:{i}" == decision.review_id
               and issue.kind == "ENTITY_UNSURE"]
    if len(matches) != 1:
        raise ValueError("UNKNOWN_ENTITY_ISSUE")
    index, issue = matches[0]
    if index >= len(current.raw.unresolved) or current.raw.unresolved[index].kind != "ENTITY_UNSURE":
        raise ValueError("EXPLICIT_ENTITY_ISSUE_REQUIRED")
    owners = [c for c in core.structure.characters
              if issue.mention in [c.canonical_name, *c.aliases]]
    if len(owners) != 1 or owners[0].id != decision.local_character_id:
        raise ValueError("AMBIGUOUS_LOCAL_ENTITY")
    targets = [c for c in accepted.characters if c.id == decision.target_character_id]
    if decision.target_character_id is not None and len(targets) != 1:
        raise ValueError("UNKNOWN_ENTITY_TARGET")
    if len({c.span_id for c in decision.citations}) != len(decision.citations):
        raise ValueError("DUPLICATE_ENTITY_CITATION")
    for citation in decision.citations:
        if citation.span_id not in allowed or citation.quote not in source[citation.span_id].normalized_text:
            raise ValueError("INVALID_ENTITY_CITATION")
    new = decision.target_character_id is None
    if new:
        # A null target is an explicit NEW mapping, never an arbitrary issue dismissal.
        if (issue.candidates or owners[0].canonical_name != issue.mention
                or issue.mention != current.raw.unresolved[index].mention
                or len(decision.reason.strip()) < 8
                or not set(issue.span_ids) <= {c.span_id for c in decision.citations}
                or any(c.span_id not in issue.span_ids for c in decision.citations)
                or not any(issue.mention in c.quote for c in decision.citations)):
            raise ValueError("NEW_ENTITY_EXACT_ISSUE_REQUIRED")
    elif not any(issue.mention in c.quote and targets[0].canonical_name in c.quote
               for c in decision.citations):
        raise ValueError("ENTITY_NAMES_NOT_IN_QUOTATION")
    updated = current.model_copy(deep=True)
    del updated.raw.unresolved[index]
    updated.version += 1
    if new and decision.local_character_id in updated.normalized().pending_review_ids:
        updated.confirmed_review_ids.append(decision.local_character_id)
    updated.normalized()
    receipt = {"version": 2 if new else 1, "context_fingerprint": binding,
               "before": current.model_dump(mode="json"),
               "after_fingerprint": updated.fingerprint(),
               "decision": decision.model_dump(mode="json"),
               "semantic_verification": "EXPLICIT_REVIEWER_JUDGMENT"}
    return updated, receipt


def replay_entity_identity(snapshot: StructureReviewSnapshot, *, accepted: StoryStructure,
                           source_spans: list[SourceSpan], receipt: dict) -> StructureReviewSnapshot:
    """Revalidate against caller-owned originals, never trust receipt-embedded source."""
    if set(receipt) != {"version", "context_fingerprint", "before", "after_fingerprint",
                        "decision", "semantic_verification"}:
        raise ValueError("INVALID_ENTITY_RECEIPT")
    updated, expected = resolve_entity_identity(
        snapshot, accepted=accepted, source_spans=source_spans,
        decision=EntityIdentityDecision.model_validate(receipt["decision"]),
        expected_context_fingerprint=receipt["context_fingerprint"])
    if receipt != expected:
        raise ValueError("ENTITY_RECEIPT_MISMATCH")
    return updated

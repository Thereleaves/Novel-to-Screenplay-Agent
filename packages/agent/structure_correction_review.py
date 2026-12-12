"""Explicit whole-unit correction, not a model-output sanitizer.

Only remove reviewed aliases/role labels and register already-referenced missing
cast. All scenes are then source-bound repartitioned by the existing validator.
No rename, merge, invented role, confidence uplift or automatic acceptance.
"""
from __future__ import annotations

import hashlib
import json
from typing import Literal

from pydantic import Field

from packages.agent.scene_partition_review import (
    PartitionAddedCharacter,
    PartitionExcludedCharacter,
    SceneRepartitionDecision,
    partition_scene,
)
from packages.agent.structure_normalization import RawCharacter


class CharacterMetadataCorrection(PartitionExcludedCharacter):
    remove_aliases: list[str] = Field(default_factory=list, max_length=200)
    clear_role_type: bool = False


class MissingCastRegistration(PartitionAddedCharacter):
    # Optional only when no explicit raw issue exists. Generated missing-cast
    # issues are resolved by re-normalization, not by deleting pending IDs.
    unresolved_index: int | None = Field(default=None, ge=0)


class StructureCorrectionDecision(SceneRepartitionDecision):
    revision_kind: Literal['CORRECT_STRUCTURE']
    character_corrections: list[CharacterMetadataCorrection] = Field(default_factory=list, max_length=200)
    missing_cast: list[MissingCastRegistration] = Field(default_factory=list, max_length=20)


def correct_structure(snapshot, *, source_spans, decision, expected_fingerprint):
    """Called after partition_scene's stale/source/confirmation checks."""
    if snapshot.fingerprint() != expected_fingerprint or snapshot.source_spans != source_spans:
        raise ValueError('STALE_CORRECTION_SOURCE_OR_SNAPSHOT')
    if (decision.scene_index != 0 or decision.end_scene_index != len(snapshot.raw.scenes) - 1
            or not (decision.character_corrections or decision.missing_cast)):
        raise ValueError('CORRECTION_REQUIRES_WHOLE_UNIT_AND_CHARACTER_EDIT')
    current = snapshot.model_copy(deep=True)
    source = {s.id: s for s in source_spans}
    full_source = [(s.id, s.normalized_text) for s in source_spans]
    indexes = [item.character_index for item in decision.character_corrections]
    if len(indexes) != len(set(indexes)):
        raise ValueError('DUPLICATE_CHARACTER_CORRECTION')
    for item in decision.character_corrections:
        if item.character_index >= len(current.raw.characters):
            raise ValueError('UNKNOWN_CORRECTION_CHARACTER')
        char = current.raw.characters[item.character_index]
        if (item.expected_name != char.mention
                or [(c.span_id, c.quote) for c in item.citations] != full_source):
            raise ValueError('CORRECTION_FULL_SOURCE_OR_NAME_MISMATCH')
        if (not (item.remove_aliases or item.clear_role_type)
                or len(item.remove_aliases) != len(set(item.remove_aliases))
                or not set(item.remove_aliases) <= set(char.aliases)):
            raise ValueError('INVALID_CORRECTION_ALIAS_REMOVAL')
        if any(set(item.remove_aliases).intersection(s.cast_mentions) for s in current.raw.scenes):
            raise ValueError('CORRECTION_ALIAS_USED_BY_CAST')
        if any(set(item.remove_aliases).intersection([u.mention, *u.candidates]) for u in current.raw.unresolved):
            raise ValueError('CORRECTION_ALIAS_USED_BY_ISSUE')
        if item.clear_role_type and not char.role_type:
            raise ValueError('CORRECTION_ROLE_ALREADY_EMPTY')
        char.aliases = [a for a in char.aliases if a not in item.remove_aliases]
        if item.clear_role_type:
            char.role_type = None

    occupied = {' '.join(n.split()) for c in snapshot.raw.characters for n in [c.mention, *c.aliases]}
    referenced = {n for s in snapshot.raw.scenes for n in s.cast_mentions}
    used = {c.name for p in decision.parts for c in p.cast}
    resolved = set()
    for item in decision.missing_cast:
        if (item.name != ' '.join(item.name.split()) or item.name in occupied
                or item.name not in referenced or item.name not in used):
            raise ValueError('CORRECTION_EXPLICIT_MISSING_CAST_REQUIRED')
        if (len({c.span_id for c in item.citations}) != len(item.citations)
                or any(c.span_id not in source or c.quote not in source[c.span_id].normalized_text
                       for c in item.citations)
                or not any(item.name in c.quote for c in item.citations)):
            raise ValueError('CORRECTION_INVALID_CAST_CITATION')
        matches = [i for i, u in enumerate(snapshot.raw.unresolved)
                   if item.name in [u.mention, *u.candidates]]
        if matches:
            if matches != [item.unresolved_index]:
                raise ValueError('CORRECTION_EXACT_ENTITY_ISSUE_REQUIRED')
            issue = snapshot.raw.unresolved[matches[0]]
            if (issue.kind != 'ENTITY_UNSURE' or issue.mention != item.name or issue.candidates
                    or not set(issue.span_ids) <= {c.span_id for c in item.citations}):
                raise ValueError('CORRECTION_AMBIGUOUS_ENTITY_ISSUE')
            resolved.add(matches[0])
        elif item.unresolved_index is not None:
            raise ValueError('CORRECTION_UNKNOWN_ENTITY_ISSUE')
        current.raw.characters.append(RawCharacter(
            mention=item.name, aliases=[], traits=[], role_type=None, confidence=0.0,
            evidence_span_ids=[c.span_id for c in item.citations]))
        occupied.add(item.name)
    current.raw.unresolved = [u for i, u in enumerate(current.raw.unresolved) if i not in resolved]
    # The existing validator enforces coverage, source quotes, locations, cast,
    # quote-safe boundaries and explicit low-confidence confirmations. Its
    # intermediate receipt is not exposed as if it were the model original.
    encoded = decision.model_dump(mode='json')
    base = {k: v for k, v in encoded.items()
            if k not in {'revision_kind', 'character_corrections', 'missing_cast'}}
    updated, _ = partition_scene(current, source_spans=source_spans,
        decision=SceneRepartitionDecision.model_validate(base), expected_fingerprint=current.fingerprint())
    receipt = {'version': 7, 'before': snapshot.model_dump(mode='json'),
        'decision': encoded, 'after_fingerprint': updated.fingerprint(),
        'semantic_verification': 'EXPLICIT_REVIEWER_JUDGMENT',
        'decision_fingerprint': hashlib.sha256(json.dumps(encoded, sort_keys=True, ensure_ascii=False,
            separators=(',', ':')).encode()).hexdigest()}
    return updated, receipt

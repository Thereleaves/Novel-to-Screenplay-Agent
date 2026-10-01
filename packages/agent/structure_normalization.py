"""Deterministic A5.1a normalization for structure-only model output."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from packages.domain import (
    Character,
    Scene,
    SourceSpan,
    StoryStructure,
    TimeOfDay,
    make_character_id,
    make_scene_id,
)


def _require_non_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("value must be non-blank")
    return value


RawNonBlankStr = Annotated[str, AfterValidator(_require_non_blank)]
RawConfidence = Annotated[float, Field(ge=0.0, le=1.0)]
RawTimeOfDay = Literal["DAWN", "DAY", "DUSK", "NIGHT", "UNKNOWN"]
RawUnresolvedKind = Literal["ALIAS_CONFLICT", "ENTITY_UNSURE"]


class _RawStructureModel(BaseModel):
    """Strict base for B-owned raw structure output."""

    model_config = ConfigDict(extra="forbid", strict=True)


class RawUnresolved(_RawStructureModel):
    kind: RawUnresolvedKind
    mention: RawNonBlankStr
    candidates: list[RawNonBlankStr] = Field(default_factory=list)
    span_ids: list[RawNonBlankStr] = Field(min_length=1)
    reason: RawNonBlankStr

    @model_validator(mode="after")
    def validate_alias_conflict_candidates(self) -> RawUnresolved:
        if self.kind == "ALIAS_CONFLICT" and len(self.candidates) < 2:
            raise ValueError("ALIAS_CONFLICT requires at least two candidates")
        return self


class RawCharacter(_RawStructureModel):
    mention: RawNonBlankStr
    aliases: list[RawNonBlankStr] = Field(default_factory=list)
    role_type: str | None = None
    traits: list[str] = Field(default_factory=list)
    confidence: RawConfidence
    evidence_span_ids: list[RawNonBlankStr] = Field(min_length=1)


class RawScene(_RawStructureModel):
    start_span_id: RawNonBlankStr
    end_span_id: RawNonBlankStr
    location: str | None = None
    time_of_day: RawTimeOfDay | None = None
    summary: str
    beats: list[str] = Field(default_factory=list)
    boundary_reason: str | None = None
    cast_mentions: list[RawNonBlankStr] = Field(default_factory=list)
    confidence: RawConfidence
    evidence_span_ids: list[RawNonBlankStr] = Field(min_length=1)


class RawStoryStructure(_RawStructureModel):
    schema_version: Literal["0.1"] = "0.1"
    characters: list[RawCharacter]
    scenes: list[RawScene]
    unresolved: list[RawUnresolved] = Field(default_factory=list)


class StructureCoreNormalizationResult(BaseModel):
    """Canonical structure core plus existing raw review facts."""

    model_config = ConfigDict(extra="forbid")

    structure: StoryStructure
    unresolved: list[RawUnresolved] = Field(default_factory=list)
    pending_review_ids: list[str] = Field(default_factory=list)


def _normalize_ws(value: str, *, context: str) -> str:
    normalized = " ".join(value.split())
    if not normalized:
        raise ValueError(f"{context} must be non-blank")
    return normalized


def _require_context_id(value: str, *, name: str) -> str:
    if not value or not value.strip():
        raise ValueError(f"{name} must be non-empty")
    if value != value.strip():
        raise ValueError(f"{name} must not contain leading or trailing whitespace")
    return value


def _index_source_spans(source_spans: Sequence[SourceSpan]) -> dict[str, int]:
    if not source_spans:
        raise ValueError("source_spans must not be empty")

    span_indexes: dict[str, int] = {}
    document_ids: set[str] = set()
    positions: list[tuple[int, int]] = []
    for index, span in enumerate(source_spans):
        if span.id in span_indexes:
            raise ValueError(f"duplicate SourceSpan id: {span.id}")
        span_indexes[span.id] = index
        document_ids.add(span.document_id)
        positions.append((span.chapter_index, span.paragraph_index))

    if len(document_ids) != 1:
        raise ValueError("source_spans must belong to exactly one document")
    if positions != sorted(positions) or len(set(positions)) != len(positions):
        raise ValueError("source_spans must be unique and ordered by source position")
    return span_indexes


def _require_known_spans(
    references: Sequence[str],
    *,
    span_indexes: dict[str, int],
    context: str,
) -> None:
    for reference in references:
        if reference not in span_indexes:
            raise ValueError(f"{context} references unknown SourceSpan: {reference}")


def _validate_raw_references(
    raw: RawStoryStructure,
    *,
    span_indexes: dict[str, int],
) -> None:
    for index, character in enumerate(raw.characters):
        _require_known_spans(
            character.evidence_span_ids,
            span_indexes=span_indexes,
            context=f"characters[{index}].evidence_span_ids",
        )

    for index, scene in enumerate(raw.scenes):
        _require_known_spans(
            [scene.start_span_id, scene.end_span_id],
            span_indexes=span_indexes,
            context=f"scenes[{index}].boundary",
        )
        _require_known_spans(
            scene.evidence_span_ids,
            span_indexes=span_indexes,
            context=f"scenes[{index}].evidence_span_ids",
        )
        start = span_indexes[scene.start_span_id]
        end = span_indexes[scene.end_span_id]
        if start > end:
            raise ValueError(f"scenes[{index}] start_span_id must not follow end_span_id")
        outside = [
            span_id
            for span_id in scene.evidence_span_ids
            if not start <= span_indexes[span_id] <= end
        ]
        if outside:
            raise ValueError(
                f"scenes[{index}].evidence_span_ids fall outside the scene boundary: {outside}"
            )

    for index, unresolved in enumerate(raw.unresolved):
        _require_known_spans(
            unresolved.span_ids,
            span_indexes=span_indexes,
            context=f"unresolved[{index}].span_ids",
        )


def _ordered_scene_records(
    raw: RawStoryStructure,
    *,
    span_indexes: dict[str, int],
    source_span_count: int,
) -> list[tuple[int, RawScene, int, int]]:
    records = [
        (
            raw_index,
            scene,
            span_indexes[scene.start_span_id],
            span_indexes[scene.end_span_id],
        )
        for raw_index, scene in enumerate(raw.scenes)
    ]
    records.sort(key=lambda item: (item[2], item[0]))

    expected_start = 0
    for raw_index, _scene, start, end in records:
        if start != expected_start:
            relation = "overlaps" if start < expected_start else "leaves a gap before"
            raise ValueError(f"scenes[{raw_index}] {relation} SourceSpan index {expected_start}")
        expected_start = end + 1
    if expected_start != source_span_count:
        raise ValueError("scene boundaries must cover every provided SourceSpan exactly once")
    return records


def _analyze_alias_ownership(
    raw: RawStoryStructure,
    *,
    span_indexes: dict[str, int],
) -> tuple[
    dict[int, str],
    dict[int, list[str]],
    dict[str, set[int]],
    set[str],
    set[int],
    list[RawUnresolved],
]:
    canonical_names: dict[int, str] = {}
    aliases_by_character: dict[int, list[str]] = {}
    semantic_owners: dict[str, set[int]] = defaultdict(set)
    alias_keys: set[str] = set()
    mention_owners: dict[str, set[int]] = defaultdict(set)

    for raw_index, character in enumerate(raw.characters):
        canonical_name = _normalize_ws(
            character.mention,
            context=f"characters[{raw_index}].mention",
        )
        canonical_names[raw_index] = canonical_name
        mention_owners[canonical_name].add(raw_index)
        semantic_owners[canonical_name].add(raw_index)

        normalized_aliases: list[str] = []
        seen_aliases: set[str] = set()
        for alias_index, alias in enumerate(character.aliases):
            normalized = _normalize_ws(
                alias,
                context=f"characters[{raw_index}].aliases[{alias_index}]",
            )
            if normalized not in seen_aliases:
                normalized_aliases.append(normalized)
                seen_aliases.add(normalized)
            alias_keys.add(normalized)
            semantic_owners[normalized].add(raw_index)
        aliases_by_character[raw_index] = normalized_aliases

    duplicate_mentions = {
        mention: owners for mention, owners in mention_owners.items() if len(owners) > 1
    }
    if duplicate_mentions:
        mention = min(duplicate_mentions)
        raise ValueError(f"multiple RawCharacters use the same normalized mention: {mention!r}")

    explicit_conflicts: set[str] = set()
    conflict_owner_indexes: set[int] = set()
    for unresolved_index, unresolved in enumerate(raw.unresolved):
        if unresolved.kind != "ALIAS_CONFLICT":
            continue
        alias = _normalize_ws(
            unresolved.mention,
            context=f"unresolved[{unresolved_index}].mention",
        )
        explicit_conflicts.add(alias)
        owners = set(semantic_owners.get(alias, set()))
        for candidate_index, candidate in enumerate(unresolved.candidates):
            candidate_key = _normalize_ws(
                candidate,
                context=f"unresolved[{unresolved_index}].candidates[{candidate_index}]",
            )
            candidate_owners = semantic_owners.get(candidate_key, set())
            if len(candidate_owners) != 1:
                raise ValueError(
                    f"unresolved[{unresolved_index}].candidates[{candidate_index}] must "
                    "identify exactly one RawCharacter"
                )
            owners.update(candidate_owners)
        if len(owners) < 2:
            raise ValueError(
                f"unresolved[{unresolved_index}] ALIAS_CONFLICT must identify two entities"
            )
        conflict_owner_indexes.update(owners)

    multi_owner_aliases = {
        alias for alias in alias_keys if len(semantic_owners[alias]) > 1
    }
    conflict_aliases = explicit_conflicts | multi_owner_aliases
    for alias in conflict_aliases:
        conflict_owner_indexes.update(semantic_owners.get(alias, set()))

    unresolved_result = [
        RawUnresolved(
            kind=item.kind,
            mention=_normalize_ws(
                item.mention,
                context=f"unresolved[{index}].mention",
            ),
            candidates=[
                _normalize_ws(
                    candidate,
                    context=f"unresolved[{index}].candidates[{candidate_index}]",
                )
                for candidate_index, candidate in enumerate(item.candidates)
            ],
            span_ids=list(item.span_ids),
            reason=item.reason,
        )
        for index, item in enumerate(raw.unresolved)
    ]
    for alias in sorted(
        multi_owner_aliases - explicit_conflicts,
        key=lambda value: (min(semantic_owners[value]), value),
    ):
        owners = sorted(semantic_owners[alias])
        evidence = sorted(
            {
                span_id
                for owner in owners
                for span_id in raw.characters[owner].evidence_span_ids
            },
            key=span_indexes.__getitem__,
        )
        unresolved_result.append(
            RawUnresolved(
                kind="ALIAS_CONFLICT",
                mention=alias,
                candidates=[canonical_names[owner] for owner in owners],
                span_ids=evidence,
                reason="normalized-whitespace alias belongs to multiple RawCharacters",
            )
        )

    return (
        canonical_names,
        aliases_by_character,
        semantic_owners,
        conflict_aliases,
        conflict_owner_indexes,
        unresolved_result,
    )


def _materialize_characters(
    raw: RawStoryStructure,
    *,
    project_id: str,
    canonical_names: dict[int, str],
    aliases_by_character: dict[int, list[str]],
    conflict_aliases: set[str],
) -> tuple[list[Character], dict[int, str]]:
    characters: list[Character] = []
    character_ids: dict[int, str] = {}
    for raw_index, candidate in enumerate(raw.characters):
        character_id = make_character_id(project_id, raw_index + 1)
        character_ids[raw_index] = character_id
        canonical_name = canonical_names[raw_index]
        aliases = [
            alias
            for alias in aliases_by_character[raw_index]
            if alias not in conflict_aliases
        ]
        characters.append(
            Character(
                id=character_id,
                canonical_name=canonical_name,
                aliases=aliases,
                role_type=candidate.role_type,
                traits=list(candidate.traits),
            )
        )
    return characters, character_ids


def _canonical_character_lookup(characters: Sequence[Character]) -> dict[str, list[str]]:
    lookup: dict[str, list[str]] = defaultdict(list)
    for character in characters:
        for value in [character.canonical_name, *character.aliases]:
            normalized = _normalize_ws(value, context=f"character {character.id} semantic ref")
            if character.id not in lookup[normalized]:
                lookup[normalized].append(character.id)
    return lookup


def _materialize_scenes(
    scene_records: Sequence[tuple[int, RawScene, int, int]],
    *,
    source_spans: Sequence[SourceSpan],
    project_id: str,
    chapter_id: str,
    character_lookup: dict[str, list[str]],
    conflict_aliases: set[str],
) -> tuple[list[Scene], set[int], list[RawUnresolved]]:
    scenes: list[Scene] = []
    review_scene_ordinals: set[int] = set()
    unresolved_cast: list[RawUnresolved] = []
    for scene_ordinal, (raw_index, candidate, start, end) in enumerate(
        scene_records,
        start=1,
    ):
        cast_ids: list[str] = []
        seen_cast_ids: set[str] = set()
        seen_cast_references: set[str] = set()
        for cast_index, cast_mention in enumerate(candidate.cast_mentions):
            reference = _normalize_ws(
                cast_mention,
                context=f"scenes[{raw_index}].cast_mentions[{cast_index}]",
            )
            if reference in seen_cast_references:
                continue
            seen_cast_references.add(reference)
            if reference in conflict_aliases:
                review_scene_ordinals.add(scene_ordinal)
                continue
            matches = character_lookup.get(reference, [])
            if not matches:
                unresolved_cast.append(
                    RawUnresolved(
                        kind="ENTITY_UNSURE",
                        mention=reference,
                        candidates=[],
                        span_ids=list(candidate.evidence_span_ids),
                        reason=(
                            "scene cast mention does not match any canonical Character"
                        ),
                    )
                )
                review_scene_ordinals.add(scene_ordinal)
                continue
            if len(matches) > 1:
                raise ValueError(
                    f"scenes[{raw_index}].cast_mentions[{cast_index}] is ambiguous: "
                    f"{cast_mention!r}"
                )
            character_id = matches[0]
            if character_id not in seen_cast_ids:
                cast_ids.append(character_id)
                seen_cast_ids.add(character_id)

        scene_id = make_scene_id(project_id, scene_ordinal)
        scenes.append(
            Scene(
                id=scene_id,
                chapter_id=chapter_id,
                source_span_ids=[span.id for span in source_spans[start : end + 1]],
                location=candidate.location,
                time_of_day=(
                    TimeOfDay(candidate.time_of_day)
                    if candidate.time_of_day is not None
                    else None
                ),
                cast_ids=cast_ids,
                summary=candidate.summary,
                beats=list(candidate.beats),
                boundary_reason=candidate.boundary_reason,
                confidence=candidate.confidence,
            )
        )
        if candidate.confidence < 0.70:
            review_scene_ordinals.add(scene_ordinal)
    return scenes, review_scene_ordinals, unresolved_cast


def normalize_structure_core(
    raw: RawStoryStructure,
    source_spans: Sequence[SourceSpan],
    *,
    project_id: str,
    chapter_id: str,
) -> StructureCoreNormalizationResult:
    """Validate and materialize the deterministic A5.1a canonical structure core."""

    if not isinstance(raw, RawStoryStructure):
        raise TypeError("raw must be a RawStoryStructure")
    project_id = _require_context_id(project_id, name="project_id")
    chapter_id = _require_context_id(chapter_id, name="chapter_id")
    span_indexes = _index_source_spans(source_spans)
    _validate_raw_references(raw, span_indexes=span_indexes)
    scene_records = _ordered_scene_records(
        raw,
        span_indexes=span_indexes,
        source_span_count=len(source_spans),
    )
    (
        canonical_names,
        aliases_by_character,
        _semantic_owners,
        conflict_aliases,
        conflict_owner_indexes,
        unresolved,
    ) = _analyze_alias_ownership(raw, span_indexes=span_indexes)
    characters, character_ids = _materialize_characters(
        raw,
        project_id=project_id,
        canonical_names=canonical_names,
        aliases_by_character=aliases_by_character,
        conflict_aliases=conflict_aliases,
    )
    scenes, review_scene_ordinals, unresolved_cast = _materialize_scenes(
        scene_records,
        source_spans=source_spans,
        project_id=project_id,
        chapter_id=chapter_id,
        character_lookup=_canonical_character_lookup(characters),
        conflict_aliases=conflict_aliases,
    )

    pending_character_indexes = {
        raw_index
        for raw_index, character in enumerate(raw.characters)
        if character.confidence < 0.70
    } | conflict_owner_indexes
    pending_review_ids = [
        character_ids[raw_index]
        for raw_index in range(len(raw.characters))
        if raw_index in pending_character_indexes
    ]
    pending_review_ids.extend(
        make_scene_id(project_id, scene_ordinal)
        for scene_ordinal in sorted(review_scene_ordinals)
    )

    structure = StoryStructure(
        characters=characters,
        scenes=scenes,
        dialogues=[],
        schema_version="0.1",
    )
    return StructureCoreNormalizationResult(
        structure=structure,
        unresolved=[*unresolved, *unresolved_cast],
        pending_review_ids=pending_review_ids,
    )

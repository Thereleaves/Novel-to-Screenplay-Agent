"""A5.1a structure-core normalization against the merged B Golden fixture."""

from __future__ import annotations

from packages.agent import (
    RawCharacter,
    RawScene,
    RawStoryStructure,
    RawUnresolved,
    normalize_structure_core,
)
from packages.domain import Character, SourceSpan, StoryStructure
from scripts.vs0_fixture import load_golden_inputs

PROJECT_ID = "proj_golden"
CHAPTER_ID = "chapter:proj_golden:0001"
CONFLICT_ALIAS = "老板娘"
CONFLICT_CHARACTER_IDS = {"char:proj_golden:0003", "char:proj_golden:0004"}


def _first_character_evidence(
    character: Character,
    structure: StoryStructure,
    spans: list[SourceSpan],
) -> str:
    semantic_names = [character.canonical_name, *character.aliases]
    for span in spans:
        if any(name in span.normalized_text for name in semantic_names):
            return span.id
    for scene in structure.scenes:
        if character.id in scene.cast_ids:
            return scene.source_span_ids[0]
    raise AssertionError(f"Golden character has no fixture evidence: {character.id}")


def _raw_structure_from_merged_golden(
    structure: StoryStructure,
    spans: list[SourceSpan],
) -> RawStoryStructure:
    """Mechanically project the existing Golden core to B's strict raw contract."""

    name_by_id = {
        character.id: character.canonical_name for character in structure.characters
    }
    raw_characters: list[RawCharacter] = []
    for character in structure.characters:
        aliases = list(character.aliases)
        if character.id in CONFLICT_CHARACTER_IDS:
            aliases.append(CONFLICT_ALIAS)
        raw_characters.append(
            RawCharacter(
                mention=character.canonical_name,
                aliases=aliases,
                role_type=character.role_type,
                traits=list(character.traits),
                confidence=1.0,
                evidence_span_ids=[
                    _first_character_evidence(character, structure, spans)
                ],
            )
        )

    raw_scenes = [
        RawScene(
            start_span_id=scene.source_span_ids[0],
            end_span_id=scene.source_span_ids[-1],
            location=scene.location,
            time_of_day=(
                scene.time_of_day.value if scene.time_of_day is not None else None
            ),
            summary=scene.summary,
            beats=list(scene.beats),
            boundary_reason=scene.boundary_reason,
            cast_mentions=[name_by_id[character_id] for character_id in scene.cast_ids],
            confidence=scene.confidence,
            evidence_span_ids=[scene.source_span_ids[0]],
        )
        for scene in structure.scenes
    ]
    return RawStoryStructure(
        characters=raw_characters,
        scenes=raw_scenes,
        unresolved=[
            RawUnresolved(
                kind="ALIAS_CONFLICT",
                mention=CONFLICT_ALIAS,
                candidates=["桐原弥生子", "烤乌贼饼摊老板娘"],
                span_ids=[spans[6].id, spans[189].id],
                reason="same normalized alias refers to two chapter-wide entities",
            )
        ],
    )


def _core_reference_errors(structure: StoryStructure, spans: list[SourceSpan]) -> list[str]:
    span_ids = {span.id for span in spans}
    character_ids = {character.id for character in structure.characters}
    errors: list[str] = []
    for scene in structure.scenes:
        errors.extend(
            f"missing span {span_id}"
            for span_id in scene.source_span_ids
            if span_id not in span_ids
        )
        errors.extend(
            f"missing cast {character_id}"
            for character_id in scene.cast_ids
            if character_id not in character_ids
        )
    return errors


def test_a5_1a_normalizes_merged_golden_structure_core_without_semantic_drift() -> None:
    inputs = load_golden_inputs()
    spans = inputs.document.spans
    raw = _raw_structure_from_merged_golden(inputs.structure, spans)
    before = raw.model_dump(mode="json")

    result = normalize_structure_core(
        raw,
        spans,
        project_id=PROJECT_ID,
        chapter_id=CHAPTER_ID,
    )

    assert len(result.structure.characters) == 12
    assert len(result.structure.scenes) == 4
    assert result.structure.dialogues == []
    assert result.structure.characters == inputs.structure.characters
    assert result.structure.scenes == inputs.structure.scenes
    assert [character.id for character in result.structure.characters] == [
        character.id for character in inputs.structure.characters
    ]
    assert [scene.id for scene in result.structure.scenes] == [
        scene.id for scene in inputs.structure.scenes
    ]
    assert [scene.cast_ids for scene in result.structure.scenes] == [
        scene.cast_ids for scene in inputs.structure.scenes
    ]
    assert [
        character.id
        for character in result.structure.characters
        if CONFLICT_ALIAS in character.aliases
    ] == []
    assert result.pending_review_ids == [
        "char:proj_golden:0003",
        "char:proj_golden:0004",
    ]
    assert _core_reference_errors(result.structure, spans) == []
    assert raw.model_dump(mode="json") == before

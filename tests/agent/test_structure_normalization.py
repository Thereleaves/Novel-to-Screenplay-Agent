from __future__ import annotations

from copy import deepcopy

import pytest
from pydantic import ValidationError

from packages.agent import (
    RawCharacter,
    RawScene,
    RawStoryStructure,
    RawUnresolved,
    normalize_structure_core,
)
from packages.domain import SourceSpan

PROJECT_ID = "proj_test"
CHAPTER_ID = "chapter:proj_test:0001"


def _span(index: int, *, document_id: str = "doc_test") -> SourceSpan:
    return SourceSpan(
        id=f"src:{document_id}:0:{index}",
        document_id=document_id,
        chapter_index=0,
        paragraph_index=index,
        original_text=f"paragraph {index}",
        normalized_text=f"paragraph {index}",
    )


def _character(
    mention: str,
    *,
    aliases: list[str] | None = None,
    confidence: float = 0.90,
    evidence_span_ids: list[str] | None = None,
) -> RawCharacter:
    return RawCharacter(
        mention=mention,
        aliases=aliases or [],
        role_type="test role",
        traits=["test trait"],
        confidence=confidence,
        evidence_span_ids=evidence_span_ids or [_span(0).id],
    )


def _scene(
    start: int,
    end: int,
    *,
    cast_mentions: list[str] | None = None,
    confidence: float = 0.90,
    evidence_span_ids: list[str] | None = None,
) -> RawScene:
    return RawScene(
        start_span_id=_span(start).id,
        end_span_id=_span(end).id,
        location=f"location {start}",
        time_of_day="DAY",
        summary=f"scene {start}-{end}",
        beats=["beat"],
        boundary_reason="test boundary",
        cast_mentions=cast_mentions or [],
        confidence=confidence,
        evidence_span_ids=evidence_span_ids or [_span(start).id],
    )


def _raw(
    *,
    characters: list[RawCharacter] | None = None,
    scenes: list[RawScene] | None = None,
    unresolved: list[RawUnresolved] | None = None,
) -> RawStoryStructure:
    return RawStoryStructure(
        characters=characters or [],
        scenes=scenes or [_scene(0, 0)],
        unresolved=unresolved or [],
    )


def _normalize(raw: RawStoryStructure, spans: list[SourceSpan] | None = None):
    return normalize_structure_core(
        raw,
        spans or [_span(0)],
        project_id=PROJECT_ID,
        chapter_id=CHAPTER_ID,
    )


def _alias_owners(result, alias: str) -> list[str]:
    return [
        character.id
        for character in result.structure.characters
        if alias in character.aliases
    ]


def test_minimal_structure_is_deterministic_strips_raw_metadata_and_keeps_input() -> None:
    raw = _raw(
        characters=[_character(" Alice ", aliases=[" Al "])],
        scenes=[_scene(0, 0, cast_mentions=[" Alice ", "Al", "Alice"])],
    )
    before = deepcopy(raw.model_dump(mode="json"))

    first = _normalize(raw)
    second = _normalize(raw)

    assert first == second
    assert raw.model_dump(mode="json") == before
    assert first.structure.schema_version == "0.1"
    assert first.structure.dialogues == []
    assert first.structure.characters[0].model_dump() == {
        "id": "char:proj_test:0001",
        "canonical_name": "Alice",
        "aliases": ["Al"],
        "role_type": "test role",
        "traits": ["test trait"],
    }
    character_fields = type(first.structure.characters[0]).model_fields
    assert "confidence" not in character_fields
    assert "evidence_span_ids" not in character_fields
    assert first.structure.scenes[0].id == "scene:proj_test:0001"
    assert first.structure.scenes[0].cast_ids == ["char:proj_test:0001"]
    assert first.pending_review_ids == []


def test_multiple_characters_and_source_ordered_scenes_receive_canonical_ids() -> None:
    spans = [_span(index) for index in range(4)]
    raw = _raw(
        characters=[
            _character("Alice", aliases=["Al"]),
            _character("Bob", aliases=["B"]),
        ],
        scenes=[
            _scene(2, 3, cast_mentions=["B"]),
            _scene(0, 1, cast_mentions=["Al", "Alice"]),
        ],
    )

    result = _normalize(raw, spans)

    assert [item.id for item in result.structure.characters] == [
        "char:proj_test:0001",
        "char:proj_test:0002",
    ]
    assert [item.id for item in result.structure.scenes] == [
        "scene:proj_test:0001",
        "scene:proj_test:0002",
    ]
    assert [item.source_span_ids for item in result.structure.scenes] == [
        [_span(0).id, _span(1).id],
        [_span(2).id, _span(3).id],
    ]
    assert [item.cast_ids for item in result.structure.scenes] == [
        ["char:proj_test:0001"],
        ["char:proj_test:0002"],
    ]


def test_raw_models_reject_model_generated_ids_and_type_coercion() -> None:
    payload = _character("Alice").model_dump()
    payload["id"] = "char:model:9999"
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        RawCharacter.model_validate(payload)

    payload = _scene(0, 0).model_dump()
    payload["id"] = "scene:model:9999"
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        RawScene.model_validate(payload)

    payload = _character("Alice").model_dump()
    payload["mention"] = 123
    with pytest.raises(ValidationError, match="valid string"):
        RawCharacter.model_validate(payload)


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        (
            _raw(characters=[_character("Alice", evidence_span_ids=["src:doc_test:0:9"])]),
            "characters\\[0\\].evidence_span_ids references unknown SourceSpan",
        ),
        (
            _raw(scenes=[_scene(0, 0, evidence_span_ids=["src:doc_test:0:9"])]),
            "scenes\\[0\\].evidence_span_ids references unknown SourceSpan",
        ),
        (
            _raw(
                unresolved=[
                    RawUnresolved(
                        kind="ENTITY_UNSURE",
                        mention="someone",
                        candidates=[],
                        span_ids=["src:doc_test:0:9"],
                        reason="unknown",
                    )
                ]
            ),
            "unresolved\\[0\\].span_ids references unknown SourceSpan",
        ),
    ],
)
def test_unknown_source_span_is_a_hard_failure(raw: RawStoryStructure, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        _normalize(raw)


@pytest.mark.parametrize(
    ("scenes", "message"),
    [
        ([_scene(0, 0), _scene(2, 2)], "leaves a gap"),
        ([_scene(0, 1), _scene(1, 2)], "overlaps"),
        ([_scene(0, 1)], "cover every provided SourceSpan exactly once"),
    ],
)
def test_scene_boundaries_must_be_gapless_nonoverlapping_full_coverage(
    scenes: list[RawScene],
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        _normalize(_raw(scenes=scenes), [_span(0), _span(1), _span(2)])


def test_unknown_cast_is_dropped_with_explicit_diagnostic_and_review() -> None:
    raw = _raw(
        characters=[_character("Alice")],
        scenes=[_scene(0, 0, cast_mentions=["Missing", " Missing "])],
    )

    result = _normalize(raw)

    assert result.structure.scenes[0].cast_ids == []
    assert [item.model_dump() for item in result.unresolved] == [
        {
            "kind": "ENTITY_UNSURE",
            "mention": "Missing",
            "candidates": [],
            "span_ids": [_span(0).id],
            "reason": "scene cast mention does not match any canonical Character",
        }
    ]
    assert result.pending_review_ids == ["scene:proj_test:0001"]


def test_low_confidence_characters_and_scenes_become_pending_review_ids() -> None:
    result = _normalize(
        _raw(
            characters=[
                _character("Alice", confidence=0.69),
                _character("Bob", confidence=0.70),
            ],
            scenes=[_scene(0, 0, confidence=0.69)],
        )
    )

    assert result.pending_review_ids == [
        "char:proj_test:0001",
        "scene:proj_test:0001",
    ]


@pytest.mark.parametrize("second_alias", ["老板娘", " 老板娘 "])
def test_multi_owner_alias_is_filtered_and_preserved_as_conflict(
    second_alias: str,
) -> None:
    raw = _raw(
        characters=[
            _character("桐原弥生子", aliases=["老板娘"]),
            _character("烤乌贼饼摊老板娘", aliases=[second_alias]),
        ],
        scenes=[_scene(0, 0, cast_mentions=["老板娘"])],
    )

    first = _normalize(raw)
    second = _normalize(raw)

    assert first == second
    assert _alias_owners(first, "老板娘") == []
    assert [item.kind for item in first.unresolved] == ["ALIAS_CONFLICT"]
    assert first.unresolved[0].mention == "老板娘"
    assert first.unresolved[0].candidates == ["桐原弥生子", "烤乌贼饼摊老板娘"]
    assert first.structure.scenes[0].cast_ids == []
    assert first.pending_review_ids == [
        "char:proj_test:0001",
        "char:proj_test:0002",
        "scene:proj_test:0001",
    ]


def test_unique_alias_is_retained_and_resolves_cast() -> None:
    result = _normalize(
        _raw(
            characters=[_character("王先生", aliases=[" 老王 ", "老王"])],
            scenes=[_scene(0, 0, cast_mentions=["老王"])],
        )
    )

    assert result.structure.characters[0].aliases == ["老王"]
    assert result.structure.scenes[0].cast_ids == ["char:proj_test:0001"]
    assert result.unresolved == []


def test_same_entity_name_and_alias_cannot_be_conflict_candidates() -> None:
    raw = _raw(characters=[_character("老陈", aliases=["陈岳"])],
        unresolved=[RawUnresolved(kind="ALIAS_CONFLICT", mention="老陈",
            candidates=["老陈", "陈岳"], span_ids=[_span(0).id],
            reason="Cannot confirm cross-chapter identity")])
    with pytest.raises(ValueError, match="ALIAS_CONFLICT must identify two entities"):
        _normalize(raw)


def test_cross_chapter_identity_uncertainty_stays_explicit_without_fake_entity() -> None:
    raw = _raw(characters=[_character("老陈")],
        scenes=[_scene(0, 0, cast_mentions=["老陈"])],
        unresolved=[RawUnresolved(kind="ENTITY_UNSURE", mention="老陈", candidates=[],
            span_ids=[_span(0).id], reason="Cannot confirm relation to earlier 陈岳")])
    result = _normalize(raw)
    assert len(result.structure.characters) == 1
    assert result.structure.characters[0].aliases == []
    assert result.unresolved[0].kind == "ENTITY_UNSURE"
    assert result.unresolved[0].candidates == []


def test_explicit_global_conflict_overrides_local_single_owner_grouping() -> None:
    raw = _raw(
        characters=[
            _character("桐原弥生子", aliases=[" 老板娘 "]),
            _character("烤乌贼饼摊老板娘"),
        ],
        unresolved=[
            RawUnresolved(
                kind="ALIAS_CONFLICT",
                mention=" 老板娘 ",
                candidates=["桐原弥生子", "烤乌贼饼摊老板娘"],
                span_ids=[_span(0).id],
                reason="same local mention has two chapter-wide candidates",
            )
        ],
    )

    result = _normalize(raw)

    assert _alias_owners(result, "老板娘") == []
    assert result.unresolved[0].mention == "老板娘"
    assert result.pending_review_ids == [
        "char:proj_test:0001",
        "char:proj_test:0002",
    ]


def test_duplicate_source_spans_and_cross_document_inputs_fail() -> None:
    raw = _raw()
    with pytest.raises(ValueError, match="duplicate SourceSpan id"):
        _normalize(raw, [_span(0), _span(0)])

    with pytest.raises(ValueError, match="exactly one document"):
        _normalize(raw, [_span(0), _span(1, document_id="other")])

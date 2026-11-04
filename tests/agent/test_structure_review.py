from copy import deepcopy

import pytest

from packages.agent.structure_review import StructureReviewSnapshot, resolve_alias_conflict


def snapshot():
    return StructureReviewSnapshot.model_validate({
        "project_id": "p", "chapter_id": "chapter:p:0001",
        "source_spans": [{"id": "src:d:0:0", "document_id": "d", "chapter_index": 0,
                          "paragraph_index": 0, "original_text": "掌柜来了。",
                          "normalized_text": "掌柜来了。"}],
        "raw": {
            "characters": [
                {"mention": name, "aliases": ["掌柜"] if i < 2 else [],
                 "confidence": 0.9, "evidence_span_ids": ["src:d:0:0"]}
                for i, name in enumerate(["林澈", "苏晚", "路人"])
            ],
            "scenes": [{"start_span_id": "src:d:0:0", "end_span_id": "src:d:0:0", "summary": "相遇",
                        "cast_mentions": ["掌柜"], "confidence": 0.9,
                        "evidence_span_ids": ["src:d:0:0"]}],
        },
    })


def resolve(current, **kwargs):
    args = {"expected_fingerprint": current.fingerprint(), "alias": "掌柜",
            "target_character_id": current.normalized().structure.characters[1].id}
    args.update(kwargs)
    return resolve_alias_conflict(current, **args)


def test_alias_decision_restores_cast_without_new_ids_or_mutating_input():
    before = snapshot()
    payload = deepcopy(before.model_dump())
    old = before.normalized()
    assert old.structure.scenes[0].cast_ids == []
    assert len(old.pending_review_ids) == 3
    after = resolve(before)
    result = after.normalized()
    assert before.model_dump() == payload
    assert after.version == 2
    assert after.fingerprint() != before.fingerprint()
    assert result.pending_review_ids == []
    assert result.structure.scenes[0].cast_ids == [old.structure.characters[1].id]
    assert [c.id for c in result.structure.characters] == [c.id for c in old.structure.characters]
    assert result.structure.scenes[0].source_span_ids == ["src:d:0:0"]
    assert after.raw.characters[0].aliases == []
    assert after.raw.characters[1].aliases == ["掌柜"]
    assert StructureReviewSnapshot.model_validate_json(after.model_dump_json()) == after


@pytest.mark.parametrize("remaining", ["low_character", "low_scene", "other_alias"])
def test_one_decision_does_not_clear_unrelated_review(remaining):
    before = snapshot()
    if remaining == "low_character":
        before.raw.characters[0].confidence = 0.4
    elif remaining == "low_scene":
        before.raw.scenes[0].confidence = 0.4
    else:
        before.raw.characters[0].aliases.append("老板")
        before.raw.characters[1].aliases.append("老板")
    after = resolve(before)
    assert after.normalized().pending_review_ids
    assert [c.confidence for c in after.raw.characters] == [c.confidence for c in before.raw.characters]
    assert after.raw.scenes == before.raw.scenes


@pytest.mark.parametrize("kwargs", [
    {"expected_fingerprint": "stale"}, {"alias": "不存在"}, {"alias": " "},
    {"target_character_id": "foreign"}, {"target_character_id": "char:p:0003"},
])
def test_invalid_decision_fails_without_changes(kwargs):
    before = snapshot()
    original = before.model_dump_json()
    with pytest.raises(ValueError):
        resolve(before, **kwargs)
    assert before.model_dump_json() == original


def test_old_decision_cannot_reapply_to_new_version():
    before = snapshot()
    after = resolve(before)
    with pytest.raises(ValueError, match="stale"):
        resolve(after, expected_fingerprint=before.fingerprint())


def test_canonical_name_collision_not_silently_renamed():
    before = snapshot()
    before.raw.characters[0].mention = "掌柜"
    with pytest.raises(ValueError, match="canonical-name"):
        resolve(before)


def test_explicit_conflict_candidates_can_use_unique_existing_aliases():
    before = snapshot()
    before.raw.characters[0].aliases.append("小林")
    before.raw.characters[1].aliases.append("小苏")
    payload = before.model_dump(mode="json")
    payload["raw"]["unresolved"] = [{"kind": "ALIAS_CONFLICT", "mention": "掌柜",
        "candidates": ["小林", "小苏"], "span_ids": ["src:d:0:0"], "reason": "待确认"}]
    after = resolve(StructureReviewSnapshot.model_validate(payload))
    assert after.normalized().pending_review_ids == []
    assert after.raw.unresolved == []

"""Regression guards for B-owned Prompt, Golden, and annotation contracts."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from packages.domain import ReviewStatus, SpeakerType
from scripts.vs0_fixture import load_golden_inputs

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
ANNOTATIONS_PATH = REPOSITORY_ROOT / "notes" / "eval" / "annotated_snippets_v0.1.json"
STRUCTURE_PROMPT_PATH = REPOSITORY_ROOT / "notes" / "prompts" / "structure_extract_v0.1.md"
DIALOGUE_PROMPT_PATH = REPOSITORY_ROOT / "notes" / "prompts" / "dialogue_attribute_v0.1.md"


def _normalized_whitespace(value: str) -> str:
    return " ".join(value.split())


def _materialize_aliases_for_contract(
    raw_aliases_by_character: dict[str, list[str]],
    unresolved: list[dict[str, str]],
) -> tuple[dict[str, list[str]], set[str]]:
    """Executable test-only specification for the frozen alias filtering contract."""

    owners: dict[str, set[str]] = defaultdict(set)
    for character_id, aliases in raw_aliases_by_character.items():
        for alias in aliases:
            owners[_normalized_whitespace(alias)].add(character_id)

    conflict_aliases = {
        _normalized_whitespace(item["mention"])
        for item in unresolved
        if item["kind"] == "ALIAS_CONFLICT"
    }
    conflict_aliases.update(alias for alias, alias_owners in owners.items() if len(alias_owners) > 1)

    materialized = {
        character_id: [
            _normalized_whitespace(alias)
            for alias in aliases
            if _normalized_whitespace(alias) not in conflict_aliases
        ]
        for character_id, aliases in raw_aliases_by_character.items()
    }
    return materialized, conflict_aliases


def test_golden_character_speakers_belong_to_owning_scene_cast():
    structure = load_golden_inputs().structure
    scenes = {scene.id: scene for scene in structure.scenes}

    violations = [
        line.id
        for line in structure.dialogues
        if line.speaker_type is SpeakerType.CHARACTER
        and line.speaker_id not in scenes[line.scene_id].cast_ids
    ]

    assert violations == []


def test_golden_semantic_lookup_is_unique_across_characters():
    structure = load_golden_inputs().structure
    owners: dict[str, set[str]] = defaultdict(set)

    for character in structure.characters:
        for semantic_ref in [character.canonical_name, *character.aliases]:
            owners[_normalized_whitespace(semantic_ref)].add(character.id)

    collisions = {ref: ids for ref, ids in owners.items() if len(ids) > 1}
    assert collisions == {}


def test_raw_alias_conflict_is_filtered_from_every_canonical_character():
    raw_aliases = {
        "char:proj_golden:0003": ["弥生子", "老板娘"],
        "char:proj_golden:0004": ["老板娘", "中年妇人"],
    }
    unresolved = [{"kind": "ALIAS_CONFLICT", "mention": "老板娘"}]

    canonical_aliases, conflicts = _materialize_aliases_for_contract(raw_aliases, unresolved)

    assert any(
        item["kind"] == "ALIAS_CONFLICT"
        and _normalized_whitespace(item["mention"]) == "老板娘"
        for item in unresolved
    )
    assert "老板娘" in conflicts
    assert all("老板娘" not in aliases for aliases in canonical_aliases.values())


def test_normalized_whitespace_alias_collision_is_filtered():
    raw_aliases = {
        "char:proj_golden:0003": [" 老板娘 "],
        "char:proj_golden:0004": ["老板娘"],
    }

    canonical_aliases, conflicts = _materialize_aliases_for_contract(raw_aliases, [])

    assert conflicts == {"老板娘"}
    assert canonical_aliases == {
        "char:proj_golden:0003": [],
        "char:proj_golden:0004": [],
    }


def test_unresolved_alias_filtering_is_idempotent_and_preserves_canonical_ids():
    raw_aliases = {
        "char:proj_golden:0003": ["弥生子", "老板娘"],
        "char:proj_golden:0004": ["老板娘", "中年妇人"],
    }
    unresolved = [{"kind": "ALIAS_CONFLICT", "mention": "老板娘"}]

    first, first_conflicts = _materialize_aliases_for_contract(raw_aliases, unresolved)
    second, second_conflicts = _materialize_aliases_for_contract(first, unresolved)

    assert second == first
    assert second_conflicts == first_conflicts == {"老板娘"}
    assert list(second) == list(raw_aliases)


def test_annotations_follow_type_conditioned_null_speaker_policy():
    payload = json.loads(ANNOTATIONS_PATH.read_text(encoding="utf-8"))
    valid_speaker_types = {speaker_type.value for speaker_type in SpeakerType}
    valid_review_statuses = {review_status.value for review_status in ReviewStatus}

    for snippet in payload["snippets"]:
        character_names = {item["canonical_name"] for item in snippet["characters"]}
        for line in snippet["dialogues"]:
            speaker_type = line["speaker_type"]
            speaker = line["speaker"]
            review_status = line["review_status"]

            assert speaker_type in valid_speaker_types
            assert review_status in valid_review_statuses

            if speaker_type == SpeakerType.CHARACTER.value:
                assert speaker in character_names
            elif speaker_type == SpeakerType.UNKNOWN.value:
                assert speaker is None
                assert review_status == ReviewStatus.PENDING.value
            elif speaker_type in {
                SpeakerType.NARRATOR.value,
                SpeakerType.INNER_VOICE.value,
            }:
                assert speaker is None
                assert review_status == ReviewStatus.NOT_REQUIRED.value


def test_prompt_contract_maps_structure_and_dialogue_as_distinct_calls():
    structure_prompt = STRUCTURE_PROMPT_PATH.read_text(encoding="utf-8")
    dialogue_prompt = DIALOGUE_PROMPT_PATH.read_text(encoding="utf-8")

    assert "task = EXTRACT_STRUCTURE" in structure_prompt
    assert "每个 dialogue 调用分别记录" in structure_prompt
    assert "Task.ATTRIBUTE_DIALOGUE" in structure_prompt
    assert "它不是本次" in structure_prompt
    assert "也不是 future-only task" in structure_prompt
    assert "保留为 future fine-grained orchestration" not in structure_prompt
    assert "调用粒度 | **一次一个场景**" in dialogue_prompt


def test_dialogue_prompt_freezes_type_conditioned_null_policy():
    dialogue_prompt = DIALOGUE_PROMPT_PATH.read_text(encoding="utf-8")

    assert "`null` 本身不决定是否进入 Review" in dialogue_prompt
    assert "speaker_type == UNKNOWN" in dialogue_prompt
    assert "unresolved / PENDING Human Review" in dialogue_prompt
    assert "speaker_type == NARRATOR 或 INNER_VOICE" in dialogue_prompt
    assert "explicit non-character attribution / NOT_REQUIRED" in dialogue_prompt
    assert "speaker_id == null                → unresolved / PENDING Human Review" not in dialogue_prompt


def test_structure_prompt_closes_alias_conflict_normalization_contract():
    structure_prompt = STRUCTURE_PROMPT_PATH.read_text(encoding="utf-8")

    assert "ALIAS_CONFLICT filtering precedes canonical Character.aliases materialization" in (
        structure_prompt
    )
    assert "a MUST NOT appear in Character.aliases for any Character" in structure_prompt
    assert "a MUST remain unresolved/conflict evidence UNTIL RESOLVED" in structure_prompt
    assert '等价于 `" ".join(value.split())`' in structure_prompt
    assert "R2 只验证局部 mention clustering" in structure_prompt
    assert "R4 优先" in structure_prompt

    r2_rows = [line for line in structure_prompt.splitlines() if line.startswith("| R2 |")]
    assert len(r2_rows) == 1
    r2_cells = [cell.strip() for cell in r2_rows[0].strip("|").split("|")]
    assert r2_cells[1] == "Golden Chapter 烤乌贼饼摊局部上下文（段 6–20）"
    assert "不得据此直接固化全章 canonical alias ownership" in r2_rows[0]

    forbidden_full_chapter_binding = (
        "| R2 | Golden Chapter 全章 | `中年妇人 / 妇人 / 老板娘` 归并为同一 `RawCharacter` |"
    )
    forbidden_direct_materialization = (
        "`mention` → `canonical_name`；`aliases` 去重后写入 `Character.aliases`。"
    )
    assert forbidden_full_chapter_binding not in structure_prompt
    assert forbidden_direct_materialization not in structure_prompt

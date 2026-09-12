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
    assert "future-only task" in structure_prompt
    assert "调用粒度 | **一次一个场景**" in dialogue_prompt


def test_dialogue_prompt_freezes_type_conditioned_null_policy():
    dialogue_prompt = DIALOGUE_PROMPT_PATH.read_text(encoding="utf-8")

    assert "`null` 本身不决定是否进入 Review" in dialogue_prompt
    assert "speaker_type == UNKNOWN" in dialogue_prompt
    assert "unresolved / PENDING Human Review" in dialogue_prompt
    assert "speaker_type == NARRATOR 或 INNER_VOICE" in dialogue_prompt
    assert "explicit non-character attribution / NOT_REQUIRED" in dialogue_prompt

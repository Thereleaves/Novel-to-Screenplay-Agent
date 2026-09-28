"""Guard for the Golden non-character line annotation fixture (B-owned).

本文件同时保证两件事：
1. 标注数据自身合法（canonical DialogueLine、ID 不冲突、证据不越界）；
2. 标注文本始终是所引 span 原文的子串——防止标注与原文漂移。

判据见 ``notes/eval/non_character_line_annotation_v0.1.md``。
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from packages.domain import DialogueLine, ReviewStatus, SpeakerType
from scripts.eval_golden_dialogues import merge_golden_dialogues

REPO_ROOT = Path(__file__).resolve().parents[1]
GOLDEN = REPO_ROOT / "notes" / "fixtures" / "golden"
ANNOTATION_PATH = GOLDEN / "expected_non_character_lines.json"
SPANS_PATH = GOLDEN / "spans.json"
STRUCTURE_PATH = GOLDEN / "expected_structure.json"

EVIDENCE_BY_TYPE = {
    SpeakerType.INNER_VOICE: "E5",
    SpeakerType.NARRATOR: "E4",
}

ANNOTATION = json.loads(ANNOTATION_PATH.read_text(encoding="utf-8"))
SPANS_RAW = json.loads(SPANS_PATH.read_text(encoding="utf-8"))
SPANS = SPANS_RAW["source_spans"] if isinstance(SPANS_RAW, dict) else SPANS_RAW
STRUCTURE = json.loads(STRUCTURE_PATH.read_text(encoding="utf-8"))

LINES = ANNOTATION["lines"]
ANNOTATIONS = ANNOTATION["annotations"]


def _to_domain(line: dict) -> DialogueLine:
    return DialogueLine.model_validate(line)


def test_fixture_is_self_describing() -> None:
    meta = ANNOTATION["_fixture"]
    for field in ("name", "version", "document_id", "companion", "merge_rule",
                  "criteria", "id_rule", "rights"):
        assert meta[field], field
    assert meta["document_id"] == SPANS[0]["document_id"]


def test_documented_annotation_counts() -> None:
    """Keep the documented scene/type and borderline totals in sync with the fixture."""
    assert len(LINES) == 12
    assert Counter(line["speaker_type"] for line in LINES) == {
        "INNER_VOICE": 9,
        "NARRATOR": 3,
    }
    scene_two = [
        line for line in LINES if line["scene_id"] == "scene:proj_golden:0002"
    ]
    assert Counter(line["speaker_type"] for line in scene_two) == {
        "INNER_VOICE": 3,
        "NARRATOR": 3,
    }
    assert sum(meta["borderline"] for meta in ANNOTATIONS.values()) == 6


def test_every_line_is_a_canonical_non_character_line() -> None:
    assert LINES, "标注文件不应为空"
    for line in LINES:
        parsed = _to_domain(line)
        assert parsed.speaker_type in EVIDENCE_BY_TYPE, parsed.id
        assert parsed.speaker_id is None, parsed.id
        assert parsed.review_status is ReviewStatus.NOT_REQUIRED, parsed.id
        assert parsed.evidence_level.value == EVIDENCE_BY_TYPE[parsed.speaker_type], parsed.id


def test_ids_do_not_collide_and_continue_existing_ordinals() -> None:
    existing: dict[str, int] = {}
    for line in STRUCTURE["dialogues"]:
        ordinal = int(line["id"].rsplit(":", 1)[1])
        existing[line["scene_id"]] = max(existing.get(line["scene_id"], 0), ordinal)

    new_ids = [line["id"] for line in LINES]
    assert len(new_ids) == len(set(new_ids)), "新行 ID 必须唯一"
    assert not set(new_ids) & {line["id"] for line in STRUCTURE["dialogues"]}, "ID 不得与 dialogues 冲突"

    per_scene: dict[str, list[int]] = {}
    for line in LINES:
        per_scene.setdefault(line["scene_id"], []).append(int(line["id"].rsplit(":", 1)[1]))
    for scene_id, ordinals in per_scene.items():
        assert min(ordinals) == existing.get(scene_id, 0) + 1, scene_id
        assert sorted(ordinals) == list(range(min(ordinals), min(ordinals) + len(ordinals))), scene_id


def test_scene_and_evidence_are_inside_the_golden_fixture() -> None:
    scenes = {scene["id"]: set(scene["source_span_ids"]) for scene in STRUCTURE["scenes"]}
    known_spans = {span["id"]: span["normalized_text"] for span in SPANS}
    assert all(span["id"] in known_spans for span in SPANS)

    for line in LINES:
        assert line["scene_id"] in scenes, line["id"]
        assert line["source_span_ids"], line["id"]
        assert set(line["source_span_ids"]) <= scenes[line["scene_id"]], line["id"]


def test_annotated_text_is_a_verbatim_span_fragment() -> None:
    known_spans = {span["id"]: span["normalized_text"] for span in SPANS}
    for line in LINES:
        for span_id in line["source_span_ids"]:
            assert line["text"] in known_spans[span_id], (
                f"{line['id']} 的标注文本不是 {span_id} 原文的子串"
            )


def test_inner_voice_excludes_adjacent_third_person_narration() -> None:
    line = next(item for item in LINES if item["id"] == "line:scene:proj_golden:0004:0079")
    assert line["text"].endswith("是在什么因缘之下来这里工作的？")
    assert "笹垣很想问这些问题" not in line["text"]


def test_every_line_has_a_reason_and_borderline_flag() -> None:
    assert set(ANNOTATIONS) == {line["id"] for line in LINES}
    for line_id, meta in ANNOTATIONS.items():
        assert meta["reason"].strip(), line_id
        assert isinstance(meta["borderline"], bool), line_id
        assert isinstance(meta["span_index"], int)


def test_borderline_lines_are_not_review_triggering() -> None:
    """borderline 是标注维度：仍须保持 NOT_REQUIRED，不得暗示需要人工复核。"""
    for line in LINES:
        meta = ANNOTATIONS[line["id"]]
        if meta["borderline"]:
            assert line["review_status"] == ReviewStatus.NOT_REQUIRED.value, line["id"]
            assert line["confidence"] >= 0.70, line["id"]


def test_annotation_stays_a_subset_of_the_chapter() -> None:
    """健全性：本批只应覆盖少量段落，避免"把整章叙述搬进台词表"。"""
    assert len(LINES) < len(SPANS) // 4, "标注数量异常增长，请复核判据"
    assert all(_to_domain(line) for line in LINES)


@pytest.mark.parametrize("speaker_type", ["INNER_VOICE", "NARRATOR"])
def test_both_non_character_types_are_covered(speaker_type: str) -> None:
    assert any(line["speaker_type"] == speaker_type for line in LINES), speaker_type


def test_merged_dialogues_follow_source_order_not_appended_ids() -> None:
    merged = merge_golden_dialogues(STRUCTURE, ANNOTATION, SPANS)
    ids = [line["id"] for line in merged]
    assert len(ids) == len(STRUCTURE["dialogues"]) + len(LINES) == 185
    assert set(ids) == {line["id"] for line in STRUCTURE["dialogues"] + LINES}
    assert ids.index("line:scene:proj_golden:0001:0012") < ids.index(
        "line:scene:proj_golden:0001:0003"
    )
    span_positions = {span["id"]: index for index, span in enumerate(SPANS)}
    span_text = {span["id"]: span["normalized_text"] for span in SPANS}
    source_positions = [
        (span_positions[line["source_span_ids"][0]],
         span_text[line["source_span_ids"][0]].find(line["text"]))
        for line in merged
    ]
    assert source_positions == sorted(source_positions)


def test_merge_rejects_unlocatable_line_instead_of_sorting_by_id() -> None:
    altered = {**ANNOTATION, "lines": [{**LINES[0], "text": "not in the source span"}, *LINES[1:]]}
    with pytest.raises(ValueError, match="absent from its first span"):
        merge_golden_dialogues(STRUCTURE, altered, SPANS)

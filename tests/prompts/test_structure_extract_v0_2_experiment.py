"""Contract guards for the isolated ``structure_extract@v0.2`` experiment."""

from __future__ import annotations

import json
from pathlib import Path

from packages.domain import SourceSpan
from packages.prompts import structure_extract_v0_1, structure_extract_v0_2

REPO_ROOT = Path(__file__).resolve().parents[2]


def _span(paragraph: int, text: str) -> SourceSpan:
    return SourceSpan(
        id=f"src:experiment:0:{paragraph}",
        document_id="experiment",
        chapter_index=0,
        paragraph_index=paragraph,
        original_text=text,
        normalized_text=text,
    )


def test_v0_2_changes_only_system_prompt() -> None:
    spans = [_span(0, "第一段"), _span(1, "第二段")]
    old_messages = structure_extract_v0_1.build_messages(spans)
    new_messages = structure_extract_v0_2.build_messages(spans)

    assert new_messages[0]["content"] != old_messages[0]["content"]
    assert json.loads(new_messages[1]["content"]) == json.loads(old_messages[1]["content"])
    assert [message["role"] for message in new_messages] == ["system", "user"]


def test_v0_2_experimental_metadata() -> None:
    assert structure_extract_v0_2.PROMPT_ID == "structure_extract"
    assert structure_extract_v0_2.PROMPT_VERSION == "v0.2"
    assert structure_extract_v0_2.RUNTIME_STATUS == "EXPERIMENTAL"
    assert structure_extract_v0_2.PHASE == "ANALYZE"
    assert structure_extract_v0_2.TASK == "EXTRACT_STRUCTURE"
    assert structure_extract_v0_2.SCHEMA_VERSION == structure_extract_v0_1.SCHEMA_VERSION


def test_v0_2_contains_required_quality_guards() -> None:
    prompt = structure_extract_v0_2.SYSTEM_MESSAGE
    for guard in (
        "不得使用外部知识",
        "不得因为未具名而丢弃实体",
        "必须回扫全章",
        "aliases 中不得包含该角色的 mention 本身",
        'kind="ALIAS_CONFLICT"',
        "逐字复制对应 characters[].mention",
        "不得使用 alias",
        "恰好匹配",
        "至少两个不同角色",
        "不得把该歧义称谓建成一个合并多个实体的 RawCharacter",
        "才可以没有 ALIAS_CONFLICT",
        "没有用歧义称谓合并多个角色",
        "遗漏应输出的 ALIAS_CONFLICT",
        "characters[].mention 与 characters[].aliases",
        "建立 owner 表",
        "owner_count 不等于 1",
        "制作级场景",
        "不得单独作为切场理由",
        "不得为了概括方便制造 micro-scene",
    ):
        assert guard in prompt


def test_v0_2_candidate_grounding_guard_is_experimental_only() -> None:
    experimental = structure_extract_v0_2.SYSTEM_MESSAGE
    production = structure_extract_v0_1.SYSTEM_MESSAGE

    assert "逐字复制对应 characters[].mention" in experimental
    assert "每个 ALIAS_CONFLICT candidate" in experimental
    assert "逐字复制对应 characters[].mention" not in production
    assert "每个 ALIAS_CONFLICT candidate" not in production


def test_v0_2_does_not_embed_golden_answers() -> None:
    prompt = structure_extract_v0_2.SYSTEM_MESSAGE
    expected = json.loads(
        (REPO_ROOT / "notes/fixtures/golden/expected_structure.json").read_text(
            encoding="utf-8"
        )
    )
    for character in expected["characters"]:
        assert character["canonical_name"] not in prompt
    for forbidden in ("12 characters", "4 scenes", "12 个角色", "4 个场景"):
        assert forbidden not in prompt


def test_v0_2_runtime_matches_experiment_doc() -> None:
    document = (REPO_ROOT / "notes/prompts/structure_extract_v0.2.md").read_text(
        encoding="utf-8"
    )
    section = document.split("## 4. Prompt template", maxsplit=1)[1]
    frozen = section.split("```text", maxsplit=1)[1].split("```", maxsplit=1)[0].strip("\n")
    assert structure_extract_v0_2.SYSTEM_MESSAGE == frozen

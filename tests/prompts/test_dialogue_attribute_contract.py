"""``dialogue_attribute@v0.1.1`` runtime asset 的 message builder contract tests。

对应交付清单 §6。断言范围仅限 B 侧的运行时封装。
"""

from __future__ import annotations

import inspect
import json
import socket
from typing import get_args

import pytest

from packages.domain import Character, Scene, SourceSpan, TimeOfDay
from packages.infra.llm import ModelTier
from packages.prompts import dialogue_attribute_v0_1 as asset

DOC = "proj_golden"
SCENE_ID = "scene:proj_golden:0002"
C1 = "char:proj_golden:0001"
C2 = "char:proj_golden:0012"


def make_span(paragraph: int, text: str) -> SourceSpan:
    return SourceSpan(
        id=f"src:{DOC}:0:{paragraph}",
        document_id=DOC,
        chapter_index=0,
        paragraph_index=paragraph,
        original_text=text,
        normalized_text=text,
    )


@pytest.fixture
def spans() -> list[SourceSpan]:
    return [make_span(20, "「刚才那栋楼里……」"), make_span(21, "「有人死了。」")]


@pytest.fixture
def scene(spans: list[SourceSpan]) -> Scene:
    return Scene(
        id=SCENE_ID,
        chapter_id="chapter:proj_golden:0001",
        source_span_ids=[s.id for s in spans],
        location="废弃大楼（施工现场）",
        time_of_day=TimeOfDay.DAY,
        cast_ids=[C1, C2],
        summary="笹垣在现场向同僚确认死者身份。",
        beats=["确认身份", "记录现场"],
        boundary_reason=None,
        confidence=0.9,
    )


@pytest.fixture
def cast() -> list[Character]:
    return [
        Character(id=C1, canonical_name="笹垣润三", aliases=["笹垣", "笹垣刑警"], role_type="刑警"),
        Character(id=C2, canonical_name="无名同僚刑警", aliases=["其中一个", "对方"]),
    ]


def user_payload(messages: list[dict[str, str]]) -> dict:
    return json.loads(messages[1]["content"])


# --- §6 消息构造契约 -------------------------------------------------------


def test_same_input_produces_exact_same_messages(scene, cast, spans) -> None:
    assert asset.build_messages(scene, cast, spans) == asset.build_messages(scene, cast, spans)


def test_message_shape(scene, cast, spans) -> None:
    messages = asset.build_messages(scene, cast, spans)
    assert [m["role"] for m in messages] == ["system", "user"]
    assert messages[0]["content"] == asset.SYSTEM_MESSAGE


def test_includes_canonical_scene_context(scene, cast, spans) -> None:
    payload = user_payload(asset.build_messages(scene, cast, spans))
    assert payload["scene"] == {
        "scene_id": SCENE_ID,
        "location": "废弃大楼（施工现场）",
        "time_of_day": "DAY",
        "summary": scene.summary,
        "beats": ["确认身份", "记录现场"],
    }
    assert payload["schema_version"] == "0.1"


def test_includes_current_cast_canonical_ids(scene, cast, spans) -> None:
    payload = user_payload(asset.build_messages(scene, cast, spans))
    assert [c["character_id"] for c in payload["cast"]] == [C1, C2]
    assert payload["cast"][0] == {
        "character_id": C1,
        "canonical_name": "笹垣润三",
        "aliases": ["笹垣", "笹垣刑警"],
    }


def test_uses_only_current_scene_source_spans(scene, cast, spans) -> None:
    payload = user_payload(asset.build_messages(scene, cast, spans))
    assert [s["id"] for s in payload["source_spans"]] == [s.id for s in spans]
    assert set(payload) == {"schema_version", "scene", "cast", "source_spans"}


def test_serialization_is_order_independent(scene, cast, spans) -> None:
    shuffled_spans = list(reversed(spans))
    shuffled_cast = list(reversed(cast))
    assert asset.build_messages(scene, shuffled_cast, shuffled_spans) == asset.build_messages(
        scene, cast, spans
    )


# --- §6 元数据契约 ---------------------------------------------------------


def test_inner_voice_recall_instructions_include_positive_and_negative_examples() -> None:
    assert "不能只扫描带引号的文字" in asset.SYSTEM_MESSAGE
    assert "不因已抽出一句对白就跳过余下内容" in asset.SYSTEM_MESSAGE
    assert "她心想，还不能放弃。" in asset.SYSTEM_MESSAGE
    assert "不要凭空扩写成一句内心台词" in asset.SYSTEM_MESSAGE


def test_metadata() -> None:
    assert asset.PROMPT_ID == "dialogue_attribute"
    assert asset.PROMPT_VERSION == "v0.1.7"
    assert asset.RUNTIME_STATUS == "APPROVED_FOR_RUNTIME"
    assert asset.PHASE == "ANALYZE"
    assert asset.TASK == "ATTRIBUTE_DIALOGUE"


def test_unspoken_letter_stays_source_material_not_an_attributed_line():
    assert "默读或拆信不等于朗读" in asset.SYSTEM_MESSAGE
    assert "不把未朗读的信件改标 NARRATOR / INNER_VOICE / UNKNOWN" in asset.SYSTEM_MESSAGE
    assert "输出 lines=[]" in asset.SYSTEM_MESSAGE
    assert "申飞" not in asset.SYSTEM_MESSAGE
    assert "魏缄" not in asset.SYSTEM_MESSAGE


def test_prompt_version_string_matches_record_convention() -> None:
    assert f"{asset.PROMPT_ID}@{asset.PROMPT_VERSION}" == "dialogue_attribute@v0.1.7"


def test_narrator_comment_after_thought_is_not_dropped_or_made_spoken():
    assert '下一句可能切回叙述者判断' in asset.SYSTEM_MESSAGE
    assert '不抽取后面的脚步声' in asset.SYSTEM_MESSAGE
    assert '不单独抽取那个词，但不能因此漏掉整句评述' in asset.SYSTEM_MESSAGE
    assert '不决定表演稿使用画外音或让演员朗读' in asset.SYSTEM_MESSAGE
    assert '单四嫂子' not in asset.SYSTEM_MESSAGE and '宝儿' not in asset.SYSTEM_MESSAGE


def test_written_text_is_excluded_under_all_labels_but_reading_aloud_is_not():
    assert "排除适用于整个 lines 列表" in asset.SYSTEM_MESSAGE
    assert "不能改标 NARRATOR / INNER_VOICE / UNKNOWN 后收录" in asset.SYSTEM_MESSAGE
    assert "中确实读出的完整话语应按人物对白抽取" in asset.SYSTEM_MESSAGE
    assert "不得删除原始 span" in asset.SYSTEM_MESSAGE
    assert "暂停营业" not in asset.SYSTEM_MESSAGE  # No acceptance answer injection.


def test_source_form_contract_does_not_auto_exempt_non_character_labels():
    assert "标签本身不保证免复核" in asset.SYSTEM_MESSAGE
    assert "低置信度、E5 推断" in asset.SYSTEM_MESSAGE
    assert "不是她的内心话" in asset.SYSTEM_MESSAGE
    assert "不得删掉“他”" in asset.SYSTEM_MESSAGE
    assert "明确的“甲说道：明天见。”可抽取" in asset.SYSTEM_MESSAGE
    assert "review_reason 且 confidence<0.70" in asset.SYSTEM_MESSAGE
    assert "不得编造 cue_before" in asset.SYSTEM_MESSAGE
    assert "孔乙己" not in asset.SYSTEM_MESSAGE  # General rules, not a sample answer.


def test_model_tier_is_a_real_provider_tier() -> None:
    assert asset.MODEL_TIER in get_args(ModelTier)


# --- §6 边界：不生成 canonical ID、不触网、不读 key -------------------------


def test_echoes_only_given_canonical_ids(scene, cast, spans) -> None:
    """只回显调用方给出的 cast ID，不发明任何新 ID。"""
    payload = user_payload(asset.build_messages(scene, cast, spans))
    emitted = {c["character_id"] for c in payload["cast"]}
    assert emitted == {C1, C2}
    assert payload["scene"]["scene_id"] == SCENE_ID


def test_no_network_no_api_key_no_provider(
    scene, cast, spans, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _forbid_socket(*args: object, **kwargs: object) -> None:
        raise AssertionError("build_messages 不得发起网络请求")

    monkeypatch.setattr(socket, "socket", _forbid_socket)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("LLM_FAST_MODEL", raising=False)

    assert asset.build_messages(scene, cast, spans)


def test_module_has_no_transport_imports() -> None:
    source = inspect.getsource(asset)
    for forbidden in ("import openai", "urllib", "requests", "httpx", "socket"):
        assert forbidden not in source


def test_asset_defines_no_raw_schema() -> None:
    """runtime asset 只做消息构造，raw 模型仍以 notes/prompts/*.md 为唯一来源。"""
    assert [name for name in vars(asset) if name.startswith("Raw")] == []


# --- 输入护栏 --------------------------------------------------------------


def test_rejects_span_outside_scene(scene, cast, spans) -> None:
    outsider = make_span(999, "不属于本场")
    with pytest.raises(ValueError):
        asset.build_messages(scene, cast, [*spans, outsider])


def test_rejects_cast_outside_scene_cast_ids(scene, cast, spans) -> None:
    outsider = Character(id="char:proj_golden:0099", canonical_name="局外人")
    with pytest.raises(ValueError):
        asset.build_messages(scene, [*cast, outsider], spans)


def test_requires_full_cast_coverage(scene, cast, spans) -> None:
    """cast 必须与 scene.cast_ids 一一对应；缺项会让台词静默退化成 UNKNOWN。"""
    with pytest.raises(ValueError, match="缺失"):
        asset.build_messages(scene, cast[:1], spans)


def test_empty_cast_is_allowed_only_for_castless_scene(spans) -> None:
    castless = Scene(
        id="scene:proj_golden:0009",
        chapter_id="chapter:proj_golden:0001",
        source_span_ids=[s.id for s in spans],
        cast_ids=[],
        summary="空镜：雨夜街道。",
        confidence=0.9,
    )
    assert asset.build_messages(castless, [], spans)


def test_rejects_empty_spans(scene, cast) -> None:
    with pytest.raises(ValueError):
        asset.build_messages(scene, cast, [])


def test_rejects_duplicate_span_ids(scene, cast, spans) -> None:
    with pytest.raises(ValueError):
        asset.build_messages(scene, cast, [*spans, spans[0]])

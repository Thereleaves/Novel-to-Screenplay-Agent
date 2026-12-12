"""``structure_extract@v0.1`` runtime asset 的 message builder contract tests。

对应交付清单 §6。断言范围仅限 B 侧的运行时封装：不含 Provider 调用、
不涉 Domain 变更、不碰 A5.1。
"""

from __future__ import annotations

import inspect
import json
import socket
from typing import get_args

import pytest

from packages.domain import SourceSpan
from packages.infra.llm import ModelTier
from packages.prompts import structure_extract_v0_1 as asset


def test_narrative_layers_have_positive_and_negative_instructions():
    # Contract coverage only: this does not prove a model follows the instructions.
    assert "仅在背景中提及的人物不自动列入本场 cast_mentions" in asset.SYSTEM_MESSAGE
    assert "背景概述" in asset.SYSTEM_MESSAGE and "回忆" in asset.SYSTEM_MESSAGE
    assert "他平日常向邻居借书。这天独自在家读书" in asset.SYSTEM_MESSAGE
    assert "今天也坐在窗前读书" in asset.SYSTEM_MESSAGE
    assert "不得一律删掉过去发生的事" in asset.SYSTEM_MESSAGE
    assert "不得改成已经完成" in asset.SYSTEM_MESSAGE

DOC = "proj_golden"


@pytest.mark.parametrize('texts', [
    ['林青坐在大厅。', '桌边一个戴眼镜的男子递来车票，说道：“请收好。”'],
    ['林青与赵宁坐在大厅。', '门外传来一句话：“请收好。”'],
    ['林青想起从前遇到的一个赶车人。', '此刻林青独自坐在大厅。'],
])
def test_unnamed_entity_and_voice_ambiguity_rules_preserve_source(texts):
    spans = [make_span(i, text) for i, text in enumerate(texts)]
    messages = asset.build_messages(spans)
    for rule in ['姓名未知', '是否存在另一人未知', '也须用原文称呼建立角色',
                 '不得因本阶段不归属台词而漏掉实体', '不凭一句声音新增一个确定的陌生人',
                 '不得为消除不一致而删去原文人物或事件', '上述检查不输出台词或 speaker_id']:
        assert rule in messages[0]['content']
    assert [s['normalized_text'] for s in user_payload(messages)['source_spans']] == texts
    assert all(name not in messages[0]['content'] for name in ['单四嫂子', '何小仙', '济世老店', '宝儿'])


@pytest.mark.parametrize('texts', [
    ['林青在书店付钱。', '林青走到河岸，坐下与一个钓鱼人交谈。'],
    ['林青在书店说：“明天去河岸。”', '店员在柜台打包，林青继续等候。'],
    ['林青收好书，离开书店。', '林青经过河岸后向家走去。'],
    ['林青在书店付钱，随后在河岸坐下与钓鱼人交谈。'],
])
def test_location_transition_and_negative_controls_preserve_source(texts):
    spans = [make_span(i, text) for i, text in enumerate(texts)]
    messages = asset.build_messages(spans)
    for rule in ['不能只取首段地点作为整场 location', '应在桥边事件开始的 span 分场',
                 '未展开新事件，不据此机械拆场', '当前区间格式无法无损表达',
                 '降低该场 confidence 至低于0.70']:
        assert rule in messages[0]['content']
    assert [s['normalized_text'] for s in user_payload(messages)['source_spans']] == texts
    assert '群体称呼不得直接作为单个角色的 aliases' in messages[0]['content']


def test_alias_conflict_requires_distinct_entities_not_two_names_of_one_person():
    assert "至少两个不同的角色实体" in asset.SYSTEM_MESSAGE
    assert 'mention="老陈", aliases=["陈岳"]' in asset.SYSTEM_MESSAGE
    assert "ENTITY_UNSURE" in asset.SYSTEM_MESSAGE
    assert "不得虚构第二个人" in asset.SYSTEM_MESSAGE
    assert "跨章复用仍由显式身份决策处理" in asset.SYSTEM_MESSAGE


def make_span(paragraph: int, text: str, chapter: int = 0) -> SourceSpan:
    return SourceSpan(
        id=f"src:{DOC}:{chapter}:{paragraph}",
        document_id=DOC,
        chapter_index=chapter,
        paragraph_index=paragraph,
        original_text=text,
        normalized_text=text,
    )


@pytest.fixture
def spans() -> list[SourceSpan]:
    return [make_span(0, "第一段"), make_span(1, "第二段"), make_span(2, "第三段")]


def user_payload(messages: list[dict[str, str]]) -> dict:
    return json.loads(messages[1]["content"])


# --- §6 消息构造契约 -------------------------------------------------------


def test_same_input_produces_exact_same_messages(spans: list[SourceSpan]) -> None:
    assert asset.build_messages(spans) == asset.build_messages(spans)


def test_message_shape(spans: list[SourceSpan]) -> None:
    messages = asset.build_messages(spans)
    assert [m["role"] for m in messages] == ["system", "user"]
    assert messages[0]["content"] == asset.SYSTEM_MESSAGE


def test_includes_every_required_source_span_id(spans: list[SourceSpan]) -> None:
    payload = user_payload(asset.build_messages(spans))
    assert [s["id"] for s in payload["source_spans"]] == [s.id for s in spans]


def test_span_projection_matches_frozen_contract(spans: list[SourceSpan]) -> None:
    payload = user_payload(asset.build_messages(spans))
    assert set(payload) == {"schema_version", "document_id", "source_spans", "local_canon"}
    assert payload["schema_version"] == "0.1"
    assert payload["document_id"] == DOC
    assert payload["local_canon"] == {"alias_remaps": [], "characters": []}
    first = payload["source_spans"][0]
    assert set(first) == {"id", "chapter_index", "paragraph_index", "normalized_text"}


def test_does_not_require_dialogue_input(spans: list[SourceSpan]) -> None:
    """structure-only：签名只收 SourceSpan[]，payload 不含任何 Dialogue 字段。"""
    parameters = inspect.signature(asset.build_messages).parameters
    assert list(parameters) == ["source_spans"]

    payload = user_payload(asset.build_messages(spans))
    for key in ("dialogues", "lines", "dialogue", "speaker_id", "cast"):
        assert key not in json.dumps(payload, ensure_ascii=False)


def test_serialization_is_order_independent(spans: list[SourceSpan]) -> None:
    """输出只由 span 自身的 (chapter_index, paragraph_index) 决定，与入参排列无关。"""
    shuffled = [spans[2], spans[0], spans[1]]
    assert asset.build_messages(shuffled) == asset.build_messages(spans)


# --- §6 元数据契约 ---------------------------------------------------------


def test_metadata() -> None:
    assert asset.PROMPT_ID == "structure_extract"
    assert asset.PROMPT_VERSION == "v0.1.9"
    assert asset.RUNTIME_STATUS == "APPROVED_FOR_RUNTIME"
    assert asset.PHASE == "ANALYZE"
    assert asset.TASK == "EXTRACT_STRUCTURE"


def test_model_tier_is_a_real_provider_tier() -> None:
    assert asset.MODEL_TIER in get_args(ModelTier)


def test_prompt_version_string_matches_record_convention() -> None:
    assert f"{asset.PROMPT_ID}@{asset.PROMPT_VERSION}" == "structure_extract@v0.1.9"


def test_title_rule_preserves_source_and_real_scene_boundaries():
    spans = [make_span(0, "第三章 回程"), make_span(1, "白天，林青留在码头。"),
             make_span(2, "夜里，林青已经回到家中。")]
    messages = asset.build_messages(spans)
    assert "章节标题、编号、分隔符不是剧情场景" in messages[0]["content"]
    assert "真正的地点、时间或叙事转场仍须分场" in messages[0]["content"]
    assert [s["normalized_text"] for s in user_payload(messages)["source_spans"]] == [
        s.normalized_text for s in spans
    ]


def test_trailing_heading_cross_day_and_reported_action_rules_preserve_input():
    spans = [make_span(0, "当夜在家中聚会。"),
             make_span(1, "隔了两日，他来探望，听说女工似乎已经离开。"), make_span(2, "二")]
    messages = asset.build_messages(spans)
    system = messages[0]["content"]
    for rule in ["本批末尾没有后续正文的纯标题", "末场到最后一个 span 结束",
                 "仅在 evidence_span_ids 引用末尾标题不算覆盖", "相邻闭区间无空洞也不重叠",
                 "后段应开启新场", "不能只给开头一句加标签", "“似乎、可能”不能改成确定事实"]:
        assert rule in system
    assert [s["normalized_text"] for s in user_payload(messages)["source_spans"]] == [
        s.normalized_text for s in spans]
    assert "魏连殳" not in system and "寒石山" not in system  # No sample answers in the prompt.


def test_internal_transitions_relationships_and_offstage_mentions_are_explicit():
    spans = [make_span(0, "二人在客厅交谈，提到住在外地的叔父。"),
             make_span(1, "三个月后，二人在书房再见。甲的祖母不在，乙的祖母正在院里浇花。")]
    messages = asset.build_messages(spans)
    system = messages[0]["content"]
    for rule in ["还须逐场检查区间内部", "只在台词中提到其他地点或往事，不等于现场转场",
                 "当前区间格式无法无损表达", "不要先合并再报 ENTITY_UNSURE",
                 "仅被谈及的亲属、房东等不算在场"]:
        assert rule in system
    assert [s["normalized_text"] for s in user_payload(messages)["source_spans"]] == [
        s.normalized_text for s in spans]


# --- §6 边界：不生成 canonical ID、不触网、不读 key -------------------------


def test_payload_contains_no_canonical_ids(spans: list[SourceSpan]) -> None:
    payload_text = json.dumps(user_payload(asset.build_messages(spans)), ensure_ascii=False)
    for prefix in ("char:", "scene:", "line:", "block:"):
        assert prefix not in payload_text


def test_no_network_no_api_key_no_provider(
    spans: list[SourceSpan], monkeypatch: pytest.MonkeyPatch
) -> None:
    def _forbid_socket(*args: object, **kwargs: object) -> None:
        raise AssertionError("build_messages 不得发起网络请求")

    monkeypatch.setattr(socket, "socket", _forbid_socket)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("LLM_FAST_MODEL", raising=False)

    assert asset.build_messages(spans)  # 不抛错即通过


def test_module_has_no_transport_imports() -> None:
    source = inspect.getsource(asset)
    for forbidden in ("import openai", "urllib", "requests", "httpx", "socket"):
        assert forbidden not in source


def test_no_timestamps_or_random_fields(spans: list[SourceSpan]) -> None:
    first = asset.build_messages(spans)[1]["content"]
    second = asset.build_messages(spans)[1]["content"]
    assert first == second
    for marker in ("timestamp", "created_at", "uuid", "nonce"):
        assert marker not in first


# --- 输入护栏 --------------------------------------------------------------


def test_rejects_empty_input() -> None:
    with pytest.raises(ValueError):
        asset.build_messages([])


def test_rejects_mixed_document_ids(spans: list[SourceSpan]) -> None:
    other = SourceSpan(
        id="src:proj_other:0:9",
        document_id="proj_other",
        chapter_index=0,
        paragraph_index=9,
        original_text="x",
        normalized_text="x",
    )
    with pytest.raises(ValueError):
        asset.build_messages([*spans, other])


def test_rejects_duplicate_span_ids(spans: list[SourceSpan]) -> None:
    with pytest.raises(ValueError):
        asset.build_messages([*spans, spans[0]])


def test_orders_spans_across_chapters() -> None:
    spans = [make_span(1, "b", chapter=1), make_span(0, "a", chapter=0)]
    payload = user_payload(asset.build_messages(spans))
    assert [s["chapter_index"] for s in payload["source_spans"]] == [0, 1]

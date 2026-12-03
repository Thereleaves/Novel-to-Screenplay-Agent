"""``screenplay_generate@v0.1.17`` runtime asset 的 message builder contract tests。

对应 ``notes/reviews/A_VS1B_CONTRACT_REVIEW_GATE.md`` §5 B-owned tests：
metadata / import-export 契约、确定性、精确 spans/cast 覆盖、PENDING 与非 canonical
台词在 Provider 前拒绝、错误信息不泄露原文 / prompt / schema、无 transport / key / Provider。
"""

from __future__ import annotations

import inspect
import json
import socket
from typing import get_args

import pytest

from packages.domain import (
    Character,
    DialogueLine,
    EvidenceLevel,
    ReviewStatus,
    Scene,
    SourceSpan,
    SpeakerType,
    TimeOfDay,
)
from packages.infra.llm import ModelTier
from packages.prompts import screenplay_generate_v0_1 as asset

DOC = "proj_golden"


@pytest.mark.parametrize("required_rule", [
    "与该台词已确认的 speaker_id 一致时",
    "不得省略绑定 line_id 的块",
    "无法确认上述条件时保留，不猜测代词指代",
    "不能删除否定、疑问或被引用的提示语",
    "许宁对另外两人说：",
    "黑暗里有人说：",
    "周岑看清锁扣，对另外两人说：",
    "即使人工已指定 speaker_id",
    "不确定是否冗余时优先保留原文",
])
def test_conservative_cue_policy_is_delivered_to_model(required_rule):
    # Prompt contract only: this does not prove that a live model follows it.
    assert required_rule in asset.SYSTEM_MESSAGE


SCENE_ID = "scene:proj_golden:0002"
C1 = "char:proj_golden:0001"
C2 = "char:proj_golden:0012"
L1 = "line:scene:proj_golden:0002:0001"
L2 = "line:scene:proj_golden:0002:0002"
L3 = "line:scene:proj_golden:0002:0003"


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
    return [
        make_span(20, "「刚才那栋楼里……」"),
        make_span(21, "「有人死了。」"),
        make_span(22, "雨停了，两人站在楼顶。"),
    ]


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
        Character(
            id=C1,
            canonical_name="笹垣润三",
            aliases=["笹垣", "笹垣刑警"],
            role_type="刑警",
            traits=["老练", "直觉敏锐"],
        ),
        Character(id=C2, canonical_name="无名同僚刑警", aliases=["其中一个", "对方"]),
    ]


@pytest.fixture
def dialogues() -> list[DialogueLine]:
    return [
        DialogueLine(
            id=L1,
            scene_id=SCENE_ID,
            speaker_id=C1,
            speaker_type=SpeakerType.CHARACTER,
            text="死者是这个楼的吗？",
            emotion=None,
            cue_before=None,
            source_span_ids=[f"src:{DOC}:0:20"],
            evidence_level=EvidenceLevel.E1,
            confidence=0.92,
            review_status=ReviewStatus.APPROVED,
        ),
        DialogueLine(
            id=L2,
            scene_id=SCENE_ID,
            speaker_id=C2,
            speaker_type=SpeakerType.CHARACTER,
            text="是的，物业今早发现的。",
            emotion=None,
            cue_before=None,
            source_span_ids=[f"src:{DOC}:0:21"],
            evidence_level=EvidenceLevel.E3,
            confidence=0.55,
            review_status=ReviewStatus.CORRECTED,
        ),
        DialogueLine(
            id=L3,
            scene_id=SCENE_ID,
            speaker_id=None,
            speaker_type=SpeakerType.NARRATOR,
            text="雨停了，两人站在楼顶。",
            emotion=None,
            cue_before=None,
            source_span_ids=[f"src:{DOC}:0:22"],
            evidence_level=EvidenceLevel.E4,
            confidence=0.80,
            review_status=ReviewStatus.NOT_REQUIRED,
        ),
    ]


def build(scene: Scene, cast: list[Character], dialogues: list[DialogueLine], spans: list[SourceSpan]):
    return asset.build_messages(scene, cast, dialogues, spans, target_format="short_drama")


def user_payload(messages: list[dict[str, str]]) -> dict:
    return json.loads(messages[1]["content"])


# --- 元数据与导入/导出契约 ---------------------------------------------------


def test_metadata() -> None:
    assert asset.PROMPT_ID == "screenplay_generate"
    assert asset.PROMPT_VERSION == "v0.1.17"
    assert asset.RUNTIME_STATUS == "APPROVED_FOR_RUNTIME"
    assert asset.PHASE == "ADAPT"
    assert asset.TASK == "ADAPT_SCENE"
    assert asset.MODEL_TIER == "quality"


def test_prompt_version_string_matches_record_convention() -> None:
    assert f"{asset.PROMPT_ID}@{asset.PROMPT_VERSION}" == "screenplay_generate@v0.1.17"


def test_heading_does_not_require_unconfirmed_interior_exterior_choice():
    assert "格式：场景 - 地点 - 时间" in asset.SYSTEM_MESSAGE
    assert "不输出内景/外景/INT./EXT." in asset.SYSTEM_MESSAGE
    assert "不删除原文正文中的室内外事实" in asset.SYSTEM_MESSAGE
    assert "地点逐字使用 scene.location" in asset.SYSTEM_MESSAGE


def test_inner_voice_linkage_and_quote_instructions_are_explicit() -> None:
    assert "来自 dialogues 的旁白/内心话也必须照抄 line_id" in asset.SYSTEM_MESSAGE
    assert "text 仅照抄该条 dialogues.text" in asset.SYSTEM_MESSAGE
    assert "cue_before 是上下文，不是台词正文" in asset.SYSTEM_MESSAGE
    assert "输出非空 line_id 的集合必须与输入完全一致" in asset.SYSTEM_MESSAGE
    assert "normalized_text 中的非空连续片段" in asset.SYSTEM_MESSAGE
    assert "不能因每个动作都来自原文就标 QUOTE" in asset.SYSTEM_MESSAGE
    assert "不要将对白后的动作提前到对白前" in asset.SYSTEM_MESSAGE


def test_heading_evidence_rules_do_not_invent_anchors_or_facts():
    assert "SCENE_HEADING 也受此规则约束" in asset.SYSTEM_MESSAGE
    assert "不得输出 source_span_ids=[] 的 PARAPHRASE" in asset.SYSTEM_MESSAGE
    assert "随意挂靠无关段落" in asset.SYSTEM_MESSAGE
    assert "仅格式化已确认场景元数据，当前分段无直接标题依据，不新增地点或时间事实" in asset.SYSTEM_MESSAGE
    assert "不允许跨段引用输入之外的 ID" in asset.SYSTEM_MESSAGE
    assert "也不改变未知须写未知的规则" in asset.SYSTEM_MESSAGE


def test_quote_cue_punctuation_is_not_silently_normalized():
    assert '不为排版把说话提示语末尾的逗号自动改成冒号' in asset.SYSTEM_MESSAGE
    assert 'QUOTE 必须保留这个逗号' in asset.SYSTEM_MESSAGE
    assert '只能如实标 PARAPHRASE' in asset.SYSTEM_MESSAGE
    assert '语义近似不等于逐字引用' in asset.SYSTEM_MESSAGE


def test_action_order_is_required_even_when_labels_are_correct():
    assert "即使改标 PARAPHRASE 也仍然错误" in asset.SYSTEM_MESSAGE
    assert "命令后的执行、问话后的反应不能提前" in asset.SYSTEM_MESSAGE
    assert "正确示例必须按原叙事顺序输出" in asset.SYSTEM_MESSAGE
    assert "也可以按原叙事顺序输出" not in asset.SYSTEM_MESSAGE


def test_order_plan_instruction_never_excuses_omission_or_deleting_real_actions():
    assert "不要把它前后的动作合并到同一个块" in asset.SYSTEM_MESSAGE
    assert "这不是允许漏写" in asset.SYSTEM_MESSAGE
    assert "不删除动作" in asset.SYSTEM_MESSAGE
    assert "不能把对白后的“某人说”移到对白前" in asset.SYSTEM_MESSAGE


def test_source_order_plan_is_derived_from_exact_input_not_added_story(scene, cast, dialogues, spans):
    payload = user_payload(build(scene, cast, dialogues, spans))
    plan = payload["source_order_plan"]
    assert {
        paragraph["source_span_id"]: "".join(s["text"] for s in paragraph["segments"])
        for paragraph in plan["paragraphs"]
    } == {s.id: s.normalized_text for s in spans}
    located = {
        s["line_id"] for paragraph in plan["paragraphs"] for s in paragraph["segments"]
        if s["kind"] == "INPUT_LINE"
    }
    unresolved = {item["line_id"] for item in plan["unanchored_lines"]}
    assert not located & unresolved
    assert located | unresolved == {line.id for line in dialogues}


def test_model_tier_is_a_real_provider_tier() -> None:
    assert asset.MODEL_TIER in get_args(ModelTier)


def test_exported_from_package_root() -> None:
    import packages.prompts as pkg

    assert "screenplay_generate_v0_1" in pkg.__all__
    assert hasattr(pkg, "screenplay_generate_v0_1")


# --- 确定性与消息形状 --------------------------------------------------------


def test_same_input_produces_exact_same_messages(scene, cast, dialogues, spans) -> None:
    first = build(scene, cast, dialogues, spans)
    assert first == build(scene, cast, dialogues, spans)


def test_message_shape(scene, cast, dialogues, spans) -> None:
    messages = build(scene, cast, dialogues, spans)
    assert [m["role"] for m in messages] == ["system", "user"]
    assert messages[0]["content"] == asset.SYSTEM_MESSAGE


def test_serialization_is_order_independent(scene, cast, dialogues, spans) -> None:
    shuffled = build(
        scene,
        list(reversed(cast)),
        list(reversed(dialogues)),
        list(reversed(spans)),
    )
    assert shuffled == build(scene, cast, dialogues, spans)


def test_payload_top_level_keys(scene, cast, dialogues, spans) -> None:
    payload = user_payload(build(scene, cast, dialogues, spans))
    assert set(payload) == {
        "schema_version",
        "target_format",
        "scene",
        "cast",
        "dialogues",
        "source_spans",
        "source_order_plan",
        "required_recipient_cues",
    }
    assert payload["target_format"] == "short_drama"
    assert payload["schema_version"] == "0.1"
    assert "local_canon" not in payload
    assert "neighbor_summary" not in payload
    for entry in payload["dialogues"]:
        assert "flagged" not in entry


# --- payload 投影 -------------------------------------------------------------


def test_cast_projection_includes_profile_and_is_sorted(scene, cast, dialogues, spans) -> None:
    payload = user_payload(build(scene, cast, dialogues, spans))
    assert [c["character_id"] for c in payload["cast"]] == sorted([C1, C2])
    assert payload["cast"][0] == {
        "character_id": C1,
        "canonical_name": "笹垣润三",
        "aliases": ["笹垣", "笹垣刑警"],
        "role_type": "刑警",
        "traits": ["老练", "直觉敏锐"],
    }


def test_dialogues_projection_and_order(scene, cast, dialogues, spans) -> None:
    payload = user_payload(build(scene, cast, dialogues, spans))
    assert [d["line_id"] for d in payload["dialogues"]] == sorted([L1, L2, L3])
    assert payload["dialogues"][0] == {
        "line_id": L1,
        "speaker_id": C1,
        "speaker_type": "CHARACTER",
        "text": "死者是这个楼的吗？",
        "emotion": None,
        "cue_before": None,
        "source_span_ids": [f"src:{DOC}:0:20"],
        "confidence": 0.92,
    }
    for entry in payload["dialogues"]:
        assert "reasoning" not in entry
        assert "alternative_speakers" not in entry
        assert "review_reason" not in entry


def test_narrator_line_kept_with_null_speaker(scene, cast, dialogues, spans) -> None:
    payload = user_payload(build(scene, cast, dialogues, spans))
    narrator = [d for d in payload["dialogues"] if d["line_id"] == L3]
    assert narrator and narrator[0]["speaker_id"] is None
    assert narrator[0]["speaker_type"] == "NARRATOR"


def test_empty_dialogues_allowed_for_action_only_scene(scene, cast, spans) -> None:
    """无台词场景（纯动作）也允许改编；exactly-once 约束作用于存在的台词。"""
    assert build(scene, cast, [], spans)


# --- exactly-once 语义钉进 prompt，暂停指令不复存在 ---------------------------


def test_exactly_once_rule_is_in_system_message() -> None:
    assert "恰好出现一次" in asset.SYSTEM_MESSAGE
    assert "line_id" in asset.SYSTEM_MESSAGE
    assert "不得漏写、拆分或合并台词" in asset.SYSTEM_MESSAGE


def test_no_pause_instruction_in_system_message() -> None:
    """VS1B §2：模型输出不存在 blocks=[] 暂停路径。"""
    for banned in ("blocks = []", "blocks=[]", "PAUSED", "暂停该 Scene"):
        assert banned not in asset.SYSTEM_MESSAGE


def test_narrator_rule_is_in_system_message() -> None:
    assert "NARRATOR" in asset.SYSTEM_MESSAGE
    assert "INNER_VOICE" in asset.SYSTEM_MESSAGE


# --- 输入护栏：spans 精确覆盖 --------------------------------------------------


def test_rejects_empty_spans(scene, cast, dialogues) -> None:
    with pytest.raises(ValueError):
        asset.build_messages(scene, cast, dialogues, [], target_format="short_drama")


def test_rejects_duplicate_span_ids(scene, cast, dialogues, spans) -> None:
    with pytest.raises(ValueError):
        build(scene, cast, dialogues, [*spans, spans[0]])


def test_rejects_duplicate_scene_span_refs(scene, cast, dialogues, spans) -> None:
    duplicated = scene.model_copy(
        update={"source_span_ids": [*scene.source_span_ids, spans[0].id]}
    )
    with pytest.raises(ValueError, match="Scene.source_span_ids"):
        build(duplicated, cast, dialogues, spans)


def test_rejects_span_outside_scene(scene, cast, dialogues, spans) -> None:
    outsider = make_span(999, "不属于本场")
    with pytest.raises(ValueError):
        build(scene, cast, dialogues, [*spans, outsider])


def test_rejects_incomplete_span_coverage(scene, cast, dialogues, spans) -> None:
    """严格于评审门字面清单（handoff 影响注记）：少传会拉低证据覆盖天花板。"""
    with pytest.raises(ValueError, match="缺失"):
        build(scene, cast, dialogues, spans[:2])


def test_rejects_mixed_source_documents(scene, cast, spans) -> None:
    foreign = SourceSpan(
        id="src:other_doc:0:20",
        document_id="other_doc",
        chapter_index=0,
        paragraph_index=20,
        original_text="其他文档",
        normalized_text="其他文档",
    )
    mixed_scene = scene.model_copy(
        update={"source_span_ids": [*scene.source_span_ids, foreign.id]}
    )
    with pytest.raises(ValueError, match="document_id"):
        build(mixed_scene, cast, [], [*spans, foreign])


# --- 输入护栏：cast 精确覆盖 ---------------------------------------------------


def test_rejects_cast_outside_scene_cast_ids(scene, cast, dialogues, spans) -> None:
    outsider = Character(id="char:proj_golden:0099", canonical_name="局外人")
    with pytest.raises(ValueError):
        build(scene, [*cast, outsider], dialogues, spans)


def test_rejects_incomplete_cast_coverage(scene, dialogues, spans) -> None:
    with pytest.raises(ValueError, match="缺失"):
        asset.build_messages(
            scene, [], dialogues, spans, target_format="short_drama"
        )


def test_rejects_duplicate_cast_entries(scene, cast, dialogues, spans) -> None:
    with pytest.raises(ValueError, match="重复"):
        build(scene, [*cast, cast[0]], dialogues, spans)


def test_rejects_duplicate_scene_cast_refs(scene, cast, dialogues, spans) -> None:
    duplicated = scene.model_copy(update={"cast_ids": [*scene.cast_ids, cast[0].id]})
    with pytest.raises(ValueError, match="Scene.cast_ids"):
        build(duplicated, cast, dialogues, spans)


# --- 输入护栏：台词可进入改编 ---------------------------------------------------


def test_rejects_cross_scene_dialogue(scene, cast, spans) -> None:
    stray = DialogueLine(
        id="line:scene:proj_golden:0009:0001",
        scene_id="scene:proj_golden:0009",
        speaker_id=C1,
        speaker_type=SpeakerType.CHARACTER,
        text="别的场景的台词",
        source_span_ids=[f"src:{DOC}:0:20"],
        evidence_level=EvidenceLevel.E3,
        confidence=0.8,
        review_status=ReviewStatus.APPROVED,
    )
    with pytest.raises(ValueError, match="其他 Scene"):
        build(scene, cast, [stray], spans)


def test_rejects_line_id_encoding_another_scene(scene, cast, dialogues, spans) -> None:
    wrong_id = dialogues[0].model_copy(
        update={"id": "line:scene:proj_golden:0009:0001"}
    )
    with pytest.raises(ValueError, match="line_id 与当前 Scene"):
        build(scene, cast, [wrong_id], spans)


def test_rejects_pending_dialogue(scene, cast, spans) -> None:
    """VS1B §2：PENDING 输入在本地拒绝——暂停属于编排层，零 Provider 调用。"""
    pending = DialogueLine(
        id=L1,
        scene_id=SCENE_ID,
        speaker_id=C2,
        speaker_type=SpeakerType.CHARACTER,
        text="已指派但未清除 review 的台词",
        source_span_ids=[f"src:{DOC}:0:20"],
        evidence_level=EvidenceLevel.E3,
        confidence=0.5,
        review_status=ReviewStatus.PENDING,
    )
    with pytest.raises(ValueError, match="PENDING"):
        build(scene, cast, [pending], spans)


def test_rejects_unknown_speaker_dialogue(scene, cast, spans) -> None:
    """UNKNOWN 守卫独立于 PENDING：即使状态被错误标成 APPROVED 也拒绝。"""
    unknown = DialogueLine(
        id=L1,
        scene_id=SCENE_ID,
        speaker_id=None,
        speaker_type=SpeakerType.UNKNOWN,
        text="不知道是谁说的",
        source_span_ids=[f"src:{DOC}:0:20"],
        evidence_level=EvidenceLevel.E3,
        confidence=0.4,
        review_status=ReviewStatus.APPROVED,
    )
    with pytest.raises(ValueError, match="UNKNOWN"):
        build(scene, cast, [unknown], spans)


def test_rejects_character_line_missing_speaker(scene, cast, spans) -> None:
    """Domain 校验器拦得住正常构造；这里用 model_construct 造畸形单体，验证
    builder 自身防御（防御纵深）。"""
    malformed = DialogueLine.model_construct(
        id=L1,
        scene_id=SCENE_ID,
        speaker_id=None,
        speaker_type=SpeakerType.CHARACTER,
        text="缺 speaker 的台词",
        emotion=None,
        cue_before=None,
        source_span_ids=[f"src:{DOC}:0:20"],
        evidence_level=EvidenceLevel.E3,
        confidence=0.5,
        review_status=ReviewStatus.APPROVED,
    )
    with pytest.raises(ValueError, match="speaker_id"):
        build(scene, cast, [malformed], spans)


def test_rejects_speaker_outside_cast(scene, cast, dialogues, spans) -> None:
    drifted = DialogueLine(
        id=L1,
        scene_id=SCENE_ID,
        speaker_id="char:proj_golden:9999",
        speaker_type=SpeakerType.CHARACTER,
        text="说话人漂移的台词",
        source_span_ids=[f"src:{DOC}:0:20"],
        evidence_level=EvidenceLevel.E3,
        confidence=0.8,
        review_status=ReviewStatus.APPROVED,
    )
    with pytest.raises(ValueError, match="cast_ids"):
        build(scene, cast, [drifted], spans)


def test_rejects_narrator_with_speaker_id(scene, cast, spans) -> None:
    malformed = DialogueLine(
        id=L3,
        scene_id=SCENE_ID,
        speaker_id=C1,
        speaker_type=SpeakerType.NARRATOR,
        text="旁白却带了 speaker",
        source_span_ids=[f"src:{DOC}:0:22"],
        evidence_level=EvidenceLevel.E4,
        confidence=0.8,
        review_status=ReviewStatus.NOT_REQUIRED,
    )
    with pytest.raises(ValueError, match="null"):
        build(scene, cast, [malformed], spans)


def test_rejects_dialogue_with_foreign_span_refs(scene, cast, spans) -> None:
    foreign_ref = DialogueLine(
        id=L1,
        scene_id=SCENE_ID,
        speaker_id=C1,
        speaker_type=SpeakerType.CHARACTER,
        text="引用越界证据的台词",
        source_span_ids=["src:proj_other:0:1"],
        evidence_level=EvidenceLevel.E3,
        confidence=0.8,
        review_status=ReviewStatus.APPROVED,
    )
    with pytest.raises(ValueError, match="本场之外"):
        build(scene, cast, [foreign_ref], spans)


def test_rejects_duplicate_line_ids(scene, cast, dialogues, spans) -> None:
    with pytest.raises(ValueError, match="重复"):
        build(scene, cast, [*dialogues, dialogues[0]], spans)


# --- 输入护栏：project 混用与 target_format -----------------------------------


def test_rejects_mixed_project_entities(spans) -> None:
    foreign_char = "char:proj_other:0001"
    scene = Scene(
        id=SCENE_ID,
        chapter_id="chapter:proj_golden:0001",
        source_span_ids=[s.id for s in spans],
        cast_ids=[C1, foreign_char],
        summary="混入其他 project 的 cast。",
        confidence=0.9,
    )
    cast = [
        Character(id=C1, canonical_name="笹垣润三"),
        Character(id=foreign_char, canonical_name="隔壁项目角色"),
    ]
    with pytest.raises(ValueError, match="project"):
        asset.build_messages(
            scene, cast, [], spans, target_format="short_drama"
        )


def test_rejects_chapter_from_foreign_project(scene, cast, spans) -> None:
    wrong_chapter = scene.model_copy(
        update={"chapter_id": "chapter:proj_other:0001"}
    )
    with pytest.raises(ValueError, match="project"):
        build(wrong_chapter, cast, [], spans)


def test_rejects_dialogue_from_foreign_project(scene, cast, spans) -> None:
    foreign_line = DialogueLine(
        id="line:scene:proj_other:0002:0001",
        scene_id=SCENE_ID,
        speaker_id=C1,
        speaker_type=SpeakerType.CHARACTER,
        text="编号属于其他 project 的台词",
        source_span_ids=[f"src:{DOC}:0:20"],
        evidence_level=EvidenceLevel.E3,
        confidence=0.8,
        review_status=ReviewStatus.APPROVED,
    )
    with pytest.raises(ValueError, match="project"):
        build(scene, cast, [foreign_line], spans)


@pytest.mark.parametrize("bad_format", ["", "   "])
def test_rejects_blank_target_format(scene, cast, dialogues, spans, bad_format) -> None:
    with pytest.raises(ValueError, match="target_format"):
        asset.build_messages(
            scene, cast, dialogues, spans, target_format=bad_format
        )


# --- 错误信息不泄露原文 / prompt / schema -------------------------------------


def test_error_does_not_leak_span_text(scene, cast, dialogues, spans) -> None:
    secret = "绝密原文语句不该出现在异常里"
    outsider = make_span(999, secret)
    with pytest.raises(ValueError) as excinfo:
        build(scene, cast, dialogues, [*spans, outsider])
    assert secret not in str(excinfo.value)


def test_error_does_not_leak_dialogue_text(scene, cast, spans) -> None:
    secret = "另一场戏的机密台词内容"
    stray = DialogueLine(
        id="line:scene:proj_golden:0009:0001",
        scene_id="scene:proj_golden:0009",
        speaker_id=C1,
        speaker_type=SpeakerType.CHARACTER,
        text=secret,
        source_span_ids=[f"src:{DOC}:0:20"],
        evidence_level=EvidenceLevel.E3,
        confidence=0.8,
        review_status=ReviewStatus.APPROVED,
    )
    with pytest.raises(ValueError) as excinfo:
        build(scene, cast, [stray], spans)
    assert secret not in str(excinfo.value)


def test_error_does_not_leak_prompt_or_schema(scene, cast, spans) -> None:
    with pytest.raises(ValueError) as excinfo:
        asset.build_messages(scene, [], [], spans, target_format="short_drama")
    message = str(excinfo.value)
    assert "剧本改编器" not in message
    assert "SCENE_HEADING" not in message
    assert "exactly-once" not in message


# --- 边界：不触网、不读 key、无 transport、无 raw schema ----------------------


def test_no_network_no_api_key_no_provider(
    scene, cast, dialogues, spans, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _forbid_socket(*args: object, **kwargs: object) -> None:
        raise AssertionError("build_messages 不得发起网络请求")

    monkeypatch.setattr(socket, "socket", _forbid_socket)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("LLM_QUALITY_MODEL", raising=False)
    monkeypatch.delenv("LLM_FAST_MODEL", raising=False)

    assert build(scene, cast, dialogues, spans)


def test_module_has_no_transport_imports() -> None:
    source = inspect.getsource(asset)
    for forbidden in ("import openai", "urllib", "requests", "httpx", "socket"):
        assert forbidden not in source


def test_asset_defines_no_raw_schema() -> None:
    """runtime asset 只做消息构造，raw 模型仍以 notes/prompts/*.md 为唯一来源。"""
    assert [name for name in vars(asset) if name.startswith("Raw")] == []


def test_compression_preserves_state_negation_and_identity_without_claiming_a_gate():
    for text in ("物件状态、否定事实、角色身份关系", "前置条件和记录范围",
                 "不能用后段相似事实替代当前时点的状态", "不补写源文没有的因果",
                 "不得只检查 line_id 齐全就视为内容完整"):
        assert text in asset.SYSTEM_MESSAGE

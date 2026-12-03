"""Offline regressions for real segmented-output failures; no paid retries."""
import asyncio
import json
import sqlite3
from copy import deepcopy

import pytest

from packages.agent.screenplay_content import (
    ScreenplayContentError,
    validate_generated_text,
    validate_scene_heading,
)
from packages.agent.screenplay_normalization import RawBlock, RawScreenplayScene
from packages.agent.vs1b import VS1BExecutionError, run_vs1b_one_scene
from packages.domain import TimeOfDay
from tests.agent.test_chapter_generation_storage import setup
from tests.agent.test_chapter_scene_resume import ResumableProvider, generate, load, progress
from tests.agent.test_screenplay_normalization import _context, _normalize, _raw
from tests.agent.test_vs1b import RecordingFakeProvider


@pytest.mark.parametrize("kind", ["ACTION", "DIALOGUE", "SCENE_HEADING", "PARENTHETICAL", "TRANSITION"])
def test_new_replacement_text_rejected_for_every_block_type(kind):
    _, scene, story, spans = _context()
    raw = _raw()
    block = raw.blocks[0] if kind == "SCENE_HEADING" else raw.blocks[1] if kind == "DIALOGUE" else raw.blocks[-1]
    block.block_type = kind
    block.text = "PRIVATE_MARKER 每一\ufffd\ufffd\ufffd项"
    before = raw.model_dump()
    with pytest.raises(ScreenplayContentError, match="^VS1B_GENERATED_REPLACEMENT_CHARACTER$"):
        _normalize(raw, scene, story, spans)
    assert raw.model_dump() == before


@pytest.mark.parametrize("codepoint", [0, 8, 0xD800, 0xDFFF, 0xFFFE, 0xFFFF])
def test_non_exportable_characters_rejected_even_if_in_source(codepoint):
    text = "a" + chr(codepoint)
    with pytest.raises(ScreenplayContentError, match="INVALID_TEXT_CHARACTERS"):
        validate_generated_text(text, cited_texts=[text], transformation="QUOTE")


def test_normal_unicode_and_document_whitespace_preserved():
    validate_generated_text("中文😀 café e\u0301\t\n\r", cited_texts=[], transformation="ADDITION")


@pytest.mark.parametrize("transformation,cited,accepted", [
    ("QUOTE", ["说明：符号�代表替换字符。"], True),
    ("PARAPHRASE", ["符号�代表替换字符"], False),
    ("QUOTE", ["另一个�出现的位置"], False),
    ("QUOTE", [], False),
])
def test_literal_source_replacement_symbol_is_not_a_global_exception(transformation, cited, accepted):
    if accepted:
        validate_generated_text("符号�代表替换字符", cited_texts=cited, transformation=transformation)
    else:
        with pytest.raises(ScreenplayContentError):
            validate_generated_text("符号�代表替换字符", cited_texts=cited, transformation=transformation)


@pytest.mark.parametrize("value,label", [
    ("DAWN", "清晨"), ("DAWN", "黎明"), ("DAWN", "DAWN"),
    ("DAY", "白天"), ("DAY", "日"), ("DAY", "day"),
    ("DUSK", "黄昏"), ("DUSK", "傍晚"), ("DUSK", "DUSK"),
    ("NIGHT", "夜"), ("NIGHT", "夜晚"), ("NIGHT", "NIGHT"),
    ("UNKNOWN", "未知"), ("UNKNOWN", "UNKNOWN"), (None, "时间未知"),
])
def test_heading_time_aliases_and_dash_in_location(value, label):
    _, scene, _, _ = _context()
    scene.time_of_day = TimeOfDay(value) if value else None
    scene.location = "夜上海 - 档案室"
    validate_scene_heading(f"内景 - 夜上海 - 档案室 - {label}", scene)


@pytest.mark.parametrize("expected,actual", [(None, "夜"), ("UNKNOWN", "白天"), ("DAY", "夜"),
                                           ("DAWN", "DAY"), ("DUSK", "NIGHT"), ("NIGHT", "UNKNOWN")])
def test_heading_cannot_invent_change_or_erase_time(expected, actual):
    _, scene, _, _ = _context()
    scene.time_of_day = TimeOfDay(expected) if expected else None
    with pytest.raises(ScreenplayContentError, match="TIME_MISMATCH"):
        validate_scene_heading(f"内景 - ROOM - {actual}", scene)


@pytest.mark.parametrize("heading", ["内景 - ROOM - 白天", "内景 ROOM 白天", "INT. ROOM - DAY", "EXT. ROOM - DAY"])
def test_legacy_heading_formats_without_interior_exterior_claim(heading):
    _, scene, _, _ = _context()
    validate_scene_heading(heading, scene)


@pytest.mark.parametrize("location,time,label", [("旧剧院前厅", "DUSK", "黄昏"),
    ("放映间", "NIGHT", "夜"), (None, None, "未知")])
def test_neutral_heading_uses_only_confirmed_location_and_time(location, time, label):
    _, scene, story, spans = _context()
    scene.location = location
    scene.time_of_day = TimeOfDay(time) if time else None
    raw = _raw()
    raw.blocks[0].text = f"场景 - {location or '地点未知'} - {label}"
    raw.blocks[0].source_span_ids = []
    raw.blocks[0].transformation_type = "ADDITION"
    raw.blocks[0].rationale = "仅格式化已确认元数据，不推断内外景"
    result = _normalize(raw, scene, story, spans)
    assert result.blocks[0].text == raw.blocks[0].text


@pytest.mark.parametrize("heading,code", [
    ("场景 - OTHER - 白天", "LOCATION_MISMATCH"),
    ("场景 - ROOM - 夜", "TIME_MISMATCH"),
    ("场景 - ROOM - 白天\n补写", "FORMAT_INVALID"),
    ("场景内景 - ROOM - 白天", "LOCATION_MISMATCH"),
])
def test_neutral_heading_does_not_bypass_existing_guards(heading, code):
    _, scene, _, _ = _context()
    with pytest.raises(ScreenplayContentError, match=code):
        validate_scene_heading(heading, scene)


@pytest.mark.parametrize("heading,code", [
    ("内景 - OTHER - 白天", "LOCATION_MISMATCH"),
    ("内景 - ROOM - 夜（默认）", "FORMAT_INVALID"),
    ("内景 - ROOM - 似乎白天", "FORMAT_INVALID"),
    ("内景 - ROOM - 白天\n补写", "FORMAT_INVALID"),
    ("无标题", "FORMAT_INVALID"),
])
def test_heading_unparseable_or_wrong_location_fails_closed(heading, code):
    _, scene, _, _ = _context()
    with pytest.raises(ScreenplayContentError, match=code):
        validate_scene_heading(heading, scene)


def test_missing_location_stays_explicitly_unknown_and_duplicate_heading_rejected():
    _, scene, story, spans = _context()
    scene.location = None
    validate_scene_heading("内景 - 地点未知 - 日", scene)
    with pytest.raises(ScreenplayContentError, match="LOCATION_MISMATCH"):
        validate_scene_heading("内景 - 档案室 - 日", scene)
    raw = _raw()
    raw.blocks[0].text = "INT. UNKNOWN - DAY"
    raw.blocks.append(raw.blocks[0].model_copy(deep=True))
    with pytest.raises(ScreenplayContentError, match="POSITION_INVALID"):
        _normalize(raw, scene, story, spans)


def cue_case(opener="“", closer="”", dialogue="先别动。"):
    state, scene, story, spans = _context()
    line = story.dialogues[0]
    line.text = dialogue
    line.cue_before = "林澈对苏晚说："
    source = line.cue_before + opener + dialogue + closer
    spans[0].original_text = spans[0].normalized_text = source
    raw = _raw()
    raw.blocks[1].text = dialogue
    cue = RawBlock(block_type="ACTION", text=line.cue_before + opener,
                   source_span_ids=line.source_span_ids, transformation_type="QUOTE")
    raw.blocks.insert(1, cue)
    return state, scene, story, spans, raw


@pytest.mark.parametrize("pair", [("“", "”"), ("「", "」"), ("『", "』"), ('"', '"'), ("＂", "＂")])
def test_exact_outer_cue_delimiter_only_is_removed_and_normalization_idempotent(pair):
    _, scene, story, spans, raw = cue_case(*pair, dialogue="别动那张写着‘开门’的纸。")
    original = deepcopy((raw, story, spans))
    result = _normalize(raw, scene, story, spans)
    assert result.blocks[1].text == "林澈对苏晚说："
    assert result.blocks[2].text == "别动那张写着‘开门’的纸。"
    assert (raw, story, spans) == original
    replay = RawScreenplayScene(source_scene_id=scene.id, blocks=[RawBlock.model_validate({
        k: v for k, v in b.model_dump(mode="json").items() if k in RawBlock.model_fields
    }) for b in result.blocks])
    assert _normalize(replay, scene, story, spans) == result


@pytest.mark.parametrize("mutation", ["not_adjacent", "no_cue", "not_source_start", "repeated",
                                     "no_closer", "nested_cue", "paraphrase", "two_spans"])
def test_ambiguous_cues_are_not_globally_stripped(mutation):
    _, scene, story, spans, raw = cue_case()
    if mutation == "not_adjacent":
        raw.blocks.insert(2, raw.blocks[-1].model_copy(deep=True))
    elif mutation == "no_cue":
        story.dialogues[0].cue_before = None
    elif mutation == "not_source_start":
        spans[0].normalized_text = "他回想起：" + spans[0].normalized_text
    elif mutation == "repeated":
        spans[0].normalized_text *= 2
    elif mutation == "no_closer":
        spans[0].normalized_text = spans[0].normalized_text[:-1]
    elif mutation == "nested_cue":
        story.dialogues[0].cue_before = "林澈提到‘先别动’后说："
        raw.blocks[1].text = story.dialogues[0].cue_before + "“"
        spans[0].normalized_text = raw.blocks[1].text + story.dialogues[0].text + "”"
    elif mutation == "paraphrase":
        raw.blocks[1].transformation_type = "PARAPHRASE"
    else:
        raw.blocks[1].source_span_ids.append(spans[1].id)
    assert _normalize(raw, scene, story, spans).blocks[1].text == raw.blocks[1].text


@pytest.mark.parametrize("defect,code", [
    ("replacement", "VS1B_GENERATED_REPLACEMENT_CHARACTER"),
    ("time", "VS1B_SCENE_HEADING_TIME_MISMATCH"),
    ("location", "VS1B_SCENE_HEADING_LOCATION_MISMATCH"),
])
def test_content_errors_stop_after_one_call_even_with_a_quote_error(defect, code):
    state, scene, story, spans = _context()
    raw = _raw()
    raw.blocks[1].text = "QUOTE mismatch that would otherwise trigger a repair"
    if defect == "replacement":
        raw.blocks[-1].text = "PRIVATE_MARKER \ufffd"
    elif defect == "time":
        scene.time_of_day = TimeOfDay.UNKNOWN
        raw.blocks[0].text = "内景 - ROOM - 夜"
        raw.blocks[0].source_span_ids = []
        raw.blocks[0].transformation_type = "ADDITION"
        raw.blocks[0].rationale = "PRIVATE_MARKER 按短剧惯例"
    else:
        raw.blocks[0].text = "INT. OTHER - DAY"
    provider = RecordingFakeProvider(raw)
    with pytest.raises(VS1BExecutionError) as error:
        asyncio.run(run_vs1b_one_scene(provider, story, spans, scene_id=scene.id,
                                      state=state, target_format="short_drama"))
    assert error.value.code == code and len(provider.calls) == 1
    assert "PRIVATE_MARKER" not in str(error.value)


class ContentFailureProvider(ResumableProvider):
    def __init__(self, defect):
        super().__init__()
        self.defect = defect

    async def generate_json(self, **kwargs):
        result = await super().generate_json(**kwargs)
        if len(self.calls) == 2:
            if self.defect == "replacement":
                result.blocks.append(RawBlock(block_type="ACTION", text="\ufffd",
                    transformation_type="ADDITION", rationale="test only"))
            elif self.defect == "engineering":
                result.blocks.append(RawBlock(block_type="ACTION", text="【来源说明·非口播】等待复核。",
                    transformation_type="ADDITION", rationale="test only"))
            else:
                result.blocks[0].text = "内景 - 书房 - NIGHT"
        return result


@pytest.mark.asyncio
@pytest.mark.parametrize("defect", ["replacement", "time", "engineering"])
async def test_content_failure_does_not_expose_partial_candidate_and_explicit_resume_is_scoped(tmp_path, defect):
    store, runtime, common = await setup(tmp_path)
    provider = ContentFailureProvider(defect)
    result = await generate(runtime, common, provider)
    assert result["status"] == "FAILED" and len(provider.calls) == 2
    session, revision = load(store, common)
    assert session.generation_result()["candidate"] is None
    assert progress(store, common)["cached_scene_count"] == 1
    assert not session.snapshot()["publication_allowed"]
    good = ResumableProvider()
    blocked = await generate(runtime, common, good, revision=revision, request="no-consent")
    assert blocked["status"] == "FAILED" and not good.calls
    passed = await generate(runtime, common, good, revision=blocked["revision"], request="explicit", retry=True)
    assert passed["status"] == "SUCCEEDED" and good.calls == ["scene:book:0002"]


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", ["replacement", "time"])
async def test_corrupt_cached_content_is_rechecked_before_any_call(tmp_path, mutation):
    from packages.agent.chapter_analysis import fingerprint

    store, runtime, common = await setup(tmp_path)
    await generate(runtime, common, ResumableProvider(fail_at=2))
    with sqlite3.connect(store.path) as db:
        payload = json.loads(db.execute("SELECT payload FROM chapter_scene_checkpoints").fetchone()[0])
        block = payload["screenplay"]["scenes"][0]["blocks"][0]
        block["text"] = "内景 - 书房 - NIGHT" if mutation == "time" else "内景 - 书房\ufffd - DAY"
        db.execute("UPDATE chapter_scene_checkpoints SET payload=?,digest=?", (json.dumps(payload), fingerprint(payload)))
    good = ResumableProvider()
    result = await generate(runtime, common, good, revision=2, request="retry", retry=True)
    assert result["status"] == "FAILED" and good.calls == []


@pytest.mark.asyncio
async def test_content_contract_change_invalidates_reusable_prefix(tmp_path, monkeypatch):
    from packages.agent import screenplay_content

    store, runtime, common = await setup(tmp_path)
    await generate(runtime, common, ResumableProvider(fail_at=2))
    monkeypatch.setattr(screenplay_content, "CONTENT_CONTRACT", "test-new-policy")
    assert progress(store, common)["cached_scene_count"] == 0
    good = ResumableProvider()
    result = await generate(runtime, common, good, revision=2, request="new-policy", retry=True)
    assert result["status"] == "SUCCEEDED" and len(good.calls) == 2

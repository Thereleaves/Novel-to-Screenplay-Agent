"""Lossless, deterministic input hints; never silently align ambiguous material."""

import pytest

from packages.domain import DialogueLine, SourceSpan
from packages.prompts.source_order_plan import build_source_order_plan


def span(text, index=0):
    return SourceSpan(
        id=f"src:doc:0:{index}", document_id="doc", chapter_index=0, paragraph_index=index,
        original_text=text, normalized_text=text,
    )


def line(text, index=1, citations=None, kind="CHARACTER"):
    return DialogueLine(
        id=f"line:scene:demo:0001:{index:04d}", scene_id="scene:demo:0001",
        speaker_id="char:demo:0001" if kind == "CHARACTER" else None,
        speaker_type=kind, text=text, source_span_ids=citations or ["src:doc:0:0"],
        evidence_level="E1", confidence=0.9, review_status="NOT_REQUIRED",
    )


def assert_lossless(plan, spans):
    assert {
        p["source_span_id"]: "".join(s["text"] for s in p["segments"])
        for p in plan["paragraphs"]
    } == {s.id: s.normalized_text for s in spans}


def test_explicit_interleaving_including_inner_voice_preserves_source_and_identity():
    source = span("她放下花瓶，说：“等一下。”花瓶摇了一下。她心想：但愿别倒。")
    lines = [line("等一下。"), line("但愿别倒。", 2, kind="INNER_VOICE")]
    before = [source.model_dump(), *(item.model_dump() for item in lines)]
    plan = build_source_order_plan(lines, [source])
    assert plan["unanchored_lines"] == []
    assert plan["paragraphs"][0]["segments"] == [
        {"kind": "SOURCE_TEXT", "line_id": None, "text": "她放下花瓶，说：“"},
        {"kind": "INPUT_LINE", "line_id": lines[0].id, "text": "等一下。"},
        {"kind": "SOURCE_TEXT", "line_id": None, "text": "”花瓶摇了一下。她心想："},
        {"kind": "INPUT_LINE", "line_id": lines[1].id, "text": "但愿别倒。"},
    ]
    assert_lossless(plan, [source])
    assert before == [source.model_dump(), *(item.model_dump() for item in lines)]


@pytest.mark.parametrize("sources", [[span("走吧。走吧。")], [span("走吧。"), span("走吧。", 1)]])
def test_repeated_text_abstains_even_when_only_one_span_is_cited(sources):
    plan = build_source_order_plan([line("走吧。")], sources)
    assert plan["unanchored_lines"] == [{
        "line_id": "line:scene:demo:0001:0001", "reason": "NO_UNIQUE_EXACT_CITED_MATCH",
    }]
    assert all(s["kind"] == "SOURCE_TEXT" for p in plan["paragraphs"] for s in p["segments"])
    assert_lossless(plan, sources)


@pytest.mark.parametrize("texts", [["ABCD", "BC"], ["ABC", "CDE"], ["ABC", "ABC"]])
def test_all_overlapping_or_duplicate_line_claims_abstain(texts):
    source = span("ABCDE")
    lines = [line(text, i) for i, text in enumerate(texts, 1)]
    plan = build_source_order_plan(lines, [source])
    assert len(plan["unanchored_lines"]) == 2
    assert {item["reason"] for item in plan["unanchored_lines"]} == {"OVERLAPPING_MATCH"}
    assert_lossless(plan, [source])


def test_adjacent_boundaries_are_not_overlaps():
    source = span("ABCD")
    plan = build_source_order_plan([line("AB"), line("CD", 2)], [source])
    assert plan["unanchored_lines"] == []
    assert [s["kind"] for s in plan["paragraphs"][0]["segments"]] == ["INPUT_LINE", "INPUT_LINE"]
    assert_lossless(plan, [source])


@pytest.mark.parametrize("text", ["不存在。", "门开了。", "门 开了!", ""])
def test_missing_whitespace_or_punctuation_difference_is_not_guessed(text):
    source = span(" 门 开了。\n")
    if not text:
        # The canonical model allows whitespace but not an empty string.
        text = "\t"
    plan = build_source_order_plan([line(text)], [source])
    assert len(plan["unanchored_lines"]) == 1
    assert_lossless(plan, [source])


def test_unique_but_uncited_occurrence_cannot_anchor():
    sources = [span("门开了。"), span("无关段落。", 1)]
    plan = build_source_order_plan([line("门开了。", citations=[sources[1].id])], sources)
    assert len(plan["unanchored_lines"]) == 1
    assert_lossless(plan, sources)


def test_input_permutation_does_not_change_source_order():
    sources = [span("起点。", 2), span("终点。", 10)]
    lines = [line("终点。", 1, [sources[1].id]), line("起点。", 2, [sources[0].id])]
    first = build_source_order_plan(lines, sources)
    assert first == build_source_order_plan(lines[::-1], sources[::-1])
    assert first["paragraphs"][0]["segments"][0]["line_id"] == lines[1].id
    assert_lossless(first, sources)


def test_empty_and_whitespace_only_source_are_not_lost():
    sources = [span(""), span(" \n\t", 1)]
    plan = build_source_order_plan([], sources)
    assert_lossless(plan, sources)
    assert len(plan["paragraphs"]) == 2


def test_overlapping_occurrences_of_one_text_are_ambiguous():
    source = span("aaaaa")
    plan = build_source_order_plan([line("aaa")], [source])
    assert len(plan["unanchored_lines"]) == 1
    assert_lossless(plan, [source])


@pytest.mark.parametrize("cue", [
    "许宁说：", "许宁对另外两人说：", "黑暗里有人说：",
    "周岑看清锁扣，对另外两人说：", "她低声问：",
    "她转身说：", "她没有说：", "纸上写着许宁说：",
])
def test_speech_cues_remain_lossless_input_not_automatic_cleanup(cue):
    source = span(cue + "“先别动箱子。”")
    dialogue = line("先别动箱子。")
    before = source.model_dump(), dialogue.model_dump()
    plan = build_source_order_plan([dialogue], [source])
    assert_lossless(plan, [source])
    assert plan["paragraphs"][0]["segments"][0]["text"] == cue + "“"
    assert plan["unanchored_lines"] == []
    assert before == (source.model_dump(), dialogue.model_dump())

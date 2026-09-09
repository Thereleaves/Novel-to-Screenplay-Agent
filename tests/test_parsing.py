"""文本解析单测（成员 C）。"""
from packages.infra.parsing import (
    count_hanzi,
    detect_chapters,
    normalize_text,
    parse_text,
    parse_txt_bytes,
    split_paragraphs,
)


def test_normalize_text_line_endings_and_space():
    raw = "第一段。\r\n\r\n　第二段　内文\r\n"
    out = normalize_text(raw)
    assert "\r" not in out
    assert "　" not in out  # 全角空格 → 半角
    assert "第二段 内文" in out


def test_normalize_text_collapses_blank_lines():
    raw = "甲\n\n\n\n乙"
    out = normalize_text(raw)
    assert out == "甲\n\n乙"


def test_split_paragraphs_blank_line():
    assert split_paragraphs("甲\n\n乙\n\n丙") == ["甲", "乙", "丙"]


def test_split_paragraphs_line_based_fallback():
    assert split_paragraphs("甲\n乙\n丙") == ["甲", "乙", "丙"]


def test_detect_chapters():
    paras = ["第一章 初遇", "两人见面。", "第二章 分别", "两人告别。"]
    chapters = detect_chapters(paras)
    assert [c.index for c in chapters] == [1, 2]
    assert chapters[0].title == "初遇"
    assert chapters[0].start_paragraph == 1
    assert chapters[0].end_paragraph == 3


def test_detect_chapters_no_heading_single_chapter():
    chapters = detect_chapters(["第一段。", "第二段。"])
    assert len(chapters) == 1
    assert chapters[0].index == 1


def test_parse_text_span_ids_and_chapter_mapping():
    text = "第一章 初遇\n\n林澈和苏晚在巷口相遇。\n\n第二章 分别\n\n两人告别。"
    doc = parse_text(text, document_id="doc_01")
    assert doc.document_id == "doc_01"
    assert len(doc.spans) == 4
    assert doc.spans[0].id == "src:doc_01:0:0"
    assert doc.spans[1].id == "src:doc_01:0:1"
    assert doc.spans[2].id == "src:doc_01:1:2"
    assert doc.spans[3].id == "src:doc_01:1:3"
    assert len(doc.chapters) == 2


def test_parse_text_original_vs_normalized_preserved():
    # original 保留原始空白，normalized 去除多余空白
    doc = parse_text("第一章 测\n\n这是　一段  。", document_id="x")
    span = doc.spans[1]
    assert "　" in span.original_text
    assert "　" not in span.normalized_text


def test_parse_txt_bytes_utf8_and_gb18030():
    content = "第一章 测试\n\n内容段落。"
    doc_utf8 = parse_txt_bytes(content.encode("utf-8"), filename="a.txt")
    doc_gb = parse_txt_bytes(content.encode("gb18030"), filename="a.txt")
    assert doc_utf8.spans[1].normalized_text == "内容段落。"
    assert doc_gb.spans[1].normalized_text == "内容段落。"


def test_source_hash_stable():
    a = parse_text("相同内容。", document_id="x")
    b = parse_text("相同内容。", document_id="x")
    assert a.source_hash == b.source_hash


def test_count_hanzi_counts_cjk_only():
    assert count_hanzi("林澈和苏晚") == 5
    assert count_hanzi("第一章 初遇。") == 5  # 标点/空格不计
    assert count_hanzi("abc 123 ——") == 0


def test_detect_chapters_numeric_only_is_known_limitation():
    # 已知限制：纯数字分节（如「1.」「12」）不识别为章节，整体视为单章
    chapters = detect_chapters(["1. 场景一", "2. 场景二"])
    assert len(chapters) == 1
    assert chapters[0].title is None

"""docx 解析专用测试（成员 C）：字节流 → NormalizedDocument → SourceSpan。"""
from __future__ import annotations

from io import BytesIO

import docx

from packages.infra.parsing import parse_docx_bytes


def _make_docx(paragraphs: list[str]) -> bytes:
    document = docx.Document()
    for p in paragraphs:
        document.add_paragraph(p)
    buf = BytesIO()
    document.save(buf)
    return buf.getvalue()


def test_parse_docx_paragraphs_to_spans():
    data = _make_docx(["第一章 初遇", "林澈和苏晚在巷口相遇。"])
    doc = parse_docx_bytes(data, filename="ch1.docx", document_id="doc_01")

    assert doc.document_id == "doc_01"
    assert len(doc.spans) == 2
    assert doc.spans[0].normalized_text == "第一章 初遇"
    assert doc.spans[1].normalized_text == "林澈和苏晚在巷口相遇。"
    # 章节标题被识别为第一章，正文段落映射到 chapter_index=0
    assert len(doc.chapters) == 1
    assert doc.chapters[0].title == "初遇"
    assert doc.spans[0].id == "src:doc_01:0:0"


def test_parse_docx_blank_line_splits_paragraphs():
    # docx 中的空段落等价于空行，应被切成独立段落
    data = _make_docx(["甲", "", "乙"])
    doc = parse_docx_bytes(data, filename="ch1.docx", document_id="doc_02")

    assert [s.normalized_text for s in doc.spans] == ["甲", "乙"]


def test_parse_docx_empty_document():
    data = _make_docx([])
    doc = parse_docx_bytes(data, filename="empty.docx", document_id="doc_03")

    assert doc.spans == []
    assert doc.text == ""

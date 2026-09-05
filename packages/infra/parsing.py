"""文本解析：原始文件 → NormalizedDocument → SourceSpan（成员 C 负责）。

职责范围（分工文档「成员 C」一节）：txt/docx → NormalizedDocument → SourceSpan。

设计要点（工程文档 6.1）：
- 统一换行、编码、空白与章节标题，保留段落边界。
- 每个自然段切成稳定 SourceSpan，ID 形如
  ``src:{document_id}:{chapter_index}:{paragraph_index}``，
  其中 chapter_index / paragraph_index 均为 0-based、不补零（对齐成员 A 的
  Domain Schema v0.1）。
- 同一 source_version 内 SourceSpan 保持不变，供后续证据链引用。

契约说明：SourceSpan 属于契约 1（Domain Schema），字段与 ID 规则已对齐
packages/domain/models.py 中的 SourceSpan v0.1；待 packages.domain 合入 main 后，
本模块改为直接 import，删除本地重复定义。NormalizedDocument / Chapter 为成员 C
的 infra 私有类型（解析中间产物），不进共享契约，归属待 A 确认。
"""
from __future__ import annotations

import hashlib
import re

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SourceSpan(BaseModel):
    """一个自然段的最小不可变切片，剧本块与台词据此回溯源文。

    字段与 ID 规则对齐成员 A 的 Domain Schema v0.1（packages.domain.SourceSpan）：
    单 key ``id``，0-based 不补零。待 domain 合入后删除本定义、改为 import。
    """

    model_config = ConfigDict(extra="forbid")

    id: str
    document_id: str
    chapter_index: int
    paragraph_index: int
    original_text: str
    normalized_text: str

    @model_validator(mode="after")
    def validate_id(self) -> "SourceSpan":
        expected = f"src:{self.document_id}:{self.chapter_index}:{self.paragraph_index}"
        if self.id != expected:
            raise ValueError(f"id must equal {expected!r}")
        return self


class Chapter(BaseModel):
    """章节边界（1-based，start 含 / end 不含）。"""

    index: int
    title: str | None = None
    start_paragraph: int
    end_paragraph: int


class NormalizedDocument(BaseModel):
    """清洗后的文档：段落切片 + 章节边界 + 内容哈希。"""

    document_id: str
    source_hash: str
    title: str | None = None
    spans: list[SourceSpan] = Field(default_factory=list)
    chapters: list[Chapter] = Field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n\n".join(s.normalized_text for s in self.spans)


# ---- 归一化 ----

_ZERO_WIDTH_CHARS = "​‌‍﻿"

_CHAPTER_RE = re.compile(
    r"^\s*(?:"
    r"第\s*[0-9零一二三四五六七八九十百千万两]+\s*[章节卷回部集]"
    r"|Chapter\s+\d+"
    r"|序章|序言|楔子|引子|前言|尾声|终章|番外"
    r")\s*[：:.]?\s*(.*)$"
)


def normalize_text(text: str) -> str:
    """把散乱段落归一化为稳定文本。

    只做无损/低风险操作：去掉 BOM 与零宽字符、统一换行、全角空格转半角、
    折叠多余空行、去行尾空白。不改变引号等正文内容（引号归一化见
    :func:`normalize_quotes`，默认不启用，需针对 golden fixtures 调优）。
    """
    for ch in _ZERO_WIDTH_CHARS:
        text = text.replace(ch, "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("　", " ")
    text = re.sub(r"\n[ \t]*\n[ \t]*(?:\n[ \t]*)+", "\n\n", text)
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    return text.strip()


def normalize_quotes(text: str) -> str:
    """启发式引号归一化：直/全角引号 → 中文弯引号。

    使用开合状态机，无法处理嵌套引号与英文撇号（如 don't），
    因此默认不参与 normalize_text，需针对具体文本调优后由调用方显式启用。
    """
    out: list[str] = []
    dq_open = True
    sq_open = True
    for ch in text:
        if ch in ('"', "＂"):
            out.append("“" if dq_open else "”")
            dq_open = not dq_open
        elif ch in ("'", "＇"):
            out.append("‘" if sq_open else "’")
            sq_open = not sq_open
        else:
            out.append(ch)
    return "".join(out)


def split_paragraphs(text: str) -> list[str]:
    """按空行（优先）或单行（无空行时）切分段落。"""
    stripped = text.strip("\n ")
    if not stripped:
        return []
    if "\n\n" in stripped:
        parts = re.split(r"\n[ \t]*\n", stripped)
    else:
        parts = stripped.split("\n")
    return [p.strip() for p in parts if p.strip()]


def detect_chapters(paragraphs: list[str]) -> list[Chapter]:
    """识别章节标题并返回章节边界。无标题时整个文档视为一章。"""
    chapters: list[Chapter] = []
    current_index = 1
    current_title: str | None = None
    current_start = 1  # 1-based
    for i, p in enumerate(paragraphs, start=1):
        m = _CHAPTER_RE.match(p)
        if m and len(p) <= 40:  # 章节标题通常较短
            if current_start < i:
                chapters.append(
                    Chapter(
                        index=current_index,
                        title=current_title,
                        start_paragraph=current_start,
                        end_paragraph=i,
                    )
                )
                current_index += 1
            current_title = (m.group(1) or p).strip()
            current_start = i
    if current_start <= len(paragraphs):
        chapters.append(
            Chapter(
                index=current_index,
                title=current_title,
                start_paragraph=current_start,
                end_paragraph=len(paragraphs) + 1,
            )
        )
    return chapters


def make_document_id(filename: str, text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", filename or "doc").strip("_").lower() or "doc"
    h = hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]
    return f"{slug[:24]}_{h}"


def build_document(
    *,
    document_id: str,
    raw_text: str,
    filename: str,
    title: str | None = None,
) -> NormalizedDocument:
    """由原始文本构造 NormalizedDocument。"""
    raw = raw_text.replace("\r\n", "\n").replace("\r", "\n").replace("﻿", "")
    raw_paragraphs = split_paragraphs(raw)
    norm_paragraphs = [normalize_text(p) for p in raw_paragraphs]
    chapters = detect_chapters(norm_paragraphs)

    chap_of: dict[int, int] = {}
    for c in chapters:
        for pi in range(c.start_paragraph, c.end_paragraph):
            chap_of[pi] = c.index

    spans = [
        SourceSpan(
            id=f"src:{document_id}:{chap_of.get(i, 1) - 1}:{i - 1}",
            document_id=document_id,
            chapter_index=chap_of.get(i, 1) - 1,
            paragraph_index=i - 1,
            original_text=raw_paragraphs[i - 1],
            normalized_text=norm_paragraphs[i - 1],
        )
        for i in range(1, len(raw_paragraphs) + 1)
    ]

    source_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return NormalizedDocument(
        document_id=document_id,
        source_hash=source_hash,
        title=title,
        spans=spans,
        chapters=chapters,
    )


def detect_encoding(data: bytes) -> str:
    """检测文本编码。

    优先确定性路径（BOM → 严格 UTF-8 → GB18030 → big5），
    最后才用 charset-normalizer 兜底。charset-normalizer 对 GBK/GB2312
    偶发误判为 EUC-KR（韩文），因此不作为主判据。
    """
    # 1. BOM
    if data.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    if data.startswith(b"\xff\xfe"):
        return "utf-16-le"
    if data.startswith(b"\xfe\xff"):
        return "utf-16-be"
    # 2. 严格 UTF-8（现代网文主流）
    try:
        data.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        pass
    # 3. GB18030（覆盖 GBK / GB2312）
    try:
        data.decode("gb18030")
        return "gb18030"
    except UnicodeDecodeError:
        pass
    # 4. big5（繁体）
    try:
        data.decode("big5")
        return "big5"
    except UnicodeDecodeError:
        pass
    # 5. charset-normalizer 兜底
    try:
        from charset_normalizer import from_bytes

        best = from_bytes(data).best()
        if best is not None and best.encoding:
            return best.encoding
    except Exception:
        pass
    return "utf-8"


def parse_text(
    text: str,
    *,
    filename: str = "pasted.txt",
    document_id: str | None = None,
    title: str | None = None,
) -> NormalizedDocument:
    """解析纯文本字符串。"""
    doc_id = document_id or make_document_id(filename, text)
    return build_document(document_id=doc_id, raw_text=text, filename=filename, title=title)


def parse_txt_bytes(
    data: bytes,
    *,
    filename: str = "novel.txt",
    document_id: str | None = None,
) -> NormalizedDocument:
    """解析 txt/md 字节流（自动检测编码）。"""
    encoding = detect_encoding(data)
    raw = data.decode(encoding, errors="replace")
    return parse_text(raw, filename=filename, document_id=document_id)


def parse_docx_bytes(
    data: bytes,
    *,
    filename: str = "novel.docx",
    document_id: str | None = None,
) -> NormalizedDocument:
    """解析 docx 字节流（抽取段落文本）。"""
    from io import BytesIO

    import docx

    document = docx.Document(BytesIO(data))
    parts = [p.text for p in document.paragraphs]
    return parse_text("\n".join(parts), filename=filename, document_id=document_id)


def parse_file(
    data: bytes,
    *,
    filename: str,
    document_id: str | None = None,
) -> NormalizedDocument:
    """按扩展名分派解析。P0 仅支持 txt/md/docx。"""
    ext = (filename or "").rsplit(".", 1)[-1].lower() if "." in (filename or "") else ""
    if ext in ("txt", "md", "text", ""):
        return parse_txt_bytes(data, filename=filename, document_id=document_id)
    if ext == "docx":
        return parse_docx_bytes(data, filename=filename, document_id=document_id)
    raise ValueError(f"暂不支持的文件格式: {ext}（P0 仅支持 txt/docx）")

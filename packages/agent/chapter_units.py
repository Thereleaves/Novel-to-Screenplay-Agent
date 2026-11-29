"""Opt-in paragraph-boundary analysis units; never rewrite SourceSpan identities.

This is deterministic batching, not semantic scene segmentation. Oversized atomic
paragraph/quotation groups are rejected rather than cut or silently truncated.
"""
from __future__ import annotations

from dataclasses import dataclass

from packages.domain import SourceSpan

VERSION = "paragraph-boundaries-v1"
_PAIRS = {"“": "”", "‘": "’", "「": "」", "『": "』"}
_SYMMETRIC = {'"', '＂'}


@dataclass(frozen=True)
class ChapterUnit:
    chapter_index: int
    part_index: int
    part_count: int
    source_span_ids: tuple[str, ...]
    normalized_chars: int

    def chapter_id(self, project_id: str) -> str:
        base = f"chapter:{project_id}:{self.chapter_index + 1:04d}"
        return base if self.part_count == 1 else f"{base}:part:{self.part_index + 1:04d}"

    def metadata(self, project_id: str) -> dict:
        return {"chapter_index": self.chapter_index, "part_index": self.part_index,
                "part_count": self.part_count, "chapter_id": self.chapter_id(project_id),
                "source_span_ids": list(self.source_span_ids), "normalized_chars": self.normalized_chars}


def _scan_quote_groups(spans: list[SourceSpan], *, continuation: bool) -> list[list[SourceSpan]]:
    stack: list[str] = []
    groups, current = [], []
    for span in spans:
        current.append(span)
        escaped = False
        text = span.normalized_text
        # Literary multi-paragraph quotations can repeat the opening mark at
        # each paragraph. Only the first non-space mark at outer depth one can
        # continue it; the whole group still needs a matching final close and
        # remains atomic. Never modify text, infer a speaker, or close a quote.
        first = len(text) - len(text.lstrip())
        for index, char in enumerate(text):
            if escaped:
                escaped = False
                continue
            if char == "\\":
                escaped = True
                continue
            if char in _PAIRS:
                if not (continuation and index == first and len(stack) == 1
                        and stack[0] == _PAIRS[char]):
                    stack.append(_PAIRS[char])
            elif char in _PAIRS.values():
                if not stack or stack.pop() != char:
                    raise ValueError("CHAPTER_QUOTE_BOUNDARY_AMBIGUOUS")
            elif char in _SYMMETRIC:
                if stack and stack[-1] == char:
                    stack.pop()
                else:
                    stack.append(char)
        if not stack:
            groups.append(current)
            current = []
    if stack:
        raise ValueError("CHAPTER_QUOTE_BOUNDARY_AMBIGUOUS")
    return groups


def _quote_groups(spans: list[SourceSpan]) -> list[list[SourceSpan]]:
    # Preserve every previously valid grouping (including same-mark nesting).
    # Only retry a failed strict scan; no retry for oversized atomic groups.
    try:
        return _scan_quote_groups(spans, continuation=False)
    except ValueError as exc:
        if str(exc) != 'CHAPTER_QUOTE_BOUNDARY_AMBIGUOUS':
            raise
        return _scan_quote_groups(spans, continuation=True)


def plan_chapter_units(spans: list[SourceSpan], *, max_chars: int,
                       split_long_chapters: bool = False) -> tuple[ChapterUnit, ...]:
    if type(max_chars) is not int or max_chars <= 0:
        raise ValueError("INVALID_CHAPTER_BUDGET")
    if type(split_long_chapters) is not bool:
        raise ValueError("INVALID_CHAPTER_SPLIT_FLAG")
    if (not spans or len({s.document_id for s in spans}) != 1
            or len({s.id for s in spans}) != len(spans)
            or [(s.chapter_index, s.paragraph_index) for s in spans]
            != sorted({(s.chapter_index, s.paragraph_index) for s in spans})):
        raise ValueError("INVALID_ORDERED_SOURCE")

    def size(group):
        return len("\n\n".join(s.normalized_text for s in group))

    units = []
    for chapter in sorted({s.chapter_index for s in spans}):
        source = [s for s in spans if s.chapter_index == chapter]
        batches = [source]
        if size(source) > max_chars:
            if not split_long_chapters:
                raise ValueError("CHAPTER_TOO_LARGE_FOR_EXPERIMENT")
            batches, current = [], []
            for group in _quote_groups(source):
                if size(group) > max_chars:
                    raise ValueError("CHAPTER_ATOMIC_GROUP_TOO_LARGE")
                if current and size([*current, *group]) > max_chars:
                    batches.append(current)
                    current = []
                current.extend(group)
            if current:
                batches.append(current)
        for part, batch in enumerate(batches):
            units.append(ChapterUnit(chapter, part, len(batches), tuple(s.id for s in batch), size(batch)))
    return tuple(units)

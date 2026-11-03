"""Lossless source segmentation around unambiguous canonical input lines.

This is prompt context, not generated screenplay or a semantic alignment oracle.
No fuzzy matching, speaker inference, source rewriting, IDs or model calls.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from packages.domain import DialogueLine, SourceSpan


@dataclass(frozen=True)
class _Match:
    line_id: str
    span_id: str
    start: int
    end: int


def build_source_order_plan(
    dialogues: Sequence[DialogueLine], source_spans: Sequence[SourceSpan],
) -> dict[str, object]:
    """Annotate exact unique non-overlapping occurrences; retain all source text.

    Caller supplies a validated single-scene context. Unlike QUOTE validation,
    this optional aid requires exact whitespace too, preserving slice offsets.
    Missing/repeated/overlapping matches are explicit and never force-aligned.
    """
    spans = sorted(source_spans, key=lambda span: (span.chapter_index, span.paragraph_index))
    matches: list[_Match] = []
    unresolved: dict[str, str] = {}
    for line in sorted(dialogues, key=lambda item: item.id):
        found: list[_Match] = []
        if line.text:
            for span in spans:
                start = span.normalized_text.find(line.text)
                while start >= 0:
                    found.append(_Match(line.id, span.id, start, start + len(line.text)))
                    if len(found) > 1:
                        break
                    start = span.normalized_text.find(line.text, start + 1)
                if len(found) > 1:
                    break
        if len(found) == 1 and found[0].span_id in line.source_span_ids:
            matches.append(found[0])
        else:
            unresolved[line.id] = "NO_UNIQUE_EXACT_CITED_MATCH"

    # Reject every member of an overlap, not whichever one happened to be last.
    for i, match in enumerate(matches):
        for other in matches[i + 1:]:
            if (match.span_id == other.span_id
                    and match.start < other.end and other.start < match.end):
                unresolved[match.line_id] = "OVERLAPPING_MATCH"
                unresolved[other.line_id] = "OVERLAPPING_MATCH"

    paragraphs = []
    for span in spans:
        segments = []
        cursor = 0
        ordered = sorted(
            (item for item in matches if item.span_id == span.id and item.line_id not in unresolved),
            key=lambda item: item.start,
        )
        for match in ordered:
            if cursor < match.start:
                segments.append({
                    "kind": "SOURCE_TEXT", "line_id": None,
                    "text": span.normalized_text[cursor:match.start],
                })
            segments.append({
                "kind": "INPUT_LINE", "line_id": match.line_id,
                "text": span.normalized_text[match.start:match.end],
            })
            cursor = match.end
        if cursor < len(span.normalized_text) or not segments:
            segments.append({
                "kind": "SOURCE_TEXT", "line_id": None,
                "text": span.normalized_text[cursor:],
            })
        paragraphs.append({"source_span_id": span.id, "segments": segments})
    return {
        "scope": "EXACT_INPUT_LINE_BOUNDARIES_ONLY_NOT_SEMANTIC_CERTIFICATION",
        "paragraphs": paragraphs,
        "unanchored_lines": [
            {"line_id": line_id, "reason": reason} for line_id, reason in sorted(unresolved.items())
        ],
    }

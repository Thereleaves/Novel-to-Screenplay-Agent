"""Conservative source-text order checks, not semantic or causal validation.

Only unique exact anchors in one document are comparable. Unbound ACTIONs use
sentence-sized excerpts (not common words); bound lines use their canonical
identity. Unknown alignment is reported, never guessed or silently certified.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from packages.domain import (
    CanonicalScreenplay,
    ScreenplayBlockType,
    SourceSpan,
    StoryStructure,
    ValidationIssue,
    ValidationReport,
    ValidationSeverity,
)

_SENTENCES = re.compile(r"[^。！？!?]+[。！？!?]+|[^。！？!?]+$")
_QUOTES = '“”「」『』"'
_LEFT_BOUNDARIES = set("。！？!?" + _QUOTES)
_SENTENCE_ENDINGS = set("。！？!?")
_MIN_ACTION_LETTERS = 8
_OPEN_QUOTES = '“「『"'


def _fingerprint(text: str) -> str:
    return "".join(text.split())


@dataclass(frozen=True)
class _Anchor:
    block_id: str
    start: tuple[int, int, int]
    end: tuple[int, int, int]


def _locate(
    text: str,
    *,
    block_id: str,
    cited: set[str],
    sources: Sequence[tuple[SourceSpan, str]],
    action: bool,
    cue_boundaries: set[tuple[int, int, int]] | None = None,
) -> _Anchor | None:
    if not text or (
        action
        and (
            text[-1] not in _SENTENCE_ENDINGS | {"：", ":"}
            or sum(char.isalnum() for char in text) < _MIN_ACTION_LETTERS
        )
    ):
        return None
    # Count *all* scene occurrences, including overlapping ones and uncited
    # paragraphs. Narrow citations must not hide a repeated/ambiguous excerpt.
    matches: list[tuple[SourceSpan, int, str]] = []
    for span, source in sources:
        offset = source.find(text)
        while offset >= 0:
            matches.append((span, offset, source))
            if len(matches) > 1:
                return None
            offset = source.find(text, offset + 1)
    if not matches:
        return None
    span, offset, source = matches[0]
    if span.id not in cited:
        return None
    if action and offset > 0 and source[offset - 1] not in _LEFT_BOUNDARIES:
        return None
    prefix = (span.chapter_index, span.paragraph_index)
    # A colon is not a sentence terminator. Accept only a complete prefix
    # ending exactly at the opening quote of a uniquely located input line.
    if (action and text[-1] in {"：", ":"}
            and (*prefix, offset + len(text)) not in (cue_boundaries or set())):
        return None
    return _Anchor(block_id, (*prefix, offset), (*prefix, offset + len(text)))


def validate_source_order(
    *,
    source_spans: Sequence[SourceSpan],
    structure: StoryStructure,
    screenplay: CanonicalScreenplay,
) -> ValidationReport:
    """Reject proven disjoint-anchor inversions; expose incomplete coverage.

    Does not infer event time, align synonyms, compare different documents, or
    reorder any content. Overlapping intervals do not prove a reversal. Headings,
    parentheticals and transitions are outside this narrow narrative-body check.
    """
    issues: list[ValidationIssue] = []
    spans_by_id = {span.id: span for span in source_spans}
    scenes_by_id = {scene.id: scene for scene in structure.scenes}
    lines_by_id = {line.id: line for line in structure.dialogues}

    for output_scene in screenplay.scenes:
        scene = scenes_by_id.get(output_scene.source_scene_id)
        selected = (
            [spans_by_id[key] for key in scene.source_span_ids if key in spans_by_id]
            if scene
            else []
        )
        comparable = bool(selected) and len({span.document_id for span in selected}) == 1
        comparable = comparable and len(
            {(span.chapter_index, span.paragraph_index) for span in selected}
        ) == len(selected)
        sources = [(span, _fingerprint(span.normalized_text)) for span in selected]
        cue_boundaries: set[tuple[int, int, int]] = set()
        if comparable:
            for line in structure.dialogues:
                if line.scene_id != scene.id:
                    continue
                located = _locate(
                    _fingerprint(line.text), block_id="", cited=set(line.source_span_ids),
                    sources=sources, action=False,
                )
                if located is None or located.start[2] == 0:
                    continue
                for span, text in sources:
                    if (span.chapter_index, span.paragraph_index) != located.start[:2]:
                        continue
                    opening = located.start[2] - 1
                    if text[opening] in _OPEN_QUOTES:
                        cue_boundaries.add((*located.start[:2], opening))
        anchors: list[_Anchor] = []
        unknown: list[str] = []
        for block in output_scene.blocks:
            if block.block_type not in {ScreenplayBlockType.ACTION, ScreenplayBlockType.DIALOGUE}:
                continue
            if not comparable:
                unknown.append(block.id)
                continue
            cited = set(block.source_span_ids)
            if block.line_id is not None:
                line = lines_by_id.get(block.line_id)
                anchor = _locate(
                    _fingerprint(line.text) if line else "",
                    block_id=block.id,
                    cited=cited & set(line.source_span_ids) if line else set(),
                    sources=sources,
                    action=False,
                )
                if anchor is not None:
                    anchors.append(anchor)
                # The identity of a rewritten line can anchor its position, but
                # its generated wording is not thereby semantically checked.
                if anchor is None or _fingerprint(block.text) != _fingerprint(line.text):
                    unknown.append(block.id)
                continue

            fragments = [
                match.group().strip(_QUOTES)
                for match in _SENTENCES.finditer(_fingerprint(block.text))
            ]
            fragments = [fragment for fragment in fragments if fragment]
            if not fragments:
                unknown.append(block.id)
            for fragment in fragments:
                anchor = _locate(
                    fragment,
                    block_id=block.id,
                    cited=cited,
                    sources=sources,
                    action=True,
                    cue_boundaries=cue_boundaries,
                )
                if anchor is None:
                    unknown.append(block.id)
                else:
                    anchors.append(anchor)

        latest: _Anchor | None = None
        for anchor in anchors:
            if latest is not None and anchor.end <= latest.start:
                issues.append(
                    ValidationIssue(
                        issue_code="SOURCE_ORDER_INVERSION",
                        severity=ValidationSeverity.ERROR,
                        message="Unique cited source excerpts appear in reverse narrative order.",
                        affected_ids=list(dict.fromkeys([latest.block_id, anchor.block_id])),
                        repairable=False,
                    )
                )
            if latest is None or anchor.start > latest.start:
                latest = anchor

        if unknown:
            issues.append(
                ValidationIssue(
                    issue_code="SOURCE_ORDER_PARTIAL",
                    severity=ValidationSeverity.WARNING,
                    message="Some narrative text could not be uniquely aligned; its order is unchecked.",
                    affected_ids=list(dict.fromkeys(unknown)),
                    repairable=False,
                )
            )
        issues.append(
            ValidationIssue(
                issue_code="SOURCE_ORDER_SCOPE_LIMITED",
                severity=ValidationSeverity.INFO,
                message=(
                    f"Compared {len(anchors)} exact source anchors for disjoint inversions only; "
                    "headings/parentheticals/transitions, overlapping excerpts and semantic/causal "
                    "fidelity are not certified. A passed report is not full narrative approval."
                ),
                affected_ids=[output_scene.id],
                repairable=False,
            )
        )
    return ValidationReport(issues=issues)

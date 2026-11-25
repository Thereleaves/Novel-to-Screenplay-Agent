"""Lossless source segmentation around unambiguous canonical input lines.

This is prompt context, not generated screenplay or a semantic alignment oracle.
No fuzzy matching, speaker inference, source rewriting, IDs or model calls.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from packages.domain import Character, DialogueLine, SourceSpan, SpeakerType


def build_required_recipient_cues(
    dialogues: Sequence[DialogueLine], source_spans: Sequence[SourceSpan],
    characters: Sequence[Character],
) -> list[dict[str, str]]:
    """Extract only whole-paragraph, explicit named-speaker recipient cues.

    A narrow literal guard, not semantic recipient extraction. Already registered,
    unambiguous participant aliases are copied literally, never resolved or renamed.
    No pronoun inference, fuzzy matching, cross-span joins or invented context.
    Unsupported patterns still need content review; an empty list is no approval.
    """
    names = [c.canonical_name for c in characters]
    by_id = {c.id: c.canonical_name for c in characters}
    spans = {s.id: s.normalized_text for s in source_spans}
    owners: dict[str, set[str]] = {}
    for character in characters:
        for label in [character.canonical_name, *character.aliases]:
            if label and label == label.strip() and label not in {"他", "她", "它", "他们", "她们", "它们", "你", "我"}:
                owners.setdefault(label, set()).add(character.id)
    labels = {label for label, ids in owners.items() if len(ids) == 1}
    recipients = sorted(labels | {"两人", "另外两人", "众人", "大家"}, key=lambda s: (-len(s), s))
    audience = "|".join(re.escape(n) for n in recipients if n)
    cues = []
    for line in dialogues:
        speaker = by_id.get(line.speaker_id)
        if (line.speaker_type is not SpeakerType.CHARACTER or not speaker or names.count(speaker) != 1
                or len(line.source_span_ids) != 1 or not line.text):
            continue
        speaker_labels = sorted((label for label in labels if owners[label] == {line.speaker_id}),
                                key=lambda label: (-len(label), label))
        if not speaker_labels:
            continue
        named_speaker = "|".join(re.escape(label) for label in speaker_labels)
        sid = line.source_span_ids[0]
        source = spans.get(sid, "")
        if (source.count(line.text) != 1
                or sum(sid in other.source_span_ids for other in dialogues) != 1):
            continue
        matched = re.match(
            rf"(?:{named_speaker})(?:对(?:{audience})(?:说|问|回答)|问(?:{audience}))[：:]",
            source,
        )
        if matched is None:
            continue
        cue = matched.group()
        for opener, closer in (("“", "”"), ("「", "」"), ("『", "』"), ('"', '"'), ("＂", "＂")):
            if source == cue + opener + line.text + closer:
                cues.append({"line_id": line.id, "source_span_id": sid, "text": cue})
                break
    return cues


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

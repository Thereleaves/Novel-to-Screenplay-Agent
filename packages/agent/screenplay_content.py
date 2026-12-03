"""Deterministic generation-boundary checks, not semantic/content certification.

Historical saved artifacts are not rewritten or retroactively approved. All
errors are fixed safe codes, with no source/model text in exception messages.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from packages.domain import DialogueLine, Scene, SourceSpan, SpeakerType, TimeOfDay

CONTENT_CONTRACT = "screenplay-content-v7-body-annotation-boundary"
_TIME_LABELS = {
    TimeOfDay.DAWN: ("DAWN", "清晨", "黎明", "拂晓"),
    TimeOfDay.DAY: ("DAY", "白天", "日", "日间"),
    TimeOfDay.DUSK: ("DUSK", "黄昏", "傍晚"),
    TimeOfDay.NIGHT: ("NIGHT", "夜", "夜晚", "夜间"),
    TimeOfDay.UNKNOWN: ("UNKNOWN", "未知", "时间未知", "不明"),
}
_TIMES = {label: value for value, labels in _TIME_LABELS.items() for label in labels}
_HEADING = re.compile(
    r"(?:场景|内景|外景|INT\.|EXT\.)\s*(?:[-–—]\s*)?"
    r"(?P<location>.+?)(?:\s*[-–—]\s*|\s+)(?P<time>" +
    "|".join(sorted(_TIMES, key=len, reverse=True)) + r")", re.IGNORECASE,
)
_QUOTES = {"“": "”", "「": "」", "『": "』", '"': '"', "＂": "＂"}


class ScreenplayContentError(ValueError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def validate_body_annotations(text: str, *, cited_texts: Sequence[str], transformation: str) -> None:
    """Reject newly generated engineering labels, not literal fictional quotations.

    Narrow format guard only: absence does not prove semantic fidelity. Keep this
    separate from character validation, which also checks review reasons/metadata.
    """
    marker = re.search(r"【(?:来源说明|工程说明|工程提示|校验说明|校验结果|复核说明)(?:[·｜][^】]*)?】", text)
    if marker and not (transformation == "QUOTE" and any(text in source for source in cited_texts)):
        raise ScreenplayContentError("VS1B_ENGINEERING_NOTE_IN_BODY")


def validate_recipient_cues(
    blocks: Sequence[Mapping[str, object]], cues: Sequence[Mapping[str, str]],
) -> None:
    """Fail closed on the narrow literal cues the prompt explicitly protects.

    Never insert missing source text or infer that a paraphrase is equivalent.
    Unknown constructions are outside this guard, not certified by its passing.
    """
    for cue in cues:
        positions = [i for i, b in enumerate(blocks) if b.get("line_id") == cue["line_id"]]
        if len(positions) != 1:
            continue  # Existing exactly-once checks handle missing/duplicate lines.
        index = positions[0]
        previous = blocks[index - 1] if index else {}
        if (previous.get("block_type") != "ACTION" or previous.get("line_id") is not None
                or previous.get("source_span_ids") != [cue["source_span_id"]]
                or previous.get("text") != cue["text"]):
            raise ScreenplayContentError("VS1B_RECIPIENT_CUE_REQUIRED")


def validate_generated_text(text: str, *, cited_texts: Sequence[str], transformation: str) -> None:
    # Surrogates/non-XML C0 controls cannot be exported safely even if the source
    # contains them. TAB/LF/CR are legitimate document whitespace.
    if any(0xD800 <= ord(c) <= 0xDFFF or (ord(c) < 32 and c not in "\t\r\n")
           or ord(c) in (0xFFFE, 0xFFFF) for c in text):
        raise ScreenplayContentError("VS1B_INVALID_TEXT_CHARACTERS")
    # Preserve literal source discussion of U+FFFD only as an exact cited
    # QUOTE. An unrelated source occurrence cannot license corrupted prose.
    if "\ufffd" in text and (transformation != "QUOTE" or not any(text in s for s in cited_texts)):
        raise ScreenplayContentError("VS1B_GENERATED_REPLACEMENT_CHARACTER")


def validate_scene_heading(text: str, scene: Scene) -> None:
    match = None if "\n" in text or "\r" in text else _HEADING.fullmatch(text.strip())
    if match is None:
        raise ScreenplayContentError("VS1B_SCENE_HEADING_FORMAT_INVALID")
    actual_time = _TIMES[match["time"].upper()]
    if actual_time != (scene.time_of_day or TimeOfDay.UNKNOWN):
        raise ScreenplayContentError("VS1B_SCENE_HEADING_TIME_MISMATCH")
    location = match["location"].strip()
    expected = (scene.location or "").strip()
    if ((expected and location != expected)
            or (not expected and location.upper() not in {"UNKNOWN", "未知", "地点未知"})):
        raise ScreenplayContentError("VS1B_SCENE_HEADING_LOCATION_MISMATCH")
    # New prompts use neutral 场景 because Scene has no confirmed INT/EXT field.
    # Legacy prefixes remain readable; accepting them is not INT/EXT certification.
    # Never rewrite a persisted heading, or infer setting from a location keyword.


def separate_cue_open_quote(text: str, *, line: DialogueLine, source_spans: Sequence[SourceSpan]) -> str:
    """Remove only the proven outer opener of a separately rendered exact line.

    Caller must establish adjacent ACTION(QUOTE) -> DIALOGUE, same single source
    span, exact line text and speaker. Do not trim whitespace or alter input.
    """
    if (line.speaker_type is not SpeakerType.CHARACTER or not line.cue_before
            or not text or text[-1] not in _QUOTES or text[:-1] != line.cue_before
            or len(source_spans) != 1):
        return text
    cue = text[:-1]
    if any(c in cue for c in (*_QUOTES, *_QUOTES.values(), "‘", "’")):
        return text
    complete = text + line.text + _QUOTES[text[-1]]
    source = source_spans[0].normalized_text
    if source.startswith(complete) and source.count(complete) == 1:
        return cue
    return text

"""Bounded source-form checks, not a semantic classifier or speaker resolver.

Model cue/reasoning/confidence cannot prove that narration is an utterance.
Unrecognized Chinese constructions, repeated matches and broken quotes abstain
from hard rejection. Unverified inner voice stays reviewable, never auto-rewritten.
"""
from __future__ import annotations

import re
from collections.abc import Sequence

from packages.agent.indirect_relay import _quoted_ranges
from packages.agent.structure_source_checks import QUOTE_VERSION, _source_quoted_ranges

_SUBJECT = r"(?:我们|你们|他们|她们|我|你|他|她|它)"
_MISSING_SPEECH_PLACEHOLDER = re.compile(
    r"(?:原文|原段|文本)(?:中)?(?:未|没有|并未)(?:引出|给出|提供|写出|说明|交代|包含)"
    r"(?:具体)?(?:内容|台词|话语|对白)|(?:台词|对白|发言内容)(?:未提供|缺失|待补充)"
)


def invented_speech_placeholder(line_text: str, source_texts: Sequence[str]) -> bool:
    """Reject recognizable model commentary only when absent from cited source.

    This is not a general hallucination detector. Literal source dialogue about
    missing text remains valid; no absent source text is silently discarded.
    """
    return bool(_MISSING_SPEECH_PLACEHOLDER.search(line_text)) and not any(
        line_text in text for text in source_texts)

_REPORT_FRAGMENT = re.compile(rf"(?:说|表示|提到|声称){_SUBJECT}\s*$")
_REPORT_CUE = re.compile(rf"(?:说|表示|提到|声称)(?:{_SUBJECT})?\s*[，,]?\s*$")
_THOUGHT = re.compile(r"(?:心想|暗想|想道|默念|在心里想|我想|他想|她想)\s*[:：，,]?\s*[“「『\"]?\s*$")
# A sentence-initial reflexive thought marker is explicit about form, not owner.
# Keep a clause boundary and punctuation: do not accept '别人让自己想' or
# '自己想象/自己想要' merely because a model labels the following prose inner voice.
_REFLEXIVE_THOUGHT = re.compile(
    r"(?:^|[。！？!?；;\n])\s*(?:我|他|她)?自己想\s*[:：，,]\s*[“「『\"]?\s*$"
)
# An explicit mental verb followed immediately by concrete content. Deliberately
# narrower than matching any occurrence of "计算"/"想"; unknown forms still abstain.
_MENTAL_CALCULATION = re.compile(
    r"(?:^|[。！？!?；;\n”’」』＂\"])\s*(?P<prefix>[A-Za-z\u4e00-\u9fff·]{0,16}?)"
    r"心(?:里|中)(?:计算|盘算|琢磨|思量|想着)\s*[:：，,]\s*[“‘「『\"＂]?\s*$"
)
_NON_ASSERTED_THOUGHT = re.compile(
    r"如果|假如|要是|倘若|并未|没有|不曾|不是|未曾|并不|不在|不再|从不|"
    r"不要|不许|不得|让|叫|要求|劝|请|提醒|建议|说|问|写|读|据|听"
)


def _unique_match(line_text: str, source_texts: Sequence[str]) -> tuple[str, int] | None:
    if not line_text.strip():
        return None
    matches = [(text, match.start()) for text in source_texts
               for match in re.finditer(re.escape(line_text), text)]
    return matches[0] if len(matches) == 1 else None


def _source_thought_cue(match: tuple[str, int] | None) -> bool:
    if match is None:
        return False
    source, start = match
    cue = _THOUGHT.search(source[:start]) or _REFLEXIVE_THOUGHT.search(source[:start])
    ranges = _quoted_ranges(source)
    if cue is None:
        cue = _MENTAL_CALCULATION.search(source[:start])
        if cue is None or _NON_ASSERTED_THOUGHT.search(cue.group('prefix')):
            return False
        # A closed utterance may immediately precede an explicit thought. Its
        # closing delimiter is a boundary only outside every enclosing quote.
        # Only the new bounded rule uses the expanded quote parser; do not
        # silently change the historical indirect-relay or legacy thought rules.
        ranges = _source_quoted_ranges(source, QUOTE_VERSION)
    # A thought may itself be quoted, but an "I think" spoken inside someone
    # else's quotation does not establish internal speech. Broken quotes abstain.
    return cue is not None and ranges is not None and not any(
        left < cue.start() < right for left, right in ranges
    )


def reported_subject_was_cut(line_text: str, source_texts: Sequence[str]) -> bool:
    """Reject an unquoted predicate sliced after '说我/说他', not direct speech.

    A complete quotation containing reported speech is not rejected. The source
    must locate this text uniquely with balanced quotes; no fuzzy matching.
    """
    match = _unique_match(line_text, source_texts)
    if match is None:
        return False
    source, start = match
    ranges = _quoted_ranges(source)
    if ranges is None or any(left < start < right for left, right in ranges):
        return False
    prefix = re.split(r"[。！？!?；;\n]", source[:start])[-1]
    return bool(_REPORT_FRAGMENT.search(prefix))


def source_form_review_reasons(line_text: str, speaker_type: str, evidence_level: str,
                              confidence: float, source_texts: Sequence[str]) -> list[str]:
    """Return uncertainty reasons only; never asserts these lines are incorrect."""
    reasons = []
    if speaker_type in {'NARRATOR', 'INNER_VOICE'}:
        if confidence < 0.70:
            reasons.append('NON_CHARACTER_LOW_CONFIDENCE')
        if evidence_level == 'E5':
            reasons.append('NON_CHARACTER_INFERRED_TYPE')
    match = _unique_match(line_text, source_texts)
    if speaker_type == 'INNER_VOICE':
        # No model-authored cue can manufacture an original thought marker.
        if not _source_thought_cue(match):
            reasons.append('INNER_VOICE_SOURCE_CUE_UNVERIFIED')
    elif speaker_type == 'CHARACTER' and match is not None:
        source, start = match
        ranges = _quoted_ranges(source)
        if ranges is not None and not any(left < start < right for left, right in ranges):
            prefix = re.split(r"[。！？!?；;\n]", source[:start])[-1]
            if _REPORT_CUE.search(prefix):
                reasons.append('UNQUOTED_SPEECH_FORM_UNVERIFIED')
    return reasons

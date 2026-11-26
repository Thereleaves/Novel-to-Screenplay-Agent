"""Narrow rejection of unquoted narration reporting an earlier instruction.

This does not resolve speakers or certify speech. Unrecognized/ambiguous forms
abstain. Source bytes, not model reasoning/cue/confidence, determine the match.
"""
from __future__ import annotations

import re
from collections.abc import Sequence

_PAIRS = {"“": "”", "「": "」", "『": "』", '"': '"'}
_PAST = re.compile(
    r"(?:先前|此前|之前|早先|上午|昨天|昨晚)(?:的)?(?:安排|交代|嘱咐|吩咐|要求|指示)"
    r"|(?:交代|嘱咐|吩咐|说过)的(?:事|安排|要求|指示|话)"
)
_RELAY = re.compile(r"(?:转告|转述|转达|复述|传话给)([^，,。！？!?；;\n:：“”「」『』\"]{0,40})[:：]\s*$")


def _quoted_ranges(text):
    stack, ranges = [], []
    for index, char in enumerate(text):
        if stack and char == stack[-1][0]:
            _, start = stack.pop()
            ranges.append((start, index))
        elif char in _PAIRS:
            stack.append((_PAIRS[char], index))
        elif char in _PAIRS.values():
            return None
    return None if stack else ranges


def unquoted_prior_relay(line_text: str, source_texts: Sequence[str]) -> bool:
    """Recognize a unique literal payload after an explicit past-relay cue.

    A bare time word is not evidence of an earlier reported arrangement.
    Quoted speech, unquoted speech without past-report markers, inner thoughts,
    repeated/ambiguous payloads and broken quote syntax are outside this guard.
    """
    if not line_text.strip():
        return False
    matches = [(text, text.index(line_text)) for text in source_texts if line_text in text]
    if len(matches) != 1 or matches[0][0].count(line_text) != 1:
        return False
    text, start = matches[0]
    ranges = _quoted_ranges(text)
    if ranges is None or any(left < start and start + len(line_text) <= right for left, right in ranges):
        return False
    prefix = re.split(r"[。！？!?\n]", text[:start])[-1]
    cue = _RELAY.search(prefix)
    return bool(cue and _PAST.search(prefix) and not re.search(
        r"心想|暗想|自言自语|说道|说出|读出|喊道|问道|回答", cue.group(1)))

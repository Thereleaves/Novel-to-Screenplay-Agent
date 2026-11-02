"""Conservative source-cue contradiction detector, not a speaker resolver.

Only exact top-level quoted text and adjacent explicit named speech cues qualify.
No reasoning parsing, pronoun resolution, fuzzy matching or automatic correction.
Unrecognized constructions make no claim of attribution correctness.
"""
from __future__ import annotations

import re
from collections.abc import Sequence

from packages.domain import Character

_PAIRS = {"“": "”", "「": "」", "『": "』", '"': '"'}
_CLOSERS = set(_PAIRS.values())
_PRONOUNS = {"他", "她", "它", "我", "你", "您", "我们", "你们", "他们", "她们", "它们", "自己"}
_VERB = r"(?:说道|问道|答道|喊道|回答|说|问|答|喊)"


def _quotes(text: str) -> list[tuple[int, int]]:
    """Return non-nested top-level quote pairs; malformed spans are ignored."""
    stack: list[str] = []
    result = []
    start = 0
    nested = False
    for index, char in enumerate(text):
        if stack and char == stack[-1]:
            stack.pop()
            if not stack and not nested:
                result.append((start, index))
        elif char in _PAIRS:
            if not stack:
                start, nested = index, False
            else:
                nested = True
            stack.append(_PAIRS[char])
        elif char in _CLOSERS:
            return []
    return [] if stack else result


def explicit_speaker_ids(
    line_text: str, span_texts: Sequence[str], characters: Sequence[Character], cast_ids: set[str],
) -> set[str]:
    """Return source-supported IDs only for the bounded direct-speech grammar."""
    owners: dict[str, set[str]] = {}
    for character in characters:
        for name in (character.canonical_name, *character.aliases):
            name = name.strip()
            if name and name not in _PRONOUNS:
                owners.setdefault(name, set()).add(character.id)
    names = {name: next(iter(ids)) for name, ids in owners.items()
             if len(ids) == 1 and ids <= cast_ids}
    target = "".join(line_text.split())
    if not target:
        return set()
    matches = [(text, start, end) for text in span_texts for start, end in _quotes(text)
               if "".join(text[start + 1:end].split()) == target]
    if len(matches) != 1:  # Repeated quoted text cannot locate this line uniquely.
        return set()
    found: set[str] = set()
    for text, start, end in matches:
        before, after = text[:start], text[end + 1:]
        for name, character_id in names.items():
            escaped = re.escape(name)
            # Entire sentence prefix, never a substring of a longer name or
            # the object in "甲问乙". More complex cues deliberately abstain.
            prefix = rf"(?:^|[。！？!?；;\n])\s*{escaped}\s*{_VERB}\s*[:：]\s*$"
            suffix = rf"^\s*[，,]?\s*{escaped}\s*{_VERB}\s*(?=$|[。，,！？!?；;])"
            match = re.match(suffix, after)
            # A cue introducing a subsequent quotation isn't reliable
            # attribution for the preceding quotation.
            starts_next = match and re.match(r'^[。，,！？!?；;]\s*[“「『"]', after[match.end():])
            if re.search(prefix, before) or (match and not starts_next):
                found.add(character_id)
    return found

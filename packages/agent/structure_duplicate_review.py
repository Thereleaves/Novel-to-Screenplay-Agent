"""Explicit, lossless review of identical raw character rows, not identity inference.

Not installed in live normalization: callers must retain the original response and
the returned receipt in an independent reviewed successor.
"""
from __future__ import annotations

import hashlib
import json

from packages.agent.structure_normalization import RawStoryStructure


def digest(value: dict) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':')).encode()).hexdigest()


def review_identical_characters(raw: RawStoryStructure, *, expected_sha256: str,
                                reviewer: str, reason: str) -> tuple[RawStoryStructure, dict]:
    original = raw.model_dump(mode='json')
    if digest(original) != expected_sha256:
        raise ValueError('RAW_STRUCTURE_CHANGED')
    if reviewer not in {'AGENT', 'HUMAN'} or not reason.strip():
        raise ValueError('EXPLICIT_REVIEW_REQUIRED')
    retained, seen, removed = [], {}, []
    for index, row in enumerate(raw.characters):
        name = ' '.join(row.mention.split())
        if name in seen:
            first = seen[name]
            # Do not union evidence, increase confidence, infer aliases, or merge
            # two distinct people merely because their displayed name matches.
            if row.model_dump(mode='json') != raw.characters[first].model_dump(mode='json'):
                raise ValueError('NONIDENTICAL_DUPLICATE_REQUIRES_IDENTITY_REVIEW')
            removed.append({'removed_index': index, 'retained_original_index': first})
        else:
            seen[name] = index
            retained.append(row.model_copy(deep=True))
    if not removed:
        raise ValueError('NO_IDENTICAL_DUPLICATE')
    reviewed = raw.model_copy(deep=True, update={'characters': retained})
    return reviewed, {'version': 1, 'action': 'REMOVE_IDENTICAL_CHARACTER_ROWS',
        'before_sha256': expected_sha256, 'after_sha256': digest(reviewed.model_dump(mode='json')),
        'removed': removed, 'reviewer': reviewer, 'reason': reason,
        'semantic_fidelity_certified': False}

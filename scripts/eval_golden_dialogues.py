"""Merge the Golden dialogue fixtures in source order for evaluation only.

Canonical line IDs identify rows; their ordinal is not a reading-order key when
the companion non-character annotations are appended after existing IDs.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


def merge_golden_dialogues(
    structure: Mapping[str, Any],
    companion: Mapping[str, Any],
    spans: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Return all Golden lines ordered by scene, source span, then text offset.

    Equal source positions retain fixture order. A missing evidence span or text
    match is an error, rather than silently falling back to the line ID.
    """
    scene_order = {scene["id"]: index for index, scene in enumerate(structure["scenes"])}
    span_order = {span["id"]: index for index, span in enumerate(spans)}
    span_text = {span["id"]: span["normalized_text"] for span in spans}
    lines = [*structure["dialogues"], *companion["lines"]]
    ids = [line["id"] for line in lines]
    if len(ids) != len(set(ids)):
        raise ValueError("Golden dialogue IDs must be unique")

    def source_key(entry: tuple[int, dict[str, Any]]) -> tuple[int, int, int, int]:
        fixture_order, line = entry
        scene_id = line["scene_id"]
        if scene_id not in scene_order:
            raise ValueError(f"Unknown Golden scene: {scene_id}")
        evidence_ids = line["source_span_ids"]
        if not evidence_ids:
            raise ValueError(f"Golden line has no evidence: {line['id']}")
        first_span = evidence_ids[0]
        if first_span not in span_order:
            raise ValueError(f"Unknown Golden span: {first_span}")
        offset = span_text[first_span].find(line["text"])
        if offset < 0:
            raise ValueError(f"Golden line text is absent from its first span: {line['id']}")
        return scene_order[scene_id], span_order[first_span], offset, fixture_order

    return [line for _, line in sorted(enumerate(lines), key=source_key)]

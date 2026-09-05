"""Deterministic canonical ID builders for P0 domain entities."""

from __future__ import annotations

ORDINAL_WIDTH = 4


def _require_identifier_part(value: str, name: str) -> str:
    if not value or not value.strip():
        raise ValueError(f"{name} must be non-empty")
    return value


def _format_ordinal(ordinal: int) -> str:
    if isinstance(ordinal, bool) or ordinal < 1:
        raise ValueError("ordinal must be an integer greater than or equal to 1")
    return f"{ordinal:0{ORDINAL_WIDTH}d}"


def make_character_id(project_id: str, ordinal: int) -> str:
    """Return ``char:{project_id}:{ordinal}`` with a zero-padded ordinal."""

    return f"char:{_require_identifier_part(project_id, 'project_id')}:{_format_ordinal(ordinal)}"


def make_scene_id(project_id: str, ordinal: int) -> str:
    """Return ``scene:{project_id}:{ordinal}`` with a zero-padded ordinal."""

    return f"scene:{_require_identifier_part(project_id, 'project_id')}:{_format_ordinal(ordinal)}"


def make_dialogue_line_id(scene_id: str, ordinal: int) -> str:
    """Return ``line:{scene_id}:{ordinal}`` with a zero-padded ordinal."""

    return f"line:{_require_identifier_part(scene_id, 'scene_id')}:{_format_ordinal(ordinal)}"


def make_screenplay_block_id(screenplay_scene_id: str, ordinal: int) -> str:
    """Return ``block:{screenplay_scene_id}:{ordinal}`` with a zero-padded ordinal."""

    scene_id = _require_identifier_part(screenplay_scene_id, "screenplay_scene_id")
    return f"block:{scene_id}:{_format_ordinal(ordinal)}"


def make_rolebook_id(project_id: str, character_id: str) -> str:
    """Return the stable rolebook ID for one project character."""

    project = _require_identifier_part(project_id, "project_id")
    character = _require_identifier_part(character_id, "character_id")
    return f"rolebook:{project}:{character}"


def make_correction_rule_id(project_id: str, ordinal: int) -> str:
    """Return ``rule:{project_id}:{ordinal}`` with a zero-padded ordinal."""

    return f"rule:{_require_identifier_part(project_id, 'project_id')}:{_format_ordinal(ordinal)}"

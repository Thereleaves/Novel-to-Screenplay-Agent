"""Deterministically derive Rolebook core data from the canonical screenplay."""

from __future__ import annotations

from packages.domain import (
    CanonicalScreenplay,
    CueAnchor,
    Rolebook,
    RolebookLineReference,
    RolebookScene,
    RolebookSceneCore,
    ScreenplayBlock,
    ScreenplayBlockType,
    make_rolebook_id,
)


def _previous_cue(blocks: list[ScreenplayBlock], index: int) -> CueAnchor | None:
    for block in reversed(blocks[:index]):
        if block.text.strip():
            return CueAnchor(line_id=block.line_id, text=block.text)
    return None


def derive_rolebook(screenplay: CanonicalScreenplay, character_id: str) -> Rolebook:
    """Copy one character's canonical dialogue into a deterministic Rolebook core.

    Scene and line order come directly from the screenplay. The cue is the nearest
    preceding non-empty block in the same scene. Character membership is validated
    separately by :func:`validate_references`, because ``CanonicalScreenplay`` does not
    duplicate the shared Character collection.
    """

    if not character_id or not character_id.strip():
        raise ValueError("character_id must be non-empty")

    scenes: list[RolebookScene] = []
    seen_line_ids: set[str] = set()
    for scene_order, scene in enumerate(screenplay.scenes):
        lines: list[RolebookLineReference] = []
        for block_index, block in enumerate(scene.blocks):
            if (
                block.block_type is not ScreenplayBlockType.DIALOGUE
                or block.speaker_id != character_id
            ):
                continue
            if block.line_id is None or not block.line_id.strip():
                raise ValueError("character dialogue block must have a non-empty line_id")
            if block.line_id in seen_line_ids:
                raise ValueError("character dialogue line_id must be unique")
            seen_line_ids.add(block.line_id)
            lines.append(
                RolebookLineReference(
                    line_id=block.line_id,
                    text=block.text,
                    cue_anchor=_previous_cue(scene.blocks, block_index),
                )
            )

        if lines:
            scenes.append(
                RolebookScene(
                    core=RolebookSceneCore(
                        character_id=character_id,
                        scene_id=scene.id,
                        scene_order=scene_order,
                        line_ids=[line.line_id for line in lines],
                        lines=lines,
                    )
                )
            )

    return Rolebook(
        id=make_rolebook_id(screenplay.project_id, character_id),
        project_id=screenplay.project_id,
        character_id=character_id,
        scenes=scenes,
    )

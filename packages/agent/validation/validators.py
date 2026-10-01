"""Cross-artifact deterministic validators for the P0 canonical artifacts."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence

from packages.agent.validation.rolebooks import derive_rolebook
from packages.domain import (
    CanonicalScreenplay,
    Rolebook,
    ScreenplayBlockType,
    SourceSpan,
    StoryStructure,
    TransformationType,
    ValidationIssue,
    ValidationReport,
    ValidationSeverity,
    make_rolebook_id,
)


def _issue(
    issue_code: str,
    message: str,
    affected_ids: Iterable[str],
    *,
    repairable: bool = False,
) -> ValidationIssue:
    return ValidationIssue(
        issue_code=issue_code,
        severity=ValidationSeverity.ERROR,
        message=message,
        affected_ids=list(dict.fromkeys(affected_ids)),
        repairable=repairable,
    )


def _duplicates(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    duplicates: list[str] = []
    for value in values:
        if value in seen and value not in duplicates:
            duplicates.append(value)
        seen.add(value)
    return duplicates


def _normalize_semantic_value(value: str) -> str:
    """Apply the canonical whitespace rule without introducing fuzzy matching."""

    return " ".join(value.split())


def _append_duplicates(
    issues: list[ValidationIssue],
    *,
    values: Iterable[str],
    issue_code: str,
    message: str,
) -> None:
    duplicate_ids = _duplicates(values)
    if duplicate_ids:
        issues.append(_issue(issue_code, message, duplicate_ids))


def _validate_character_names_and_aliases(
    structure: StoryStructure,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    canonical_owners: dict[str, list[str]] = defaultdict(list)
    alias_owners: dict[str, list[str]] = defaultdict(list)

    for character in structure.characters:
        canonical_name = _normalize_semantic_value(character.canonical_name)
        canonical_owners[canonical_name].append(character.id)
        normalized_aliases = [
            _normalize_semantic_value(alias) for alias in character.aliases
        ]
        duplicate_aliases = _duplicates(normalized_aliases)
        if duplicate_aliases:
            issues.append(
                _issue(
                    "DUPLICATE_CHARACTER_ALIAS",
                    "A character contains the same normalized alias more than once.",
                    [character.id],
                )
            )
        for alias in dict.fromkeys(normalized_aliases):
            alias_owners[alias].append(character.id)

    for owners in canonical_owners.values():
        if len(set(owners)) > 1:
            issues.append(
                _issue(
                    "DUPLICATE_CANONICAL_NAME",
                    "A normalized canonical name is owned by more than one character.",
                    owners,
                )
            )

    for alias, owners in alias_owners.items():
        conflicting_owners = set(owners)
        conflicting_owners.update(canonical_owners.get(alias, []))
        if len(conflicting_owners) > 1:
            issues.append(
                _issue(
                    "ALIAS_OWNERSHIP_CONFLICT",
                    "A normalized alias or canonical name is owned by multiple characters.",
                    sorted(conflicting_owners),
                )
            )
    return issues


def validate_references(
    *,
    source_spans: Sequence[SourceSpan],
    structure: StoryStructure,
    screenplay: CanonicalScreenplay,
    rolebooks: Sequence[Rolebook] = (),
) -> ValidationReport:
    """Validate exact IDs and cross-artifact references without fuzzy matching."""

    issues: list[ValidationIssue] = []
    _append_duplicates(
        issues,
        values=(span.id for span in source_spans),
        issue_code="DUPLICATE_SOURCE_SPAN_ID",
        message="SourceSpan IDs must be unique.",
    )
    _append_duplicates(
        issues,
        values=(character.id for character in structure.characters),
        issue_code="DUPLICATE_CHARACTER_ID",
        message="Character IDs must be unique.",
    )
    _append_duplicates(
        issues,
        values=(scene.id for scene in structure.scenes),
        issue_code="DUPLICATE_SCENE_ID",
        message="Scene IDs must be unique.",
    )
    _append_duplicates(
        issues,
        values=(line.id for line in structure.dialogues),
        issue_code="DUPLICATE_DIALOGUE_LINE_ID",
        message="DialogueLine IDs must be unique.",
    )
    issues.extend(_validate_character_names_and_aliases(structure))

    span_ids = {span.id for span in source_spans}
    character_ids = {character.id for character in structure.characters}
    scene_ids = {scene.id for scene in structure.scenes}
    scenes_by_id = {scene.id: scene for scene in structure.scenes}

    for scene in structure.scenes:
        duplicate_cast = _duplicates(scene.cast_ids)
        if duplicate_cast:
            issues.append(
                _issue(
                    "DUPLICATE_SCENE_CAST_CHARACTER",
                    "Scene cast contains the same Character more than once.",
                    [scene.id, *duplicate_cast],
                )
            )
        unknown_spans = [span_id for span_id in scene.source_span_ids if span_id not in span_ids]
        if unknown_spans:
            issues.append(
                _issue(
                    "UNKNOWN_SCENE_SOURCE_SPAN",
                    "Scene references an unknown SourceSpan.",
                    [scene.id, *unknown_spans],
                )
            )
        unknown_cast = [cast_id for cast_id in scene.cast_ids if cast_id not in character_ids]
        if unknown_cast:
            issues.append(
                _issue(
                    "UNKNOWN_SCENE_CAST_CHARACTER",
                    "Scene cast references an unknown Character.",
                    [scene.id, *unknown_cast],
                )
            )

    for line in structure.dialogues:
        if line.scene_id not in scene_ids:
            issues.append(
                _issue(
                    "UNKNOWN_DIALOGUE_SCENE",
                    "DialogueLine references an unknown Scene.",
                    [line.id, line.scene_id],
                )
            )
        if line.speaker_id is not None and line.speaker_id not in character_ids:
            issues.append(
                _issue(
                    "UNKNOWN_DIALOGUE_SPEAKER",
                    "DialogueLine references an unknown Character speaker.",
                    [line.id, line.speaker_id],
                )
            )
        unknown_spans = [span_id for span_id in line.source_span_ids if span_id not in span_ids]
        if unknown_spans:
            issues.append(
                _issue(
                    "UNKNOWN_DIALOGUE_SOURCE_SPAN",
                    "DialogueLine references an unknown SourceSpan.",
                    [line.id, *unknown_spans],
                )
            )
        scene = scenes_by_id.get(line.scene_id)
        if (
            scene is not None
            and line.speaker_id is not None
            and line.speaker_id in character_ids
            and line.speaker_id not in scene.cast_ids
        ):
            issues.append(
                _issue(
                    "DIALOGUE_SPEAKER_NOT_IN_SCENE_CAST",
                    "DialogueLine speaker is not present in its source Scene cast.",
                    [line.id, line.speaker_id, scene.id],
                )
            )

    _append_duplicates(
        issues,
        values=(scene.id for scene in screenplay.scenes),
        issue_code="DUPLICATE_SCREENPLAY_SCENE_ID",
        message="ScreenplayScene IDs must be unique.",
    )
    screenplay_scene_ids = {scene.id for scene in screenplay.scenes}
    block_ids = [block.id for scene in screenplay.scenes for block in scene.blocks]
    _append_duplicates(
        issues,
        values=block_ids,
        issue_code="DUPLICATE_SCREENPLAY_BLOCK_ID",
        message="ScreenplayBlock IDs must be unique across the screenplay.",
    )

    screenplay_line_ids: list[str] = []
    for screenplay_scene in screenplay.scenes:
        duplicate_cast = _duplicates(screenplay_scene.cast_ids)
        if duplicate_cast:
            issues.append(
                _issue(
                    "DUPLICATE_SCREENPLAY_CAST_CHARACTER",
                    "ScreenplayScene cast contains the same Character more than once.",
                    [screenplay_scene.id, *duplicate_cast],
                )
            )
        if screenplay_scene.source_scene_id not in scene_ids:
            issues.append(
                _issue(
                    "UNKNOWN_SCREENPLAY_SOURCE_SCENE",
                    "ScreenplayScene references an unknown source Scene.",
                    [screenplay_scene.id, screenplay_scene.source_scene_id],
                )
            )
        unknown_cast = [
            cast_id for cast_id in screenplay_scene.cast_ids if cast_id not in character_ids
        ]
        if unknown_cast:
            issues.append(
                _issue(
                    "UNKNOWN_SCREENPLAY_CAST_CHARACTER",
                    "ScreenplayScene cast references an unknown Character.",
                    [screenplay_scene.id, *unknown_cast],
                )
            )
        for block in screenplay_scene.blocks:
            if block.scene_id != screenplay_scene.id:
                issues.append(
                    _issue(
                        "SCREENPLAY_BLOCK_SCENE_MISMATCH",
                        "ScreenplayBlock scene_id does not match its containing scene.",
                        [block.id, block.scene_id, screenplay_scene.id],
                    )
                )
            if block.speaker_id is not None and block.speaker_id not in character_ids:
                issues.append(
                    _issue(
                        "UNKNOWN_SCREENPLAY_BLOCK_SPEAKER",
                        "ScreenplayBlock references an unknown Character speaker.",
                        [block.id, block.speaker_id],
                    )
                )
            unknown_spans = [
                span_id for span_id in block.source_span_ids if span_id not in span_ids
            ]
            if unknown_spans:
                issues.append(
                    _issue(
                        "UNKNOWN_SCREENPLAY_BLOCK_SOURCE_SPAN",
                        "ScreenplayBlock references an unknown SourceSpan.",
                        [block.id, *unknown_spans],
                    )
                )
            if (
                block.speaker_id is not None
                and block.speaker_id in character_ids
                and block.speaker_id not in screenplay_scene.cast_ids
            ):
                issues.append(
                    _issue(
                        "SCREENPLAY_SPEAKER_NOT_IN_CAST",
                        "ScreenplayBlock speaker is not present in its ScreenplayScene cast.",
                        [block.id, block.speaker_id, screenplay_scene.id],
                    )
                )
            if block.line_id is not None:
                screenplay_line_ids.append(block.line_id)
            elif block.block_type is ScreenplayBlockType.DIALOGUE:
                issues.append(
                    _issue(
                        "SCREENPLAY_DIALOGUE_LINE_ID_MISSING",
                        "A dialogue ScreenplayBlock requires a line_id for Rolebook derivation.",
                        [block.id],
                        repairable=True,
                    )
                )

    _append_duplicates(
        issues,
        values=screenplay_line_ids,
        issue_code="DUPLICATE_SCREENPLAY_LINE_ID",
        message="Screenplay line_ids must be unique across the screenplay.",
    )
    screenplay_line_id_set = set(screenplay_line_ids)

    _append_duplicates(
        issues,
        values=(rolebook.id for rolebook in rolebooks),
        issue_code="DUPLICATE_ROLEBOOK_ID",
        message="Rolebook IDs must be unique.",
    )
    for rolebook in rolebooks:
        if rolebook.project_id != screenplay.project_id:
            issues.append(
                _issue(
                    "ROLEBOOK_PROJECT_MISMATCH",
                    "Rolebook project_id does not match the canonical screenplay.",
                    [rolebook.id],
                )
            )
        if rolebook.character_id not in character_ids:
            issues.append(
                _issue(
                    "UNKNOWN_ROLEBOOK_CHARACTER",
                    "Rolebook references an unknown Character.",
                    [rolebook.id, rolebook.character_id],
                )
            )
        for rolebook_scene in rolebook.scenes:
            core = rolebook_scene.core
            if core.scene_id not in screenplay_scene_ids:
                issues.append(
                    _issue(
                        "UNKNOWN_ROLEBOOK_SCENE",
                        "Rolebook scene references an unknown ScreenplayScene.",
                        [rolebook.id, core.scene_id],
                    )
                )
            for line in core.lines:
                if line.line_id not in screenplay_line_id_set:
                    issues.append(
                        _issue(
                            "UNKNOWN_ROLEBOOK_LINE",
                            "Rolebook line references an unknown screenplay line_id.",
                            [rolebook.id, line.line_id],
                        )
                    )
                cue_line_id = line.cue_anchor.line_id if line.cue_anchor else None
                if cue_line_id is not None and cue_line_id not in screenplay_line_id_set:
                    issues.append(
                        _issue(
                            "UNKNOWN_ROLEBOOK_CUE_LINE",
                            "Rolebook cue references an unknown screenplay line_id.",
                            [rolebook.id, cue_line_id],
                        )
                    )

    return ValidationReport(issues=issues)


def validate_rolebook_consistency(
    *,
    screenplay: CanonicalScreenplay,
    rolebooks: Sequence[Rolebook],
) -> ValidationReport:
    """Require each supplied Rolebook core to exactly match deterministic derivation."""

    issues: list[ValidationIssue] = []
    for rolebook in rolebooks:
        expected_id = make_rolebook_id(screenplay.project_id, rolebook.character_id)
        if rolebook.id != expected_id:
            issues.append(
                _issue(
                    "ROLEBOOK_ID_MISMATCH",
                    "Rolebook ID does not match its deterministic ID.",
                    [rolebook.id],
                    repairable=True,
                )
            )
        if rolebook.project_id != screenplay.project_id:
            issues.append(
                _issue(
                    "ROLEBOOK_PROJECT_MISMATCH",
                    "Rolebook project_id does not match the canonical screenplay.",
                    [rolebook.id],
                    repairable=True,
                )
            )

        try:
            expected = derive_rolebook(screenplay, rolebook.character_id)
        except ValueError:
            issues.append(
                _issue(
                    "INVALID_SCREENPLAY_ROLEBOOK_SOURCE",
                    "Canonical screenplay dialogue cannot be deterministically derived.",
                    [rolebook.id],
                )
            )
            continue

        expected_scenes = [
            (scene.core.scene_id, scene.core.scene_order) for scene in expected.scenes
        ]
        actual_scenes = [
            (scene.core.scene_id, scene.core.scene_order) for scene in rolebook.scenes
        ]
        if actual_scenes != expected_scenes:
            issues.append(
                _issue(
                    "ROLEBOOK_SCENE_LAYOUT_MISMATCH",
                    "Rolebook scene membership or order differs from the screenplay.",
                    [rolebook.id],
                    repairable=True,
                )
            )

        expected_lines = [
            line for scene in expected.scenes for line in scene.core.lines
        ]
        actual_lines = [
            line for scene in rolebook.scenes for line in scene.core.lines
        ]
        expected_ids = [line.line_id for line in expected_lines]
        actual_ids = [line.line_id for line in actual_lines]
        expected_by_id = {line.line_id: line for line in expected_lines}
        actual_by_id = {line.line_id: line for line in actual_lines}

        missing_ids = [line_id for line_id in expected_ids if line_id not in actual_by_id]
        if missing_ids:
            issues.append(
                _issue(
                    "ROLEBOOK_LINE_MISSING",
                    "Rolebook does not cover every screenplay line for the character.",
                    [rolebook.id, *missing_ids],
                    repairable=True,
                )
            )
        extra_ids = [line_id for line_id in actual_ids if line_id not in expected_by_id]
        if extra_ids:
            issues.append(
                _issue(
                    "ROLEBOOK_LINE_EXTRA",
                    "Rolebook contains a line not spoken by the character in the screenplay.",
                    [rolebook.id, *extra_ids],
                    repairable=True,
                )
            )
        duplicate_ids = _duplicates(actual_ids)
        if duplicate_ids:
            issues.append(
                _issue(
                    "ROLEBOOK_LINE_DUPLICATED",
                    "Rolebook contains a screenplay line more than once.",
                    [rolebook.id, *duplicate_ids],
                    repairable=True,
                )
            )
        if actual_ids != expected_ids:
            issues.append(
                _issue(
                    "ROLEBOOK_LINE_ORDER_MISMATCH",
                    "Rolebook line order differs from the canonical screenplay.",
                    [rolebook.id],
                    repairable=True,
                )
            )

        for line_id in expected_ids:
            if line_id not in actual_by_id:
                continue
            expected_line = expected_by_id[line_id]
            actual_line = actual_by_id[line_id]
            if actual_line.text != expected_line.text:
                issues.append(
                    _issue(
                        "ROLEBOOK_LINE_TEXT_MISMATCH",
                        "Rolebook line text differs from the canonical screenplay.",
                        [rolebook.id, line_id],
                        repairable=True,
                    )
                )
            if actual_line.cue_anchor != expected_line.cue_anchor:
                issues.append(
                    _issue(
                        "ROLEBOOK_CUE_MISMATCH",
                        "Rolebook cue differs from the deterministic screenplay cue.",
                        [rolebook.id, line_id],
                        repairable=True,
                    )
                )

    return ValidationReport(issues=issues)


def validate_evidence_integrity(
    *,
    source_spans: Sequence[SourceSpan],
    structure: StoryStructure,
    screenplay: CanonicalScreenplay,
) -> ValidationReport:
    """Validate exact SourceSpan evidence and screenplay-scene boundaries."""

    issues: list[ValidationIssue] = []
    span_ids = {span.id for span in source_spans}
    scenes_by_id = {scene.id: scene for scene in structure.scenes}

    for line in structure.dialogues:
        scene = scenes_by_id.get(line.scene_id)
        if not line.source_span_ids:
            issues.append(
                _issue(
                    "DIALOGUE_EVIDENCE_MISSING",
                    "DialogueLine must reference source evidence.",
                    [line.id],
                )
            )
            continue
        duplicate_ids = _duplicates(line.source_span_ids)
        if duplicate_ids:
            issues.append(
                _issue(
                    "DUPLICATE_DIALOGUE_EVIDENCE_SPAN",
                    "DialogueLine evidence contains duplicate SourceSpan references.",
                    [line.id, *duplicate_ids],
                )
            )
        unknown_ids = [span_id for span_id in line.source_span_ids if span_id not in span_ids]
        if unknown_ids:
            issues.append(
                _issue(
                    "UNKNOWN_DIALOGUE_EVIDENCE_SPAN",
                    "DialogueLine evidence references an unknown SourceSpan.",
                    [line.id, *unknown_ids],
                )
            )
        if scene is not None:
            scene_span_ids = set(scene.source_span_ids)
            outside_ids = [
                span_id
                for span_id in line.source_span_ids
                if span_id in span_ids and span_id not in scene_span_ids
            ]
            if outside_ids:
                issues.append(
                    _issue(
                        "DIALOGUE_EVIDENCE_OUTSIDE_SCENE",
                        "DialogueLine evidence falls outside its source Scene.",
                        [line.id, *outside_ids],
                    )
                )

    for screenplay_scene in screenplay.scenes:
        source_scene = scenes_by_id.get(screenplay_scene.source_scene_id)
        source_scene_span_ids = set(source_scene.source_span_ids) if source_scene else set()
        for block in screenplay_scene.blocks:
            if not block.source_span_ids:
                if (
                    block.transformation_type is not TransformationType.ADDITION
                    or block.rationale is None
                    or not block.rationale.strip()
                ):
                    issues.append(
                        _issue(
                            "SCREENPLAY_EVIDENCE_MISSING",
                            "A block without evidence must be a justified ADDITION.",
                            [block.id],
                            repairable=True,
                        )
                    )
                continue
            duplicate_ids = _duplicates(block.source_span_ids)
            if duplicate_ids:
                issues.append(
                    _issue(
                        "DUPLICATE_SCREENPLAY_EVIDENCE_SPAN",
                        "ScreenplayBlock evidence contains duplicate SourceSpan references.",
                        [block.id, *duplicate_ids],
                        repairable=True,
                    )
                )
            unknown_ids = [
                span_id for span_id in block.source_span_ids if span_id not in span_ids
            ]
            if unknown_ids:
                issues.append(
                    _issue(
                        "UNKNOWN_SCREENPLAY_EVIDENCE_SPAN",
                        "ScreenplayBlock evidence references an unknown SourceSpan.",
                        [block.id, *unknown_ids],
                        repairable=True,
                    )
                )
            if source_scene is not None:
                outside_ids = [
                    span_id
                    for span_id in block.source_span_ids
                    if span_id in span_ids and span_id not in source_scene_span_ids
                ]
                if outside_ids:
                    issues.append(
                        _issue(
                            "SCREENPLAY_EVIDENCE_OUTSIDE_SCENE",
                            "ScreenplayBlock evidence falls outside its source Scene.",
                            [block.id, *outside_ids],
                            repairable=True,
                        )
                    )

    return ValidationReport(issues=issues)

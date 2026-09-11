"""Test-only orchestration for the fixture-driven VS-0 vertical slice.

This module deliberately does not call an API, database, provider, or real model. It joins the
existing parser, B-owned Golden fixtures, canonical Domain models, and A4 correction helpers for
integration tests and the repository-local VS-0 demo runner.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from packages.agent import (
    AgentState,
    RunLifecycleStatus,
    apply_correction,
    needs_review,
    next_phase,
    record_correction_resolution,
    to_run_status,
)
from packages.domain import (
    CorrectionScope,
    CorrectionType,
    Phase,
    ReassignSpeakerCorrectionRule,
    ReassignSpeakerPayload,
    ReviewStatus,
    ScreenplayScene,
    SourceSpan,
    StoryStructure,
    Task,
    make_correction_rule_id,
)
from packages.infra.parsing import NormalizedDocument, parse_text

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
GOLDEN_DIRECTORY = REPOSITORY_ROOT / "notes" / "fixtures" / "golden"
SCREENPLAY_FIXTURE_PATH = (
    REPOSITORY_ROOT / "tests" / "fixtures" / "vs0" / "expected_screenplay_scene.json"
)

# The Golden source identifies the questioned officer as 笹垣身边的「后进刑警」 before the
# two unresolved replies. The expected Character aliases map that evidence to one canonical
# character. Text keys keep this test-only review plan independent of chat-copied canonical IDs.
_REASSIGN_TARGET_ALIAS_BY_LINE_TEXT = {
    "死者身上有驾照和名片，是这附近当铺的老板。": "后进刑警",
    "不知道，但是没有找到钱包。": "后进刑警",
}


@dataclass(frozen=True)
class GoldenInputs:
    document: NormalizedDocument
    fixture_spans: list[SourceSpan]
    structure: StoryStructure


@dataclass(frozen=True)
class ReviewResolution:
    review_id: str
    resolution_type: str
    changed: bool
    speaker_id: str | None
    remaining: int
    next_phase: Phase


@dataclass(frozen=True)
class ReviewFlow:
    initial_state: AgentState
    final_state: AgentState
    corrected_structure: StoryStructure
    resolutions: list[ReviewResolution]


def load_golden_inputs() -> GoldenInputs:
    """Load and validate the real parser output and B-owned Golden fixtures."""

    chapter_path = GOLDEN_DIRECTORY / "golden_chapter.txt"
    document = parse_text(
        chapter_path.read_text(encoding="utf-8"),
        filename=chapter_path.name,
    )
    span_payload = json.loads((GOLDEN_DIRECTORY / "spans.json").read_text(encoding="utf-8"))
    fixture_spans = [SourceSpan.model_validate(item) for item in span_payload]
    structure = StoryStructure.model_validate_json(
        (GOLDEN_DIRECTORY / "expected_structure.json").read_text(encoding="utf-8")
    )
    return GoldenInputs(
        document=document,
        fixture_spans=fixture_spans,
        structure=structure,
    )


def fixture_reference_errors(inputs: GoldenInputs) -> list[str]:
    """Return test-local Golden cross-reference errors without implementing A3."""

    span_ids = {span.id for span in inputs.document.spans}
    character_ids = {character.id for character in inputs.structure.characters}
    scene_ids = {scene.id for scene in inputs.structure.scenes}
    errors: list[str] = []

    for scene in inputs.structure.scenes:
        errors.extend(
            f"scene {scene.id} references missing span {span_id}"
            for span_id in scene.source_span_ids
            if span_id not in span_ids
        )
        errors.extend(
            f"scene {scene.id} references missing cast member {character_id}"
            for character_id in scene.cast_ids
            if character_id not in character_ids
        )

    for line in inputs.structure.dialogues:
        if line.scene_id not in scene_ids:
            errors.append(f"dialogue {line.id} references missing scene {line.scene_id}")
        errors.extend(
            f"dialogue {line.id} references missing span {span_id}"
            for span_id in line.source_span_ids
            if span_id not in span_ids
        )
        if line.speaker_id is not None and line.speaker_id not in character_ids:
            errors.append(f"dialogue {line.id} references missing speaker {line.speaker_id}")
    return errors


def pending_dialogue_ids(structure: StoryStructure) -> list[str]:
    """Discover review IDs directly from the current Golden fixture."""

    return [
        line.id
        for line in structure.dialogues
        if line.review_status is ReviewStatus.PENDING
    ]


def _character_id_for_alias(structure: StoryStructure, alias: str) -> str:
    matches = [
        character.id
        for character in structure.characters
        if alias == character.canonical_name or alias in character.aliases
    ]
    if len(matches) != 1:
        raise ValueError(f"review alias {alias!r} resolved to {len(matches)} characters")
    return matches[0]


def resolve_golden_reviews(structure: StoryStructure) -> ReviewFlow:
    """Apply evidence-backed fixture review decisions sequentially through A4 helpers."""

    pending_ids = pending_dialogue_ids(structure)
    if not pending_ids:
        raise ValueError("VS-0 requires at least one PENDING dialogue review")
    state = AgentState(
        run_id="run:vs0-fixture:0001",
        project_id="proj_golden",
        phase=Phase.REVIEW,
        task=Task.ATTRIBUTE_DIALOGUE,
        lifecycle_status=RunLifecycleStatus.RUNNING,
        source_artifact_id="source:proj_golden:v1",
        structure_artifact_id="structure:proj_golden:v1",
        pending_review_ids=pending_ids,
    )
    initial_state = state.model_copy(deep=True)
    working = structure.model_copy(deep=True)
    resolutions: list[ReviewResolution] = []

    for ordinal, review_id in enumerate(pending_ids, start=1):
        line = next(item for item in working.dialogues if item.id == review_id)
        if line.speaker_id is not None:
            # Explicit test-only confirmation bookkeeping; no fake speaker mutation is created.
            resolution_type = "CONFIRM_NO_CHANGE"
            changed = False
            correction_rule_id = f"confirmation:{line.id}"
        else:
            target_alias = _REASSIGN_TARGET_ALIAS_BY_LINE_TEXT.get(line.text)
            if target_alias is None:
                raise ValueError(f"no evidence-backed VS-0 review answer for {line.id}")
            target_id = _character_id_for_alias(working, target_alias)
            before = line.model_copy(deep=True)
            rule = ReassignSpeakerCorrectionRule(
                id=make_correction_rule_id("proj_golden", ordinal),
                project_id="proj_golden",
                scope=CorrectionScope.DIALOGUE,
                type=CorrectionType.REASSIGN_SPEAKER,
                payload=ReassignSpeakerPayload(
                    dialogue_line_id=line.id,
                    from_character_id=None,
                    to_character_id=target_id,
                ),
                affected_ids=[line.id],
                created_by="vs0-fixture-review",
                version=1,
            )
            working = apply_correction(working, rule)
            after = next(item for item in working.dialogues if item.id == review_id)
            before_unchanged = before.model_dump(exclude={"speaker_id", "speaker_type"})
            after_unchanged = after.model_dump(exclude={"speaker_id", "speaker_type"})
            if before_unchanged != after_unchanged:
                raise AssertionError(f"speaker correction changed protected fields for {line.id}")
            resolution_type = CorrectionType.REASSIGN_SPEAKER.value
            changed = True
            correction_rule_id = rule.id

        state = record_correction_resolution(
            state,
            review_id=review_id,
            correction_rule_id=correction_rule_id,
        )
        resolved_line = next(item for item in working.dialogues if item.id == review_id)
        resolutions.append(
            ReviewResolution(
                review_id=review_id,
                resolution_type=resolution_type,
                changed=changed,
                speaker_id=resolved_line.speaker_id,
                remaining=len(state.pending_review_ids),
                next_phase=next_phase(state),
            )
        )

    return ReviewFlow(
        initial_state=initial_state,
        final_state=state,
        corrected_structure=working,
        resolutions=resolutions,
    )


def load_test_screenplay_scene() -> tuple[dict[str, object], ScreenplayScene]:
    """Load the explicitly test-only screenplay fixture and validate its Domain shape."""

    payload = json.loads(SCREENPLAY_FIXTURE_PATH.read_text(encoding="utf-8"))
    scene = ScreenplayScene.model_validate(payload["screenplay_scene"])
    return payload["_fixture"], scene


def screenplay_reference_errors(
    inputs: GoldenInputs,
    screenplay_scene: ScreenplayScene,
) -> list[str]:
    """Return test-local evidence and canonical-reference errors for one screenplay scene."""

    span_ids = {span.id for span in inputs.document.spans}
    character_ids = {character.id for character in inputs.structure.characters}
    source_lines = {line.id: line for line in inputs.structure.dialogues}
    errors: list[str] = []

    for block in screenplay_scene.blocks:
        if not block.source_span_ids:
            errors.append(f"block {block.id} has no source evidence")
        errors.extend(
            f"block {block.id} references missing span {span_id}"
            for span_id in block.source_span_ids
            if span_id not in span_ids
        )
        if block.speaker_id is None or block.speaker_id not in character_ids:
            errors.append(f"block {block.id} has an invalid dialogue speaker")
        if block.line_id not in source_lines:
            errors.append(f"block {block.id} references missing dialogue {block.line_id}")
            continue
        source_line = source_lines[block.line_id]
        if (
            block.text != source_line.text
            or block.speaker_id != source_line.speaker_id
            or block.source_span_ids != source_line.source_span_ids
        ):
            errors.append(f"block {block.id} drifted from its source DialogueLine")
    return errors


def initial_review_status(flow: ReviewFlow):
    """Project the initial fixture review state through the canonical A2 helper."""

    return to_run_status(flow.initial_state)


def review_flow_reaches_adapt(flow: ReviewFlow) -> bool:
    """Return whether all fixture reviews cleared through the canonical transition helper."""

    return not needs_review(flow.final_state) and next_phase(flow.final_state) is Phase.ADAPT

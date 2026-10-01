"""A3 deterministic validators against the existing test-only VS-0 scene."""

from packages.agent import (
    derive_rolebook,
    validate_evidence_integrity,
    validate_references,
    validate_rolebook_consistency,
)
from packages.domain import CanonicalScreenplay, ScreenplayBlockType
from scripts.vs0_fixture import (
    load_golden_inputs,
    load_test_screenplay_scene,
    resolve_golden_reviews,
)


def test_a3_validates_and_derives_from_the_vs0_screenplay_fixture() -> None:
    inputs = load_golden_inputs()
    corrected_structure = resolve_golden_reviews(inputs.structure).corrected_structure
    _, screenplay_scene = load_test_screenplay_scene()
    screenplay = CanonicalScreenplay(
        id="screenplay:proj_golden:test-only",
        project_id="proj_golden",
        scenes=[screenplay_scene],
    )
    character_ids = list(
        dict.fromkeys(
            block.speaker_id
            for block in screenplay_scene.blocks
            if block.block_type is ScreenplayBlockType.DIALOGUE
            and block.speaker_id is not None
        )
    )
    rolebooks = [derive_rolebook(screenplay, character_id) for character_id in character_ids]

    reference_report = validate_references(
        source_spans=inputs.document.spans,
        structure=corrected_structure,
        screenplay=screenplay,
        rolebooks=rolebooks,
    )
    evidence_report = validate_evidence_integrity(
        source_spans=inputs.document.spans,
        structure=corrected_structure,
        screenplay=screenplay,
    )
    rolebook_report = validate_rolebook_consistency(
        screenplay=screenplay,
        rolebooks=rolebooks,
    )

    assert reference_report.passed is True
    assert evidence_report.passed is True
    assert rolebook_report.passed is True
    derived_line_ids = [
        line.line_id
        for rolebook in rolebooks
        for scene in rolebook.scenes
        for line in scene.core.lines
    ]
    screenplay_line_ids = [
        block.line_id
        for block in screenplay_scene.blocks
        if block.block_type is ScreenplayBlockType.DIALOGUE
    ]
    assert sorted(derived_line_ids) == sorted(screenplay_line_ids)

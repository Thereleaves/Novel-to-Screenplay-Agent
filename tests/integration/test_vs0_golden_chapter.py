"""Fixture-driven VS-0 integration across parser, Domain, review, correction, and screenplay."""

from packages.agent import RunLifecycleStatus, needs_review
from packages.domain import Phase, ReviewStatus
from scripts.vs0_fixture import (
    fixture_reference_errors,
    initial_review_status,
    load_golden_inputs,
    load_test_screenplay_scene,
    pending_dialogue_ids,
    resolve_golden_reviews,
    review_flow_reaches_adapt,
    screenplay_reference_errors,
)


def test_vs0_parser_matches_golden_spans():
    inputs = load_golden_inputs()

    actual = [span.model_dump(mode="json") for span in inputs.document.spans]
    expected = [span.model_dump(mode="json") for span in inputs.fixture_spans]
    assert actual == expected
    assert len({span.id for span in inputs.document.spans}) == len(actual)
    assert inputs.structure.schema_version == "0.1"
    assert fixture_reference_errors(inputs) == []


def test_vs0_review_flow_reaches_adapt():
    inputs = load_golden_inputs()
    pending_ids = pending_dialogue_ids(inputs.structure)
    assert pending_ids == [
        line.id
        for line in inputs.structure.dialogues
        if line.review_status is ReviewStatus.PENDING
    ]

    flow = resolve_golden_reviews(inputs.structure)
    status = initial_review_status(flow)
    assert needs_review(flow.initial_state) is True
    assert status.review_required is True
    assert status.status is RunLifecycleStatus.WAITING_REVIEW

    for resolution in flow.resolutions[:-1]:
        assert resolution.remaining > 0
        assert resolution.next_phase is Phase.REVIEW
    assert flow.resolutions[-1].remaining == 0
    assert flow.resolutions[-1].next_phase is Phase.ADAPT
    assert flow.final_state.pending_review_ids == []
    assert flow.final_state.phase is Phase.ADAPT
    assert flow.final_state.lifecycle_status is RunLifecycleStatus.PENDING
    assert pending_dialogue_ids(flow.corrected_structure) == []
    assert review_flow_reaches_adapt(flow) is True


def test_vs0_screenplay_fixture_has_valid_evidence():
    inputs = load_golden_inputs()
    flow = resolve_golden_reviews(inputs.structure)
    fixture_metadata, screenplay_scene = load_test_screenplay_scene()

    assert review_flow_reaches_adapt(flow) is True
    assert fixture_metadata == {
        "status": "TEST_ONLY",
        "source": "B expected StoryStructure mechanical DialogueLine mapping",
        "real_model_output": False,
        "real_adapt_generation": "PENDING",
    }
    assert screenplay_scene.source_scene_id in {
        scene.id for scene in flow.corrected_structure.scenes
    }
    assert screenplay_scene.blocks
    assert screenplay_reference_errors(inputs, screenplay_scene) == []

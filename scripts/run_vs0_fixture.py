"""Run the deterministic, fixture-driven VS-0 smoke demonstration."""

from vs0_fixture import (
    fixture_reference_errors,
    initial_review_status,
    load_golden_inputs,
    load_test_screenplay_scene,
    resolve_golden_reviews,
    review_flow_reaches_adapt,
    screenplay_reference_errors,
)

from packages.agent import RunLifecycleStatus
from packages.domain import Phase


def main() -> None:
    inputs = load_golden_inputs()
    actual_spans = [span.model_dump(mode="json") for span in inputs.document.spans]
    fixture_spans = [span.model_dump(mode="json") for span in inputs.fixture_spans]
    if actual_spans != fixture_spans:
        raise RuntimeError("parser output does not exactly match the Golden span fixture")
    if fixture_reference_errors(inputs):
        raise RuntimeError("Golden StoryStructure contains invalid references")

    flow = resolve_golden_reviews(inputs.structure)
    initial_status = initial_review_status(flow)
    if initial_status.status is not RunLifecycleStatus.WAITING_REVIEW:
        raise RuntimeError("initial AgentState does not project WAITING_REVIEW")
    if not review_flow_reaches_adapt(flow):
        raise RuntimeError("review flow did not reach ADAPT")

    fixture_metadata, screenplay_scene = load_test_screenplay_scene()
    if fixture_metadata.get("status") != "TEST_ONLY":
        raise RuntimeError("screenplay fixture is not marked TEST_ONLY")
    if screenplay_reference_errors(inputs, screenplay_scene):
        raise RuntimeError("test-only ScreenplayScene contains invalid evidence")

    print("VS-0 Fixture Vertical Slice")
    print(f"SourceSpans: {len(inputs.document.spans)}")
    print(f"Characters: {len(inputs.structure.characters)}")
    print(f"Scenes: {len(inputs.structure.scenes)}")
    print(f"Dialogues: {len(inputs.structure.dialogues)}")
    print(f"Pending reviews: {len(flow.resolutions)}")
    print()
    for index, resolution in enumerate(flow.resolutions, start=1):
        outcome = "changed" if resolution.changed else "confirmed-no-change"
        print(f"Review {index}: resolved ({resolution.resolution_type}, {outcome})")
        print(f"Remaining: {resolution.remaining}")
    print()
    print("Phase:")
    print(f"{Phase.REVIEW.value} → {flow.resolutions[-1].next_phase.value}")
    print()
    print("ScreenplayScene:")
    print(f"VALID (TEST_ONLY, {len(screenplay_scene.blocks)} blocks)")
    print()
    print("Evidence:")
    print("VALID")
    print()
    print("VS0:")
    print("PASS")


if __name__ == "__main__":
    main()

from copy import deepcopy

import pytest

from packages.agent.narrative_output_review import build_output_review
from tests.agent.test_narrative_dispatch import inputs, run
from tests.agent.test_vs1b import RecordingFakeProvider, _raw


def fixture():
    state, story, spans, review = inputs()
    result = run(RecordingFakeProvider(_raw()), state, story, spans, review)
    return story.scenes[0], spans, review, result.screenplay_scene


def test_references_do_not_certify_background_as_current_action_or_coverage():
    args = fixture()
    before = deepcopy(args)
    report = build_output_review(*args)
    assert report["status"] == "REQUIRES_CONTENT_REVIEW"
    assert not report["publication_allowed"] and not report["semantic_approval"]
    item = report["items"][0]
    assert len(item["referencing_block_ids"]) == 2 and len(item["non_heading_block_ids"]) == 1
    assert "NON_CURRENT_EVENT_REPRESENTATION_REVIEW" in item["review_concerns"]
    assert not item["coverage_verified"]
    assert args == before


def test_heading_only_is_not_substantive_coverage():
    scene, spans, review, output = fixture()
    output.blocks = output.blocks[:1]
    item = build_output_review(scene, spans, review, output)["items"][0]
    assert "NO_NON_HEADING_REFERENCE" in item["review_concerns"]


def test_mixed_paragraph_references_do_not_disambiguate_fragments():
    scene, spans, review, output = fixture()
    text = spans[0].normalized_text
    review["paragraphs"][0]["fragments"] = [
        {"start": 0, "end": 3, "quote": text[:3], "layer": "BACKGROUND"},
        {"start": 3, "end": len(text), "quote": text[3:], "layer": "UNRESOLVED"}]
    report = build_output_review(scene, spans, review, output)
    assert report["items"][0]["referencing_block_ids"] == report["items"][1]["referencing_block_ids"]
    assert "UNRESOLVED_SOURCE_LAYER" in report["items"][1]["review_concerns"]
    assert not any(item["coverage_verified"] for item in report["items"])


@pytest.mark.parametrize("change", ["source", "layer", "output"])
def test_review_packet_is_bound_to_both_source_annotation_and_output(change):
    scene, spans, review, output = fixture()
    before = build_output_review(scene, spans, review, output)["binding"]
    if change == "source":
        spans[0].normalized_text += "changed"
        with pytest.raises(ValueError, match="STALE_NARRATIVE_REVIEW"):
            build_output_review(scene, spans, review, output)
        return
    if change == "layer":
        review["paragraphs"][0]["fragments"][0]["layer"] = "CURRENT_EVENT"
    else:
        output.blocks[-1].text += "changed"
    assert build_output_review(scene, spans, review, output)["binding"] != before


@pytest.mark.parametrize("change", ["owner", "block_owner", "foreign", "duplicate"])
def test_reject_foreign_or_ambiguous_output(change):
    scene, spans, review, output = fixture()
    if change == "owner":
        output.source_scene_id = "scene:wrong:0001"
    elif change == "block_owner":
        output.blocks[0].scene_id = "wrong"
    elif change == "foreign":
        output.blocks[0].source_span_ids = ["src:wrong:0:0"]
    else:
        output.blocks.append(output.blocks[0].model_copy(deep=True))
    with pytest.raises(ValueError, match="NARRATIVE_OUTPUT_SCOPE_MISMATCH"):
        build_output_review(scene, spans, review, output)

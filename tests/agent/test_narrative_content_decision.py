from copy import deepcopy

import pytest

from packages.agent.narrative_output_review import (
    build_output_review,
    replay_content_receipt,
    review_output,
)
from tests.agent.test_narrative_output_review import fixture


def inputs():
    args = fixture()
    packet = build_output_review(*args)
    return args, {"binding": packet["binding"], "reviewer": "HUMAN", "decisions": [
        {"span_id": i["span_id"], "start": i["start"], "end": i["end"],
         "verdict": "ACCEPT", "block_ids": i["non_heading_block_ids"], "reason": "测试显式判断",
         "attribution_checked": True, "chronology_checked": True, "uncertainty_preserved": True}
        for i in packet["items"]]}


def test_acceptance_is_scoped_judgment_not_publication_or_whole_scene_approval():
    args, decision = inputs()
    before = deepcopy((args, decision))
    receipt = review_output(*args, decision)
    assert receipt["status"] == "ANNOTATED_SCOPE_ACCEPTED"
    assert receipt["semantic_verification"] == "EXPLICIT_REVIEWER_JUDGMENT"
    assert not receipt["publication_allowed"] and not receipt["whole_scene_approved"]
    assert (args, decision) == before


@pytest.mark.parametrize("mutation", ["binding", "missing", "duplicate", "offset", "block", "heading",
                                     "empty", "repeat_block", "attribution", "chronology", "uncertainty", "blank"])
def test_invalid_or_incomplete_decisions_are_rejected(mutation):
    args, decision = inputs()
    item = decision["decisions"][0]
    if mutation == "binding":
        decision["binding"] = "0" * 64
    elif mutation == "missing":
        decision["decisions"] = []
    elif mutation == "duplicate":
        decision["decisions"] *= 2
    elif mutation == "offset":
        item["start"] += 1
    elif mutation == "block":
        item["block_ids"] = ["foreign"]
    elif mutation == "heading":
        item["block_ids"] = [args[3].blocks[0].id]
    elif mutation == "empty":
        item["block_ids"] = []
    elif mutation == "repeat_block":
        item["block_ids"] *= 2
    elif mutation == "blank":
        item["reason"] = " "
    else:
        item[{"attribution": "attribution_checked", "chronology": "chronology_checked",
              "uncertainty": "uncertainty_preserved"}[mutation]] = False
    with pytest.raises(ValueError):
        review_output(*args, decision)


def test_output_edit_invalidates_old_judgment():
    args, decision = inputs()
    args[3].blocks[-1].text += "改变内容"
    with pytest.raises(ValueError, match="STALE_NARRATIVE_OUTPUT_DECISION"):
        review_output(*args, decision)


def test_partial_annotation_acceptance_preserves_unreviewed_scope():
    from packages.agent.narrative_layer_review import narrative_context_fingerprint

    args, decision = inputs()
    scene, spans, review, _ = args
    extra = spans[0].model_copy(deep=True, update={"id": "src:doc_demo:0:1", "paragraph_index": 1})
    spans.append(extra)
    scene.source_span_ids.append(extra.id)
    review["context_fingerprint"] = narrative_context_fingerprint(scene, spans)
    decision["binding"] = build_output_review(*args)["binding"]
    receipt = review_output(*args, decision)
    assert receipt["annotation_coverage"] == "PARTIAL_SCENE"
    assert receipt["unreviewed_span_ids"] == [extra.id]
    assert not receipt["whole_scene_approved"]


def test_unresolved_cannot_be_accepted_but_rejection_is_recordable():
    args, decision = inputs()
    args[2]["paragraphs"][0]["fragments"][0]["layer"] = "UNRESOLVED"
    decision["binding"] = build_output_review(*args)["binding"]
    with pytest.raises(ValueError, match="NARRATIVE_CONTENT_NOT_ACCEPTABLE"):
        review_output(*args, decision)
    decision["decisions"][0].update(verdict="REJECT", block_ids=[], uncertainty_preserved=False)
    assert review_output(*args, decision)["status"] == "REJECTED"


@pytest.mark.parametrize("field", [None, "publication_allowed", "whole_scene_approved", "status", "extra"])
def test_serialized_receipt_is_rebuilt_not_trusted(field):
    import json

    args, decision = inputs()
    receipt = json.loads(json.dumps(review_output(*args, decision)))
    if field is None:
        assert replay_content_receipt(*args, receipt) == receipt
    else:
        receipt[field] = True
        with pytest.raises(ValueError, match="NARRATIVE_CONTENT_RECEIPT_MISMATCH"):
            replay_content_receipt(*args, receipt)

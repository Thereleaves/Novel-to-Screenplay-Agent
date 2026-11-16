import json
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import fingerprint
from packages.domain import StoryStructure
from scripts.check_borrowed_identity import inputs
from scripts.prepare_borrowed_generation import FIXTURE, replay_beat, review_beat, validate_fixture


def case():
    spans = [{"id": "src:d:0:0", "normalized_text": "先收好登记册，再倒水。"}]
    story = StoryStructure.model_validate({"scenes": [{"id": "scene:p:0001", "chapter_id": "chapter:p:0001",
        "source_span_ids": ["src:d:0:0"], "summary": "核对", "confidence": 0.9,
        "beats": ["先倒水再收好登记册。", "保留其他要点"]}]})
    args = {"expected_fingerprint": fingerprint({"structure": story.model_dump(mode="json"), "spans": spans}),
            "scene_id": story.scenes[0].id, "beat_index": 0, "before": story.scenes[0].beats[0],
            "span_id": spans[0]["id"], "quote": spans[0]["normalized_text"], "reason": "按原文纠正顺序"}
    return story, spans, args


def test_exact_source_replacement_only_changes_selected_beat_and_replays():
    story, spans, args = case()
    before = story.model_dump(mode="json")
    reviewed, receipt = review_beat(story, spans, **args)
    wanted = deepcopy(before)
    wanted["scenes"][0]["beats"][0] = spans[0]["normalized_text"]
    assert reviewed.model_dump(mode="json") == wanted
    assert story.model_dump(mode="json") == before
    assert replay_beat(story, spans, receipt) == reviewed
    with pytest.raises(ValueError, match="STALE"):
        replay_beat(reviewed, spans, receipt)


@pytest.mark.parametrize("key,value", [("expected_fingerprint", "stale"), ("scene_id", "foreign"),
    ("beat_index", -1), ("beat_index", True), ("before", "不同内容"), ("span_id", "foreign"),
    ("quote", "先收好登记册"), ("quote", ""), ("reason", " ")])
def test_invalid_review_rejected_without_mutation(key, value):
    story, spans, args = case()
    before = story.model_dump_json()
    args[key] = value
    with pytest.raises(ValueError):
        review_beat(story, spans, **args)
    assert story.model_dump_json() == before


@pytest.mark.parametrize("key,value", [("after_structure_sha256", "tampered"), ("human_signoff", True),
                                      ("replacement", "先倒水再收册")])
def test_receipt_tampering_rejected(key, value):
    story, spans, args = case()
    _, receipt = review_beat(story, spans, **args)
    receipt[key] = value
    with pytest.raises(ValueError):
        replay_beat(story, spans, receipt)


def frozen_inputs():
    fixture = json.loads(FIXTURE.read_text("utf-8"))
    fresh, _ = inputs()
    spans = fresh.checkpoint()["payload"]["spans"]
    story = StoryStructure.model_validate({"scenes": [
        {"id": r["scene_id"], "chapter_id": "chapter:fixture:1", "location": r["location"],
         "time_of_day": r["time"], "source_span_ids": [s["id"] for s in spans[r["first"]:r["last"] + 1]],
         "summary": "fixture", "confidence": 1} for r in fixture["metadata_reviews"]]})
    return fixture, spans, story


def test_frozen_events_metadata_and_order_match_source():
    validate_fixture(*frozen_inputs())


@pytest.mark.parametrize("mutation", ["event", "order", "metadata", "duplicate", "coverage"])
def test_changed_evidence_or_order_fails(mutation):
    fixture, spans, story = frozen_inputs()
    if mutation == "event":
        fixture["events"][0]["literal"] = "原文没有这句话"
    elif mutation == "order":
        fixture["event_order"][0].reverse()
    elif mutation == "metadata":
        story.scenes[0].location = "别处"
    elif mutation == "duplicate":
        fixture["metadata_reviews"][-1] = fixture["metadata_reviews"][0]
    else:
        story.scenes[0].source_span_ids.pop()
    with pytest.raises(ValueError):
        validate_fixture(fixture, spans, story)

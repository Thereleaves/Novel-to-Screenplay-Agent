from copy import deepcopy

import pytest

from packages.domain import Scene
from scripts.run_borrowed_generation import LimitedBudget, scene_checks


def case():
    spans = [{"id": "src:d:0:0", "document_id": "d", "chapter_index": 0, "paragraph_index": 0,
              "original_text": "先收册。再倒水。", "normalized_text": "先收册。再倒水。"}]
    inputs = {"spans": spans, "structure": {"dialogues": []}, "fixture": {
        "excluded_heading_indices": [], "events": [
            {"id": "book", "paragraph": 0, "literal": "先收册。"},
            {"id": "water", "paragraph": 0, "literal": "再倒水。"}], "event_order": [["book", "water"]]}}
    scene = Scene(id="scene:p:0001", chapter_id="chapter:p:0001", source_span_ids=[spans[0]["id"]],
                  summary="核对", confidence=1)
    scenes = [{"blocks": [{"id": "b1", "block_type": "ACTION", "text": spans[0]["normalized_text"],
                           "source_span_ids": scene.source_span_ids}]}]
    candidate = {"screenplay": {"scenes": scenes}}
    return inputs, scene, candidate, scenes, set(scene.source_span_ids)


def test_scene_exact_coverage_and_order_pass():
    assert scene_checks(*case())["status"] == "PASS_LITERAL_ONLY"


@pytest.mark.parametrize("text", ["先收册。", "再倒水。先收册。", "先收册。再倒水。额外内容。"])
def test_missing_reordered_or_extra_content_stops(text):
    args = case()
    args[2]["screenplay"]["scenes"][0]["blocks"][0]["text"] = text
    assert scene_checks(*args)["status"] == "REVIEW_REQUIRED"


def test_event_order_cannot_be_bypassed_by_exact_coverage():
    args = case()
    args[0]["fixture"]["event_order"][0].reverse()
    check = scene_checks(*args)
    assert check["coverage"]["status"] == "PASS_LITERAL_COVERAGE_ONLY"
    assert check["events"]["status"] == "REVIEW_REQUIRED"
    assert check["status"] == "REVIEW_REQUIRED"


def test_checks_do_not_rewrite_candidate():
    args = case()
    before = deepcopy(args)
    scene_checks(*args)
    assert args == before


def test_request_limit_precedes_http(tmp_path, monkeypatch):
    budget = LimitedBudget(tmp_path / "absent.sqlite")
    monkeypatch.setattr(budget, "status", lambda: {"new_attempts": 149})
    with pytest.raises(ValueError, match="EIGHT_REQUEST_LIMIT"):
        budget.reserve(model="deepseek-flash", messages=[], response_format=None)
    assert not budget.path.exists()

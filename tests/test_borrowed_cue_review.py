from copy import deepcopy

import pytest

from scripts.check_borrowed_identity import inputs
from scripts.review_borrowed_cues import review_terminal_colon


def candidate():
    session, expected = inputs()
    snapshot = session.snapshot()
    unit = snapshot["analysis_units"]["units"][0]
    chars = [{"id": f"c{i}", "canonical_name": name, "aliases": []}
             for i, name in enumerate(["许宁", "周岑", "陈岳"])]
    ids = {c["canonical_name"]: c["id"] for c in chars}
    lines = [{"id": f"line{i}", "speaker_id": ids[d["speaker"]], "speaker_type": "CHARACTER",
              "review_status": "NOT_REQUIRED", "text": d["text"], "cue_before": d["cue"],
              "source_span_ids": d["spans"], "scene_id": "s1"}
             for i, d in enumerate(expected) if d["spans"][0] in unit["source_span_ids"]]
    snapshot.update(status="WAITING_REVIEW", candidate={"pending_review_ids": [], "structure_review_snapshot": None,
        "story_structure": {"characters": chars, "dialogues": lines, "scenes": [{"id": "s1",
            "source_span_ids": unit["source_span_ids"], "cast_ids": list(ids.values()),
            "location": None, "time_of_day": "UNKNOWN"}]}})
    return snapshot, expected


def test_terminal_colon_is_explicit_review_without_mutation():
    snap, expected = candidate()
    snap["candidate"]["story_structure"]["dialogues"][-1]["cue_before"] = "陈岳对两人说"
    before = deepcopy(snap)
    result = review_terminal_colon(snap, expected)
    assert snap == before
    assert result["status"] == "PASS_AFTER_EXPLICIT_CUE_PUNCTUATION_REVIEW"
    assert len(result["terminal_colon_reviews"]) == 1
    assert result["terminal_colon_reviews"][0]["source_cue"] == "陈岳对两人说："


@pytest.mark.parametrize("cue", ["陈岳对许宁说", "周岑对两人说", "陈岳问两人", "陈岳对两人说，", "陈岳对两人说:", "陈岳对两人说：：", "", None])
def test_never_relax_wording_recipient_or_other_punctuation(cue):
    snap, expected = candidate()
    snap["candidate"]["story_structure"]["dialogues"][-1]["cue_before"] = cue
    with pytest.raises(ValueError):
        review_terminal_colon(snap, expected)


def test_colon_review_never_masks_changed_dialogue():
    snap, expected = candidate()
    line = snap["candidate"]["story_structure"]["dialogues"][-1]
    line.update(cue_before="陈岳对两人说", text="盒子可以打开。")
    with pytest.raises(ValueError):
        review_terminal_colon(snap, expected)

from copy import deepcopy

import pytest

from scripts.review_pure_attribution import review
from tests.test_borrowed_generation_runner import case


def example(cue="甲回答："):
    inputs, scene, candidate, prefix, covered = case()
    sid = inputs["spans"][0]["id"]
    inputs["spans"][0]["normalized_text"] = cue + "“先收册。再倒水。”"
    inputs["structure"]["characters"] = [{"id": "char:p:0001", "canonical_name": "甲"}]
    inputs["structure"]["dialogues"] = [{"id": "line:1", "scene_id": scene.id,
        "speaker_id": "char:p:0001", "speaker_type": "CHARACTER", "text": "先收册。再倒水。",
        "source_span_ids": [sid]}]
    prefix[0]["blocks"][0].update(block_type="DIALOGUE", line_id="line:1", speaker_id="char:p:0001")
    candidate["validation"] = {"passed": True}
    return inputs, scene, candidate, prefix, covered


def test_pure_attribution_is_separate_nonmutating_review():
    args = example()
    before = deepcopy(args)
    result = review(*args)
    assert result["status"] == "PASS_WITH_EXPLICIT_ATTRIBUTION_REVIEW"
    assert result["literal_audit"]["status"] == "REVIEW_REQUIRED"
    assert result["decisions"][0]["omitted"] == "甲回答："
    assert not result["semantic_approval"] and not result["published"]
    assert args == before


@pytest.mark.parametrize("cue", ["甲问乙：", "甲对乙说：", "甲没有回答：", "甲低声说：", "他回答：", "甲问：", "甲转身回答："])
def test_recipient_negation_action_pronoun_question_are_not_waived(cue):
    assert review(*example(cue))["status"] == "REVIEW_REQUIRED"


@pytest.mark.parametrize("damage", ["extra", "speaker", "order", "validation", "duplicate_name"])
def test_other_failures_remain_blocked(damage):
    args = example()
    if damage == "extra":
        args[0]["spans"][0]["normalized_text"] += "盒子没有打开。"
    elif damage == "speaker":
        args[2]["screenplay"]["scenes"][0]["blocks"][0]["speaker_id"] = "char:else"
    elif damage == "order":
        args[0]["fixture"]["event_order"][0].reverse()
    elif damage == "validation":
        args[2]["validation"]["passed"] = False
    else:
        args[0]["structure"]["characters"].append({"id": "char:p:0002", "canonical_name": "甲"})
    assert review(*args)["status"] == "REVIEW_REQUIRED"

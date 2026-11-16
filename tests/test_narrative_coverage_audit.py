from copy import deepcopy

import pytest

from scripts.audit_narrative_coverage import audit


def example():
    spans = [{"id": "s1", "normalized_text": "甲说：“停。”他没有开门。"},
             {"id": "s2", "normalized_text": "乙说：“停。”他收回手。"}]
    lines = [{"id": f"l{i}", "speaker_id": name, "speaker_type": "CHARACTER",
              "text": "停。", "source_span_ids": [f"s{i}"]} for i, name in [(1, "甲"), (2, "乙")]]
    blocks = []
    for i, name, action in [(1, "甲", "他没有开门。"), (2, "乙", "他收回手。")]:
        for kind, text, line_id in [("ACTION", f"{name}说：", None), ("DIALOGUE", "停。", f"l{i}"),
                                     ("ACTION", action, None)]:
            blocks.append({"block_type": kind, "text": text, "line_id": line_id,
                           "speaker_id": name if line_id else None, "source_span_ids": [f"s{i}"]})
    result = {"outcome": "READY_CANDIDATE", "candidate": {"screenplay": {"scenes": [{"blocks": blocks}]}}}
    return spans, {"dialogues": lines}, result


def test_exact_repeated_dialogue_events_and_actions_pass_without_mutation():
    args = example()
    before = deepcopy(args)
    report = audit(*args)
    assert report["status"] == "PASS_LITERAL_COVERAGE_ONLY"
    assert report["semantic_approval"] is False
    assert args == before


@pytest.mark.parametrize("mutation", ["action_missing", "negation", "speaker", "source", "repeated_line",
                                      "order", "multi_source", "uncited", "paraphrase"])
def test_mutations_never_receive_literal_approval(mutation):
    args = example()
    blocks = args[2]["candidate"]["screenplay"]["scenes"][0]["blocks"]
    if mutation == "action_missing":
        blocks.pop(2)
    elif mutation == "negation":
        blocks[2]["text"] = "他开门了。"
    elif mutation == "speaker":
        blocks[1]["speaker_id"] = "乙"
    elif mutation == "source":
        blocks[1]["source_span_ids"] = ["s2"]
    elif mutation == "repeated_line":
        blocks.pop(4)
    elif mutation == "order":
        blocks[:] = blocks[3:] + blocks[:3]
    elif mutation == "multi_source":
        blocks[2]["source_span_ids"] = ["s1", "s2"]
    elif mutation == "uncited":
        blocks[2]["source_span_ids"] = []
    else:
        blocks[2]["text"] = "门仍关着，他并未开门。"
    assert audit(*args)["status"] == "REVIEW_REQUIRED"


def test_exclusions_must_be_explicit_valid_source_ids():
    with pytest.raises(ValueError, match="EXCLUSION"):
        audit(*example(), excluded_span_ids=["unknown"])


def test_no_candidate_is_not_a_pass():
    spans, structure, _ = example()
    assert audit(spans, structure, None)["status"] == "NO_COMPLETE_CANDIDATE"


def test_empty_or_fully_excluded_source_cannot_pass():
    spans, structure, result = example()
    for source, excluded in [([], []), (spans, ["s1", "s2"])]:
        with pytest.raises(ValueError, match="EXCLUSION"):
            audit(source, structure, result, excluded_span_ids=excluded)


def test_title_citation_does_not_count_as_body_coverage():
    spans, structure, result = example()
    blocks = result["candidate"]["screenplay"]["scenes"][0]["blocks"]
    blocks[:] = blocks[:3] + [{"block_type": "SCENE_HEADING", "text": "标题", "source_span_ids": ["s2"]}]
    report = audit(spans, structure, result)
    assert report["paragraph_counts"]["NO_BODY_REFERENCE"] == 1
    assert not report["dialogue_events_exact"]


def test_multi_source_reference_is_not_misreported_as_missing_reference():
    spans, structure, result = example()
    blocks = result["candidate"]["screenplay"]["scenes"][0]["blocks"]
    blocks[:] = [{"block_type": "ACTION", "text": "两人停下来。", "source_span_ids": ["s1", "s2"]}]
    report = audit(spans, structure, result)
    assert report["paragraph_counts"] == {"MULTISOURCE_REVIEW_REQUIRED": 2}
    assert report["status"] == "REVIEW_REQUIRED"

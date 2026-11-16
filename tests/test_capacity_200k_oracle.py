from copy import deepcopy

import pytest

from scripts.check_capacity_200k import fresh_session
from scripts.check_capacity_200k_oracle import review
from scripts.continue_capacity_200k import review_partition


def ready():
    initial = fresh_session()
    snapshot = initial.snapshot()
    unit = snapshot["analysis_units"]["units"][0]
    spans = initial.checkpoint()["payload"]["spans"]
    quoted = next(s["id"] for s in spans if '苏晚说：“我记住了。”' in s["normalized_text"])
    snapshot["status"] = "WAITING_REVIEW"
    snapshot["candidate"] = {"pending_review_ids": [], "structure_review_snapshot": None,
        "story_structure": {"characters": [{"id": "char:capacity-200k:0001", "canonical_name": "苏晚"}],
            "scenes": [{"source_span_ids": unit["source_span_ids"], "location": "第1号登记室",
                        "time_of_day": "DAY", "cast_ids": ["char:capacity-200k:0001"]}],
            "dialogues": [{"text": "我记住了。", "speaker_id": "char:capacity-200k:0001",
                           "source_span_ids": [quoted], "cue_before": "苏晚说："}]}}
    return snapshot


def test_fixed_oracle_preserves_input_and_explicit_decision():
    snapshot = ready()
    before = deepcopy(snapshot)
    result = review(snapshot)
    assert result["decisions"] == {"char:capacity-200k:0001": None}
    assert result["semantic_quality_verified"] is False
    assert before == snapshot


@pytest.mark.parametrize("change", ["review", "speaker", "source", "time", "location", "text", "cue", "extra_scene"])
def test_fixed_oracle_rejects_drift(change):
    snapshot = ready()
    candidate = snapshot["candidate"]
    story = candidate["story_structure"]
    if change == "review":
        candidate["pending_review_ids"] = ["needs-review"]
    elif change == "speaker":
        story["dialogues"][0]["speaker_id"] = "other"
    elif change == "source":
        story["scenes"][0]["source_span_ids"] = []
    elif change == "time":
        story["scenes"][0]["time_of_day"] = "NIGHT"
    elif change == "location":
        story["scenes"][0]["location"] = "第2号登记室"
    elif change == "text":
        story["dialogues"][0]["text"] = "我忘记了。"
    elif change == "cue":
        story["dialogues"][0]["cue_before"] = None
    else:
        story["scenes"].append(deepcopy(story["scenes"][0]))
    with pytest.raises(ValueError):
        review(snapshot)


def partitioned():
    snapshot = ready()
    scene = snapshot["candidate"]["story_structure"]["scenes"][0]
    first, second = deepcopy(scene), deepcopy(scene)
    first["source_span_ids"] = scene["source_span_ids"][:2]
    second["source_span_ids"] = scene["source_span_ids"][2:]
    snapshot["candidate"]["story_structure"]["scenes"] = [first, second]
    return snapshot


def test_partition_protocol_does_not_rewrite_original_candidate_or_old_failure():
    snapshot = partitioned()
    before = deepcopy(snapshot)
    with pytest.raises(ValueError, match="SCENE_COUNT"):
        review(snapshot)
    result = review_partition(snapshot)
    assert result["scene_count"] == 2 and result["original_scene_count_rule_passed"] is False
    assert snapshot == before


@pytest.mark.parametrize("change", ["duplicate", "missing", "reordered", "location", "time", "speaker"])
def test_partition_protocol_still_rejects_real_source_and_metadata_errors(change):
    snapshot = partitioned()
    scenes = snapshot["candidate"]["story_structure"]["scenes"]
    if change == "duplicate":
        scenes[1]["source_span_ids"].insert(0, scenes[0]["source_span_ids"][-1])
    elif change == "missing":
        scenes[1]["source_span_ids"].pop()
    elif change == "reordered":
        scenes[1]["source_span_ids"].reverse()
    elif change == "location":
        scenes[1]["location"] = "别处"
    elif change == "time":
        scenes[1]["time_of_day"] = "NIGHT"
    else:
        snapshot["candidate"]["story_structure"]["dialogues"][0]["speaker_id"] = "other"
    with pytest.raises(ValueError):
        review_partition(snapshot)

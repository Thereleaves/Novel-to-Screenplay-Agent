"""The one-off review cannot turn altered source, identity or events into a pass."""
import os
from copy import deepcopy

import pytest

from scripts import verify_fresh_workflow_result as review


@pytest.fixture
def state():
    return {
        "source_spans": [
            {"id": review.SPAN, "normalized_text": "老梁说：“先别封。”"},
            {"id": review.IDENTITY_SPAN, "normalized_text": "江岚平时叫他老梁，沈禾也清楚老梁就是梁松。"},
        ],
        "snapshot": {"accepted_structure": {
            "characters": [{"id": review.SPEAKER, "canonical_name": "梁松", "aliases": ["老梁"]}],
            "dialogues": [{"id": review.LINE, "speaker_id": review.SPEAKER, "speaker_type": "CHARACTER",
                           "text": "先别封。", "source_span_ids": [review.SPAN]}],
        }},
        "generation_result": {"candidate": {"screenplay": {"scenes": [{"blocks": [
            {"id": review.BLOCK, "line_id": review.LINE, "speaker_id": review.SPEAKER,
             "block_type": "DIALOGUE", "text": "先别封。", "source_span_ids": [review.SPAN],
             "transformation_type": "QUOTE"},
        ]}]}}},
    }


def test_one_off_review_preserves_evidence_and_explicit_limits(state):
    before = deepcopy(state)
    result = review.review_alias_attribution(state)
    assert result["omitted"] == "老梁说："
    assert result["decision"] == "NONBLOCKING_PURE_REGISTERED_ALIAS_ATTRIBUTION"
    assert "not a general automatic exception" in result["limits"]
    assert state == before


@pytest.mark.parametrize("text", ["老梁对江岚说：“先别封。”", "老梁摇头说：“先别封。”",
                                   "老梁没有说：“先别封。”", "老梁说：“快封上。”"])
def test_no_recipient_action_negation_or_utterance_waiver(state, text):
    state["source_spans"][0]["normalized_text"] = text
    with pytest.raises(ValueError, match="PURE_ALIAS_CUE_CHANGED"):
        review.review_alias_attribution(state)


def test_source_must_explicitly_bind_alias(state):
    state["source_spans"][1]["normalized_text"] = "沈禾不清楚老梁是不是梁松。"
    with pytest.raises(ValueError, match="EXPLICIT_IDENTITY_REQUIRED"):
        review.review_alias_attribution(state)


@pytest.mark.parametrize("change", ["missing", "collision", "wrong-id", "wrong-canonical"])
def test_registered_identity_cannot_be_inferred(state, change):
    characters = state["snapshot"]["accepted_structure"]["characters"]
    if change == "missing":
        characters[0]["aliases"] = []
    elif change == "collision":
        characters.append({"id": "other", "canonical_name": "他人", "aliases": ["老梁"]})
    elif change == "wrong-id":
        characters[0]["id"] = "other"
    else:
        characters[0]["canonical_name"] = "他人"
    with pytest.raises(ValueError, match="UNIQUE_REGISTERED_ALIAS_REQUIRED"):
        review.review_alias_attribution(state)


@pytest.mark.parametrize(("field", "value"), [
    ("speaker_id", "other"), ("line_id", "other"), ("text", "封上。"),
    ("source_span_ids", [review.SPAN, "other"]), ("block_type", "ACTION"),
    ("transformation_type", "PARAPHRASE"),
])
def test_generated_event_is_immutable(state, field, value):
    state["generation_result"]["candidate"]["screenplay"]["scenes"][0]["blocks"][0][field] = value
    with pytest.raises(ValueError, match="CANDIDATE_DIALOGUE_CHANGED"):
        review.review_alias_attribution(state)


def test_duplicate_occurrence_is_not_one_event(state):
    blocks = state["generation_result"]["candidate"]["screenplay"]["scenes"][0]["blocks"]
    blocks.append(deepcopy(blocks[0]))
    with pytest.raises(ValueError, match="ONE_BOUND_DIALOGUE_BLOCK_REQUIRED"):
        review.review_alias_attribution(state)


def test_historical_readback_preserves_both_plans():
    recorded = {"implementation": {review.GUARD: review.RECORDED_GUARD, "other": "unchanged"},
                "budget": 177}
    current = deepcopy(recorded)
    current["implementation"][review.GUARD] = review.CURRENT_GUARD
    before = deepcopy((recorded, current))
    assert review.historical_plan(current, recorded) == recorded
    assert (recorded, current) == before


@pytest.mark.parametrize("change", ["old-guard", "new-guard", "other-code", "budget", "source"])
def test_historical_readback_is_not_a_general_frozen_hash_bypass(change):
    recorded = {"implementation": {review.GUARD: review.RECORDED_GUARD, "other": "unchanged"},
                "budget": 177, "source": "original"}
    current = deepcopy(recorded)
    current["implementation"][review.GUARD] = review.CURRENT_GUARD
    if change == "old-guard":
        recorded["implementation"][review.GUARD] = "unknown"
    elif change == "new-guard":
        current["implementation"][review.GUARD] = "unknown"
    elif change == "other-code":
        current["implementation"]["other"] = "changed"
    else:
        current[change] = "changed"
    with pytest.raises(ValueError):
        review.historical_plan(current, recorded)


def test_actual_frozen_run_verifies_without_calls_or_changes():
    if os.environ.get("LIVE_BROWSER_EVIDENCE") != "1":
        pytest.skip("Requires private frozen fresh-story evidence")
    paths = [p for p in review.DIRECTORY.iterdir() if p.is_file()]
    before = {p: review.sha(p) for p in paths}
    result = review.verify()
    assert result["content"]["raw_automated_verdict"] == "REVIEW_REQUIRED"
    assert not result["human_signoff"] and not result["semantic_approval"]
    assert result["same_candidate_diagnostic_inputs"]["model_calls"] == 0
    assert result["budget"]["new_attempts"] == 177
    assert before == {p: review.sha(p) for p in paths}

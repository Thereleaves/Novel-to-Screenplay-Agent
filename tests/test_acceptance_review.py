"""Safety boundaries of opt-in synthetic review automation, no network model."""

import copy

import pytest

from scripts.acceptance_review import (
    assert_review_preserves_source,
    exercise_review,
    plan_synthetic_review,
)
from tests.integration.test_upload_analysis_chain import env, settled, start, upload  # noqa: F401


def snapshot():
    return {
        "run_status": {"phase": "REVIEW", "status": "WAITING_REVIEW"},
        "structure": {
            "scenes": [{"cast_ids": ["char:p:1"]}],
            "characters": [{"id": "char:p:1", "canonical_name": "林澈"}],
            "dialogues": [{"id": "line:p:1", "text": "你来了。", "speaker_type": "UNKNOWN",
                           "speaker_id": None, "review_status": "PENDING"}],
        },
    }


def expected():
    return {"review_assignments": [{"text": "你来了。", "to_speaker": "林澈",
                                  "basis": "SYNTHETIC_AUTHOR_CHOICE_NOT_SOURCE_INFERENCE"}]}


@pytest.mark.parametrize("damage", [
    None, "text", "confidence", "evidence_level", "cue_before", "source_span_ids",
    "scene", "character", "extra_line",
])
def test_review_fidelity_guard_rejects_non_decision_changes(damage):
    before = snapshot()["structure"]
    before["dialogues"][0].update(
        confidence=0.3, evidence_level="E4", cue_before="他低声说：",
        source_span_ids=["src:p:0:0"],
    )
    after = copy.deepcopy(before)
    item = {"line_id": "line:p:1", "to_character_id": "char:p:1"}
    after["dialogues"][0].update(
        speaker_id="char:p:1", speaker_type="CHARACTER", review_status="APPROVED",
    )
    if damage == "scene":
        after["scenes"][0]["summary"] = "changed"
    elif damage == "character":
        after["characters"][0]["canonical_name"] = "changed"
    elif damage == "extra_line":
        after["dialogues"].append(copy.deepcopy(after["dialogues"][0]))
    elif damage:
        after["dialogues"][0][damage] = "changed"
    original = copy.deepcopy((before, after))
    if damage:
        with pytest.raises(ValueError, match="changed source"):
            assert_review_preserves_source(before, after, item)
    else:
        assert_review_preserves_source(before, after, item)
    assert (before, after) == original


@pytest.mark.parametrize("damage", [
    "none", "not_waiting", "empty_choices", "missing_basis", "wrong_target", "duplicate_name",
    "known_speaker", "duplicate_text", "duplicate_choice", "outside_cast", "multiple_scenes",
])
def test_only_explicit_unambiguous_author_choices_covering_all_unknowns_are_allowed(damage):
    data, oracle = snapshot(), expected()
    story = data["structure"]
    if damage == "not_waiting":
        data["run_status"]["status"] = "PENDING"
    elif damage == "empty_choices":
        oracle["review_assignments"] = []
    elif damage == "missing_basis":
        oracle["review_assignments"][0].pop("basis")
    elif damage == "wrong_target":
        oracle["review_assignments"][0]["to_speaker"] = "别的人"
    elif damage == "duplicate_name":
        story["characters"].append({"id": "char:p:2", "canonical_name": "林澈"})
    elif damage == "known_speaker":
        story["dialogues"][0].update(speaker_type="CHARACTER", speaker_id="char:p:1")
    elif damage == "duplicate_text":
        story["dialogues"].append({**story["dialogues"][0], "id": "line:p:2"})
        oracle["review_assignments"] *= 2
    elif damage == "duplicate_choice":
        story["dialogues"].append({**story["dialogues"][0], "id": "line:p:2", "text": "另一句。"})
        oracle["review_assignments"] *= 2
    elif damage == "outside_cast":
        story["scenes"][0]["cast_ids"] = []
    elif damage == "multiple_scenes":
        story["scenes"] *= 2
    before = copy.deepcopy((data, oracle))
    if damage == "none":
        assert plan_synthetic_review(data, oracle) == [{"line_id": "line:p:1", "to_character_id": "char:p:1"}]
    else:
        with pytest.raises(ValueError):
            plan_synthetic_review(data, oracle)
    assert (data, oracle) == before


def test_review_helper_probes_then_applies_through_actual_http_without_generation(env):  # noqa: F811
    client, provider, _ = env
    original = provider.generate_json

    async def unknown(**kwargs):
        raw = await original(**kwargs)
        if kwargs["stage"] == "ATTRIBUTE_DIALOGUE":
            payload = raw.model_dump(mode="json")
            payload["lines"][0].update(speaker_type="UNKNOWN", speaker_id=None)
            return kwargs["response_model"].model_validate(payload)
        return raw

    provider.generate_json = unknown  # test-only fake output; not real-model evidence.
    pid, _ = upload(client)
    rid = start(client, pid)
    assert settled(client, rid)["status"] == "WAITING_REVIEW"
    before = client.get(f"/api/runs/{rid}/structure").json()
    probe = exercise_review(client, rid, expected())
    assert probe["status"] == "WAITING_REVIEW" and probe["applied"] == []
    assert client.get(f"/api/runs/{rid}/structure").json() == before
    accepted = exercise_review(client, rid, expected(), apply=True)
    assert accepted["status"] == "PENDING"
    assert accepted["applied"][0]["receipt_replay_identical"]
    assert accepted["applied"][0]["source_and_unrelated_structure_preserved"]
    assert provider.calls == ["EXTRACT_STRUCTURE", "ATTRIBUTE_DIALOGUE"]
    after = client.get(f"/api/runs/{rid}/structure").json()["structure"]["dialogues"][0]
    assert after["speaker_type"] == "CHARACTER" and after["review_status"] == "APPROVED"
    assert after["confidence"] == 0.3

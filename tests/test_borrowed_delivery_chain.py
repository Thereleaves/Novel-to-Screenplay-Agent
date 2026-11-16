from copy import deepcopy

import pytest

from scripts.check_borrowed_delivery_chain import validate_bridge
from scripts.prepare_borrowed_generation import review_beat
from tests.test_borrowed_generation_preflight import case


def bridge():
    story, spans, args = case()
    reviewed, receipt = review_beat(story, spans, **args)
    original = story.model_dump(mode="json")
    snapshot = {"status": "COMPLETE_ANALYSIS", "publication_allowed": False, "accepted_structure": original}
    artifact = f"experimental-structure:borrowed-identity:reviewed-{receipt['after_structure_sha256']}"
    prepared = {"spans": spans, "structure": reviewed.model_dump(mode="json"),
                "structure_artifact_id": artifact, "state": {"structure_artifact_id": artifact}}
    return snapshot, spans, original, receipt, prepared, deepcopy(prepared)


def test_matching_reviewed_delivery_bridge_does_not_mutate_inputs():
    args = bridge()
    before = deepcopy(args)
    validate_bridge(*args)
    assert args == before


@pytest.mark.parametrize("damage", ["status", "published", "original", "source", "review", "receipt",
                                  "generated", "artifact", "state_artifact"])
def test_cross_stage_substitution_is_rejected(damage):
    snapshot, spans, original, receipt, prepared, generated = bridge()
    if damage == "status":
        snapshot["status"] = "WAITING_REVIEW"
    elif damage == "published":
        snapshot["publication_allowed"] = True
    elif damage == "original":
        original = deepcopy(original)
        original["scenes"][0]["summary"] = "changed"
    elif damage == "source":
        spans = deepcopy(spans)
        spans[0]["normalized_text"] = "changed"
    elif damage == "review":
        prepared["structure"]["scenes"][0]["summary"] = "unreviewed"
    elif damage == "receipt":
        receipt["reason"] = ""
    elif damage == "generated":
        generated["structure"]["scenes"][0]["beats"][0] = "substituted"
    else:
        if damage == "artifact":
            prepared["structure_artifact_id"] = "foreign"
        else:
            prepared["state"]["structure_artifact_id"] = "foreign"
        generated = deepcopy(prepared)
    with pytest.raises(ValueError):
        validate_bridge(snapshot, spans, original, receipt, prepared, generated)

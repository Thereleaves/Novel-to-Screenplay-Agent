import pytest

from scripts.verify_borrowed_v015 import LimitedBudget, validate_resume


def stopped():
    return {"error": "CHAPTER_ANALYSIS_FAILED", "candidate": None,
        "analysis_units": {"accepted_units": 1, "current_unit_index": 1},
        "accepted_structure": {"characters": [1, 2, 3], "dialogues": list(range(6))}}


def test_expected_checkpoint_can_resume():
    validate_resume(stopped())


@pytest.mark.parametrize("mutation", ["error", "candidate", "accepted", "unit", "characters", "dialogues"])
def test_different_checkpoint_is_rejected(mutation):
    snapshot = stopped()
    if mutation == "error":
        snapshot["error"] = None
    elif mutation == "candidate":
        snapshot["candidate"] = {"unresolved": True}
    elif mutation == "accepted":
        snapshot["analysis_units"]["accepted_units"] = 0
    elif mutation == "unit":
        snapshot["analysis_units"]["current_unit_index"] = 2
    else:
        snapshot["accepted_structure"][mutation] = []
    with pytest.raises(ValueError, match="EXPECTED_STOPPED_SECOND_CHAPTER_REQUIRED"):
        validate_resume(snapshot)


def test_request_cap_precedes_http(tmp_path, monkeypatch):
    budget = LimitedBudget(tmp_path / "absent.sqlite")
    monkeypatch.setattr(budget, "status", lambda: {"new_attempts": 145})
    with pytest.raises(ValueError, match="EIGHT_REQUEST_LIMIT"):
        budget.reserve(model="deepseek-flash", messages=[], response_format=None)
    assert not budget.path.exists()

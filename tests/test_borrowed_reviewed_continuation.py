import pytest

from scripts.continue_borrowed_reviewed import LimitedBudget, validate_resume


def snapshot():
    return {"error": None, "candidate": {"pending_review_ids": [], "structure_review_snapshot": {"version": 2}},
            "analysis_units": {"accepted_units": 1, "current_unit_index": 1},
            "accepted_structure": {"characters": [1, 2, 3], "dialogues": list(range(6))},
            "entity_identity_reviews": [{"unit_index": 1}]}


def test_reviewed_checkpoint_resume():
    validate_resume(snapshot())


@pytest.mark.parametrize("change", ["error", "candidate", "pending", "review", "unit", "history"])
def test_unexpected_resume_is_rejected(change):
    state = snapshot()
    if change == "error":
        state["error"] = "FAILED"
    elif change == "candidate":
        state["candidate"] = None
    elif change == "pending":
        state["candidate"]["pending_review_ids"] = ["issue"]
    elif change == "review":
        state["candidate"]["structure_review_snapshot"] = None
    elif change == "unit":
        state["analysis_units"]["current_unit_index"] = 2
    else:
        state["entity_identity_reviews"] = []
    with pytest.raises(ValueError, match="REVIEWED_SECOND_CHAPTER_REQUIRED"):
        validate_resume(state)


def test_call_cap_blocks_before_missing_ledger_access(tmp_path, monkeypatch):
    budget = LimitedBudget(tmp_path / "absent.sqlite")
    monkeypatch.setattr(budget, "status", lambda: {"new_attempts": 146})
    with pytest.raises(ValueError, match="EIGHT_REQUEST_LIMIT"):
        budget.reserve(model="deepseek-flash", messages=[], response_format=None)
    assert not budget.path.exists()

import os
from copy import deepcopy

import pytest

from scripts import review_fresh_quality as review
from tests.test_chapter_quality import saved  # noqa: F401


async def test_reservations_preserve_scores_and_bind_reason(saved, monkeypatch):  # noqa: F811
    report = saved[4]["reports"][0]
    target, item = next(iter(report["assessment"]["constraints"].items()))
    record = {"report": {"reports": [report]}}
    before = deepcopy(record)
    monkeypatch.setattr(review, "RESERVATIONS", [(0, "constraint", target,
        "CONCLUSION_REASON_CONFLICT", item["reason"], "合成复核异议")])
    result = review.review(record)
    assert record == before and not result["model_report_modified"]
    assert result["gates"][0]["findings"][0]["report_quote"] == item["reason"]
    record["report"]["reports"][0]["assessment"]["constraints"][target]["reason"] = "另一份不同理由"
    with pytest.raises(ValueError, match="REVIEW_FINDING_BINDING_MISMATCH"):
        review.review(record)


@pytest.mark.skipif(os.environ.get("LIVE_BROWSER_EVIDENCE") != "1", reason="private real scoring trial required")
async def test_real_review_readonly():
    paths = list(review.trial.OUTPUT.iterdir())
    hashes = {p: review.trial.sha(p) for p in paths}
    result = await review.execute()
    assert result["states"] == ["NEEDS_REVIEW", "NEEDS_REVIEW", "AWAITING_HUMAN_CONFIRMATION"]
    assert result["model_calls"] == 0 and not result["writes"]
    assert hashes == {p: review.trial.sha(p) for p in paths}

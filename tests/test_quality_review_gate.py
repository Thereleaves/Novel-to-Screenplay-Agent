from copy import deepcopy

import pytest

from packages.agent.dialogue_proposal import digest
from packages.agent.quality_review_gate import quality_review_gate
from tests.test_chapter_quality import saved  # noqa: F401


@pytest.mark.asyncio
async def test_nulls_uncertainties_keep_report_and_database_unchanged(saved):  # noqa: F811
    store, _, _, _, bundle, provider = saved
    report = bundle["reports"][0]
    before, frozen, calls = store.path.read_bytes(), deepcopy(report), len(provider.calls)
    gate = quality_review_gate(report)
    assert gate["state"] == "NEEDS_REVIEW"
    assert gate["human_confirmation_required"] and not gate["automatic_adoption_allowed"]
    assert gate["report_sha256"] == digest(frozen)
    assert report == frozen and store.path.read_bytes() == before and len(provider.calls) == calls


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["all_pass", "fail", "intermediate", "unsupported"])
async def test_high_scores_never_authorize_adoption_or_hide_risk(saved, kind):  # noqa: F811
    report = deepcopy(saved[4]["reports"][0])
    for item in report["assessment"]["constraints"].values(): item["result"] = "PASS"
    for item in report["assessment"]["dimensions"].values(): item["score"] = 5
    report["requires_human_review"] = False
    first = next(iter(report["assessment"]["constraints"]))
    if kind == "fail": report["assessment"]["constraints"][first]["result"] = "FAIL"
    if kind == "intermediate": report["assessment"]["dimensions"]["naturalness"]["score"] = 4
    if kind == "unsupported": report["unsupported_score_dimensions"] = ["character_consistency"]
    gate = quality_review_gate(report)
    assert gate["state"] == ("AWAITING_HUMAN_CONFIRMATION" if kind == "all_pass" else
                             "BLOCKED" if kind == "fail" else "NEEDS_REVIEW")
    assert gate["human_confirmation_required"] and not gate["automatic_publication_allowed"]


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", [None, "hash", "target", "quote", "duplicate"])
async def test_explicit_findings_are_bound_and_can_only_add_risk(saved, mutation):  # noqa: F811
    report = deepcopy(saved[4]["reports"][0])
    target = next(iter(report["assessment"]["constraints"]))
    report["assessment"]["constraints"][target].update(result="PASS", reason="仍存在未解决的风险")
    finding = {"report_sha256": digest(report), "reviewer": "test-agent", "reviewer_kind": "AGENT",
        "target_kind": "constraint", "target": target, "code": "CONCLUSION_REASON_CONFLICT",
        "severity": "BLOCK", "report_quote": "存在未解决的风险", "explanation": "测试：理由和PASS不一致"}
    if mutation == "hash": finding["report_sha256"] = "0" * 64
    if mutation == "target": finding["target"] = "foreign"
    if mutation == "quote": finding["report_quote"] = "伪造文字"
    findings = [finding, finding] if mutation == "duplicate" else [finding]
    frozen = deepcopy(report)
    if mutation:
        with pytest.raises(ValueError): quality_review_gate(report, findings=findings)
    else:
        gate = quality_review_gate(report, findings=findings)
        assert gate["state"] == "BLOCKED"
        assert gate["findings"][0]["reviewer_kind"] == "AGENT"
        assert gate["free_text_consistency"] == "NOT_AUTOMATICALLY_VERIFIED"
        assert report["assessment"]["constraints"][target]["result"] == "PASS"
    assert report == frozen


@pytest.mark.asyncio
async def test_free_text_keywords_do_not_fake_semantic_verification(saved):  # noqa: F811
    report = deepcopy(saved[4]["reports"][0])
    for item in report["assessment"]["constraints"].values():
        item.update(result="PASS", reason="不得忽略风险，且无法自动判定是否有矛盾")
    for item in report["assessment"]["dimensions"].values(): item["score"] = 5
    gate = quality_review_gate(report)
    assert gate["state"] == "AWAITING_HUMAN_CONFIRMATION"
    assert gate["free_text_consistency"] == "NOT_AUTOMATICALLY_VERIFIED"
    assert not gate["findings"] and gate["human_confirmation_required"]

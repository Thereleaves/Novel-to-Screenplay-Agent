import json
from copy import deepcopy

import pytest

from packages.agent.dialogue_quality import (
    PROMPT_VERSION,
    RawQualityAssessment,
    assess_dialogue,
    build_quality_report,
)
from scripts.check_dialogue_quality_v2 import (
    ROOT,
    RUBRIC,
    initial_record,
    manifest,
    new_cases,
    read_json,
    run_trial,
)


class Fake:
    """Synthetic responses for engineering tests only, never human judgments."""

    def __init__(self, frozen, *, no_change=False, wrong_control=False, invalid=False):
        self.frozen = frozen
        self.calls = []
        self.no_change = no_change
        self.wrong_control = wrong_control
        self.invalid = invalid

    async def generate_json(self, **kwargs):
        self.calls.append(kwargs)
        body = json.loads(kwargs["messages"][-1]["content"])
        if kwargs["stage"] == "PROPOSE_DIALOGUE_WORDING":
            plan = body["plan"]
            line = next(l for l in body["source"]["lines"] if l["line_id"] == plan["target_line_id"])
            after = "。".join(plan["protected_in_order"])
            raw = {"edits": [] if self.no_change else [{"line_id": line["line_id"], "before": line["text"],
                    "after": after, "reason": "工程测试，非真实模型结果"}]}
        else:
            evidence = [{"line_id": line["line_id"], "quote": line["text"]} for line in body["lines"]]
            expected = next((c["expected"] for c in self.frozen["controls"] if c["request"] == body), {})
            raw = {"dimensions": {name: {"score": None if name in body["unassessable_dimensions"] else 3,
                        "evidence": evidence, "reason": "工程测试具体依据占位", "suggestion": "需另做实际审阅"}
                        for name in self.frozen["rubric"]["dimensions"]},
                   "constraints": {name: {"result": "PASS" if self.wrong_control else expected.get(name, "PASS"),
                        "reason": "工程测试具体依据占位", "evidence": evidence}
                        for name in self.frozen["rubric"]["hard_constraints"]}}
            if self.invalid:
                raw["dimensions"]["naturalness"]["reason"] = "无"
        return kwargs["response_model"].model_validate(raw)


@pytest.mark.asyncio
async def test_fixed_inputs_order_budget_and_real_sources_not_claimed():
    frozen = await manifest()
    assert frozen == await manifest()
    assert frozen["logical_calls_max"] == 12
    assert frozen["budget"]["max_requests"] == 16
    assert len(frozen["pairs"]) == 3 and len(frozen["controls"]) == 3
    assert len({p["original"]["scene_id"] for p in frozen["pairs"]}) == 3
    assert not frozen["human_calibration"] and not frozen["automatic_application"]
    assert {p["assessment_order"][0] for p in frozen["pairs"]} == {"original", "proposed"}
    frozen["pairs"].clear()
    assert len((await manifest())["pairs"]) == 3


@pytest.mark.asyncio
async def test_end_to_end_blinding_nulls_no_adoption_and_preserved_inputs():
    frozen = await manifest()
    before = deepcopy(frozen)
    provider, record = Fake(frozen), initial_record(frozen)
    saved = []
    await run_trial(provider, frozen, record, saved.append)
    assert frozen == before
    assert record["status"] == "COMPLETE_NEEDS_CONTENT_REVIEW"
    assert len(provider.calls) == len(saved) == 12
    assert not record["applied"] and not record["published"]
    assert record["decision"] == "KEEP_ORIGINAL" and not record["quality_improvement_established"]
    assert all(v["match"] for c in record["controls"] for v in c["checks"].values())
    for row in record["pairs"]:
        left, right = row["inputs"]["original"], row["inputs"]["proposed"]
        assert {**left, "lines": []} == {**right, "lines": []}
        assert left["lines"][1:] == right["lines"][1:]
        assert [l["speaker_id"] for l in left["lines"]] == [l["speaker_id"] for l in right["lines"]]
        for name in left["unassessable_dimensions"]:
            assert row["score_deltas_proposed_minus_original"][name] is None
    for call in provider.calls:
        if call["stage"] != "ASSESS_DIALOGUE_QUALITY":
            continue
        body = json.loads(call["messages"][-1]["content"])
        assert not {"expected", "case_id", "plan", "variant", "reports"} & body.keys()
        system = call["messages"][0]["content"]
        for clause in ("不按 line_id 或行数", "增加一个字与增加标点", "不能因为微小改动", "台词复述全部叙述动作"):
            assert clause in system
        assert call["prompt_version"] == PROMPT_VERSION


@pytest.mark.asyncio
async def test_no_change_is_retained_without_retry_or_score_shopping():
    frozen = await manifest()
    provider, record = Fake(frozen, no_change=True), initial_record(frozen)
    await run_trial(provider, frozen, record)
    assert len(provider.calls) == 6
    assert len(record["pairs"]) == 3
    assert all(p["status"] == "NO_CHANGE" and not p["reports"] for p in record["pairs"])


@pytest.mark.asyncio
async def test_control_mismatch_stops_before_any_proposal():
    frozen = await manifest()
    provider, record = Fake(frozen, wrong_control=True), initial_record(frozen)
    await run_trial(provider, frozen, record)
    assert record["status"] == "STOPPED_CONTROL_MISMATCH"
    assert len(provider.calls) == 1 and not record["pairs"]


@pytest.mark.asyncio
async def test_invalid_reason_preserves_raw_evidence_and_stops():
    frozen = await manifest()
    provider, record = Fake(frozen, invalid=True), initial_record(frozen)
    with pytest.raises(ValueError, match="ASSESSMENT_REASON_PLACEHOLDER"):
        await run_trial(provider, frozen, record)
    assert len(provider.calls) == len(record["structured_responses"]) == 1
    assert not record["pairs"]
    assert record["structured_responses"][0]["response"]["dimensions"]["naturalness"]["reason"] == "无"


@pytest.mark.asyncio
@pytest.mark.parametrize("rubric_version", ["0.1", "0.2"])
async def test_versioned_rubric_hash_and_saved_report_roundtrip(rubric_version):
    frozen = await manifest()
    from packages.agent.dialogue_quality import QualityInput
    request = QualityInput.model_validate(new_cases()[0]["original"])
    rubric = read_json(ROOT / f"notes/fixtures/dialogue_quality_rubric_v{rubric_version}.json")
    report = await assess_dialogue(Fake(frozen), request, rubric=rubric)
    assert report.rubric_version == f"dialogue-quality-{rubric_version}"
    rebuilt = build_quality_report(report.assessment, request, rubric=rubric, prompt_version=report.prompt_version)
    assert rebuilt == report
    if rubric_version == "0.2":
        with pytest.raises(ValueError, match="VERSION_MISMATCH"):
            build_quality_report(report.assessment, request, rubric=rubric, prompt_version="dialogue-quality-0.1.3")


@pytest.mark.asyncio
@pytest.mark.parametrize("field", ["dimension_boundaries", "constraint_checks", "reason_contract", "difference_contract"])
async def test_missing_v2_contract_rejected_before_network(field):
    frozen = await manifest()
    rubric = read_json(RUBRIC)
    rubric.pop(field)
    from packages.agent.dialogue_quality import QualityInput
    provider = Fake(frozen)
    with pytest.raises(ValueError, match="BOUNDARIES_REQUIRED"):
        await assess_dialogue(provider, QualityInput.model_validate(new_cases()[0]["original"]), rubric=rubric)
    assert not provider.calls


@pytest.mark.asyncio
async def test_historical_reason_policy_not_retroactively_applied():
    frozen = await manifest()
    from packages.agent.dialogue_quality import QualityInput
    request = QualityInput.model_validate(new_cases()[0]["original"])
    rubric = read_json(ROOT / "notes/fixtures/dialogue_quality_rubric_v0.1.json")
    report = await assess_dialogue(Fake(frozen, invalid=True), request, rubric=rubric)
    rebuilt = build_quality_report(RawQualityAssessment.model_validate(report.assessment.model_dump()),
        request, rubric=rubric, prompt_version="dialogue-quality-0.1.3")
    assert rebuilt.assessment.dimensions["naturalness"].reason == "无"


@pytest.mark.asyncio
async def test_new_human_packets_carry_boundaries_without_changing_legacy():
    from packages.agent.human_dialogue_review import packets, validate_study
    from scripts.dialogue_human_review import pilot_study, render_packet
    old = await pilot_study(reviewers=3)
    legacy, _ = packets(old)
    assert "dimension_boundaries" not in legacy["reviewer-1"]["rubric"]
    updated = await validate_study({**old.model_dump(), "rubric": read_json(RUBRIC)})
    public, _ = packets(updated)
    for packet in public.values():
        assert packet["rubric"]["dimension_boundaries"] == updated.rubric["dimension_boundaries"]
        assert packet["rubric"]["constraint_checks"] == updated.rubric["constraint_checks"]
        assert packet["packet_sha256"] != legacy[packet["reviewer"]]["packet_sha256"]
        html = render_packet(packet)
        assert "评分边界" in html and packet["rubric"]["difference_contract"] in html
    assert packets(old)[0] == legacy


@pytest.mark.asyncio
async def test_one_diagnostic_continuation_cannot_reset_or_expand_allowance(tmp_path, monkeypatch):
    from packages.infra.bounded_llm import RequestBudget
    from scripts import check_dialogue_quality_v2 as cli
    from scripts.dialogue_human_review import write_json
    frozen = await manifest()
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    base = tmp_path / "data/real_acceptance"
    base.mkdir(parents=True)
    old, new = base / "old", base / "new"
    old.mkdir()
    write_json(old / "manifest.json", frozen)
    write_json(old / "result.json", {"status": "FAILED", "error_type": "LLMStructuredOutputError"})
    budget = RequestBudget(old / "budget.sqlite", **frozen["budget"])
    budget.reserve([{"role": "user", "content": "test"}])
    budget.reserve([{"role": "user", "content": "test"}])
    path = cli.continuation_budget(new, deepcopy(frozen), old)
    assert path == old / "budget.sqlite"
    assert RequestBudget(path, **frozen["budget"]).status()["reserved_requests"] == 2
    altered = deepcopy(frozen)
    altered["budget"]["max_requests"] += 1
    with pytest.raises(ValueError, match="MATCHING_FAILED"):
        cli.continuation_budget(new, altered, old)
    with pytest.raises(ValueError, match="EXISTING_BUDGET"):
        cli.continuation_budget(new, deepcopy(frozen), base / "missing")
    write_json(old / "format-continuation.json", {"directory": str(new)})
    with pytest.raises(ValueError, match="ALREADY_CLAIMED"):
        cli.continuation_budget(base / "third", deepcopy(frozen), old)

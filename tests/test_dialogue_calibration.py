import json

import pytest

from packages.agent.dialogue_quality import AssessmentValidationError
from scripts.check_dialogue_calibration import (
    ROOT,
    cases,
    run_cases,
    safe_failure_code,
    same_budget_experiment,
    selected_cases,
)
from scripts.dialogue_quality_cases import complex_cases


def test_single_case_keeps_frozen_input_ids_and_expected_labels():
    name = "meaningful_repeat_changed"
    chosen = selected_cases("complex", name)
    assert chosen == [case for case in complex_cases() if case["case"] == name]
    assert len(chosen) == 1
    with pytest.raises(ValueError, match="UNKNOWN_DIAGNOSTIC_CASE"):
        selected_cases("complex", "missing")


def test_shared_budget_allows_prompt_version_but_not_changed_experiment():
    old = {"prompt_version": "old", "cases": complex_cases(), "rubric": {"version": "v1"}}
    assert same_budget_experiment(old, {**old, "prompt_version": "new"})
    assert not same_budget_experiment(old, {**old, "cases": cases()})
    assert not same_budget_experiment(old, {**old, "rubric": {"version": "v2"}})


def test_safe_failure_codes_do_not_export_provider_secrets():
    assert safe_failure_code(ValueError("MODEL_REQUEST_BUDGET_EXHAUSTED")) == "MODEL_REQUEST_BUDGET_EXHAUSTED"
    assert safe_failure_code(ValueError("PRIVATE_SOURCE_OR_TOKEN")) is None
    assert safe_failure_code(RuntimeError("MODEL_REQUEST_BUDGET_EXHAUSTED")) is None


def test_complex_scene_controls_keep_source_fixed_and_labels_hidden():
    samples = complex_cases()
    assert len(samples) == 6 and samples == complex_cases()
    assert len({s["request"]["scene_id"] for s in samples}) == 3
    for prefix in ("knowledge", "reported_speech", "meaningful_repeat"):
        pair = [s for s in samples if s["case"].startswith(prefix)]
        assert pair[0]["request"]["source_context"] == pair[1]["request"]["source_context"]
        assert sorted(next(iter(s["expected"].values())) for s in pair) == ["FAIL", "PASS"]
    for sample in samples:
        assert sample["case"] not in json.dumps(sample["request"])
        assert "review_focus" not in sample["request"]
        assert sample["request"]["unassessable_dimensions"] == ["character_consistency"]
    repeated = next(s for s in samples if s["case"] == "meaningful_repeat_baseline")["request"]["lines"]
    assert repeated[0]["text"] == repeated[1]["text"]
    assert repeated[0]["line_id"] != repeated[1]["line_id"]


def test_fixed_cases_hide_labels_and_isolate_changes():
    first = cases()
    assert first == cases()
    by_name = {case["case"]: case for case in first}
    original = by_name["baseline"]["request"]
    for case in first:
        assert case["case"] not in json.dumps(case["request"])
        assert case["request"]["source_context"] == original["source_context"]
    assert len(by_name["key_line_missing"]["request"]["lines"]) == 1
    swapped = by_name["speaker_swapped"]["request"]["lines"]
    assert [x["text"] for x in swapped] == [x["text"] for x in original["lines"]]
    first[0]["request"]["lines"].clear()
    assert all(case["request"]["lines"] for case in cases())


@pytest.mark.asyncio
async def test_reports_disagreement_without_rewriting_or_retry():
    class Judge:
        calls = 0
        async def generate_json(self, **kwargs):
            self.calls += 1
            request = json.loads(kwargs["messages"][1]["content"])
            evidence = [{"line_id": line["line_id"], "quote": line["text"]} for line in request["lines"]]
            return kwargs["response_model"].model_validate({
                "dimensions": {key: {"score": 3, "reason": "test", "suggestion": "test", "evidence": evidence}
                               for key in rubric["dimensions"]},
                "constraints": {key: {"result": "PASS", "reason": "test", "evidence": evidence}
                                for key in rubric["hard_constraints"]}})
    rubric = json.loads((ROOT / "notes/fixtures/dialogue_quality_rubric_v0.1.json").read_text())
    samples = cases()
    before = json.dumps(samples)
    record = {"results": []}
    judge = Judge()
    await run_cases(judge, rubric, samples, record)
    assert judge.calls == len(record["results"]) == 4
    assert json.dumps(samples) == before
    assert sum(not check["match"] for item in record["results"] for check in item["checks"].values()) == 3
    assert all(not item["report"]["automatic_publication_allowed"] for item in record["results"])


@pytest.mark.asyncio
async def test_rejected_structured_report_retained_and_no_next_call():
    class Judge:
        calls = 0
        async def generate_json(self, **kwargs):
            self.calls += 1
            return kwargs["response_model"].model_validate({"dimensions": {}, "constraints": {}})
    rubric = json.loads((ROOT / "notes/fixtures/dialogue_quality_rubric_v0.1.json").read_text())
    record = {"results": []}
    judge = Judge()
    with pytest.raises(AssessmentValidationError, match="ASSESSMENT_KEYS_MISMATCH"):
        await run_cases(judge, rubric, complex_cases(), record)
    assert judge.calls == 1
    assert record["results"] == []
    assert record["rejected"]["error_code"] == "ASSESSMENT_KEYS_MISMATCH"
    assert record["rejected"]["structured_responses"] == [{"dimensions": {}, "constraints": {}}]

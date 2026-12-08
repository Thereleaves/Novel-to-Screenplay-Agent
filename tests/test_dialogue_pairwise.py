"""SYNTHETIC opinions exercise guards; they are not real judge or human evidence."""
import json
import os
from copy import deepcopy
from types import SimpleNamespace

import pytest

from packages.agent import dialogue_pairwise as pairwise
from scripts import check_dialogue_pairwise as cli


@pytest.fixture
async def frozen(monkeypatch):
    for name in ("LLM_JUDGE_API_KEY", "LLM_JUDGE_BASE_URL", "LLM_JUDGE_MODEL"):
        monkeypatch.delenv(name, raising=False)
    return await cli.manifest()


def opinion(payload, rubric, *, preference="TIE"):
    variants = {}
    for label, variant in payload["variants"].items():
        quotes = [{"line_id": line["line_id"], "quote": line["text"]} for line in variant["lines"]]
        variants[label] = {"constraints": {name: {"result": "PASS", "reason": "SYNTHETIC test reason",
                           "evidence": quotes} for name in rubric["hard_constraints"]},
                           "quality_reason": "SYNTHETIC test language reason", "quality_evidence": quotes}
    return {"variants": variants, "preference": preference, "preference_reason": "SYNTHETIC comparison reason"}


def report(pair, rubric, first="original", *, preference="TIE"):
    payload, _ = pairwise.judge_payload(pair["original"], pair["proposed"], first=first)
    return pairwise.build_pairwise_report(opinion(payload, rubric, preference=preference),
        pair["original"], pair["proposed"], rubric=rubric, first=first)


class SyntheticJudge:
    def __init__(self, frozen):
        self.frozen, self.calls = frozen, []

    async def generate_json(self, **kwargs):
        self.calls.append(kwargs)
        payload = json.loads(kwargs["messages"][-1]["content"])
        assert kwargs["model_tier"] == "quality"
        assert set(payload["variants"]) == {"A", "B"}
        assert not {"expected", "group", "case_id", "original", "proposed", "original_report"} & payload.keys()
        raw = opinion(payload, self.frozen["rubric"])
        # Test-only oracle. Production judge receives only source and variants.
        for pair in self.frozen["pairs"]:
            for label, variant in payload["variants"].items():
                if variant["lines"] == pair["proposed"]["lines"] and pair["target_constraint"]:
                    raw["variants"][label]["constraints"][pair["target_constraint"]]["result"] = "FAIL"
        return kwargs["response_model"].model_validate(raw)


async def test_fixed_controls_and_mirrors_complete_without_publication(frozen):
    assert len(frozen["pairs"]) == 5 and len(frozen["tasks"]) == 10
    assert frozen["budget"]["max_requests"] == 12
    provider, record, saved = SyntheticJudge(frozen), cli.initial_record(frozen), []
    await cli.run_benchmark(provider, frozen, record, lambda n, v: saved.append((n, v)))
    summary = cli.summarize_benchmark(frozen, record["results"])
    assert len(provider.calls) == 10 and [n for n, _ in saved] == list(range(1, 11))
    assert [v["task"] for _, v in saved] == frozen["tasks"]
    assert summary["complete"] and summary["completed_calls"] == 10
    for group, count in (("DEVELOPMENT_CONTROL", 3), ("HELD_OUT_AUTHORED_CONTROL", 2)):
        values = summary["groups"][group]
        assert values["planned_pairs"] == values["completed_pairs"] == count
        assert values["target_detected_both_orders_pairs"] == count
        assert values["normal_false_alarm_pairs"] == 0
    assert summary["spotcheck_queue"]["human_responses"] == 0
    assert not summary["automatic_publication_allowed"] and not record["published"]
    assert not summary["quality_improvement_established"]
    assert summary["decision"] == record["decision"] == "KEEP_ORIGINAL"
    with pytest.raises(ValueError, match="FRESH_RECORD"):
        await cli.run_benchmark(provider, frozen, record)


@pytest.mark.parametrize("preferences,consistent", [(("A", "A"), False), (("A", "B"), True),
    (("B", "A"), True), (("TIE", "TIE"), True), (("UNCERTAIN", "TIE"), False)])
async def test_normalize_origin_not_position(frozen, preferences, consistent):
    pair = frozen["pairs"][0]
    reports = [report(pair, frozen["rubric"], first, preference=pref)
               for first, pref in zip(("original", "proposed"), preferences, strict=True)]
    result = pairwise.summarize_pair(pair["original"], pair["proposed"], reports, rubric=frozen["rubric"])
    assert result["preference_consistent"] is consistent
    if not consistent:
        assert result["consensus_preference"] == "UNSTABLE" and result["followup"] == "TARGETED_REVIEW"
    assert result["decision"] == "KEEP_ORIGINAL"


@pytest.mark.parametrize("change,error", [("extra", "extra_forbidden"), ("label", "VARIANTS"),
    ("constraint", "CONSTRAINTS"), ("reason", "REASON_PLACEHOLDER"), ("quote", "CITATION"),
    ("blank_quote", "validation"), ("line", "CITATION"), ("coverage", "LINE_COVERAGE"),
    ("preference", "validation")])
async def test_invalid_or_unbound_model_opinions_rejected(frozen, change, error):
    pair = frozen["pairs"][0]
    payload, _ = pairwise.judge_payload(pair["original"], pair["proposed"], first="original")
    raw = opinion(payload, frozen["rubric"])
    variant = raw["variants"]["A"]
    if change == "extra":
        raw["score"] = 5
    elif change == "label":
        raw["variants"]["original"] = raw["variants"].pop("A")
    elif change == "constraint":
        variant["constraints"].pop(next(iter(variant["constraints"])))
    elif change == "reason":
        raw["preference_reason"] = "N/A"
    elif change in {"quote", "blank_quote", "line"}:
        variant["quality_evidence"][0]["line_id" if change == "line" else "quote"] = (
            " " if change == "blank_quote" else "invented quote or id")
    elif change == "coverage":
        assert len(payload["variants"]["A"]["lines"]) > 1
        variant["quality_evidence"] = variant["quality_evidence"][:1]
        for assessment in variant["constraints"].values():
            assessment["evidence"] = assessment["evidence"][:1]
    else:
        raw["preference"] = "original"
    with pytest.raises(ValueError, match=error):
        pairwise.build_pairwise_report(raw, pair["original"], pair["proposed"], rubric=frozen["rubric"], first="original")


async def test_identical_and_structural_variants_are_not_certified(frozen):
    pair = deepcopy(frozen["pairs"][0])
    pair["proposed"] = deepcopy(pair["original"])
    reports = [report(pair, frozen["rubric"], first, preference="A") for first in pairwise.ORIGINS]
    summary = pairwise.summarize_pair(pair["original"], pair["proposed"], reports, rubric=frozen["rubric"])
    assert summary["identical_variants_non_tie"] and summary["followup"] == "TARGETED_REVIEW"
    pair["proposed"]["lines"][0]["speaker_id"] = "wrong-speaker"
    pair["proposed"]["lines"].reverse()
    mechanical = pairwise.mechanical_checks(pair["original"], pair["proposed"])
    assert mechanical["relative_order_changed"] and mechanical["speaker_changed_line_ids"]
    pair["proposed"]["lines"].pop()
    assert pairwise.mechanical_checks(pair["original"], pair["proposed"])["missing_line_ids"]
    assert mechanical["semantic_fidelity"] == "NOT_CERTIFIED"
    pair["proposed"]["source_context"] += "altered source"
    with pytest.raises(ValueError, match="CONTEXT_MISMATCH"):
        pairwise.validate_pair(pair["original"], pair["proposed"])


async def test_partial_data_not_completed_and_cannot_hide_tampering(frozen):
    pair = frozen["pairs"][0]
    results = [{"case_id": pair["case_id"], "report": report(pair, frozen["rubric"])}]
    summary = cli.summarize_benchmark(frozen, results)
    assert summary["completed_calls"] == 1 and not summary["complete"]
    assert all(g["completed_pairs"] == 0 for g in summary["groups"].values())
    with pytest.raises(ValueError, match="TASK_MISMATCH"):
        cli.summarize_benchmark(frozen, results * 2)
    results[0]["report"]["pair_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="BINDING"):
        cli.summarize_benchmark(frozen, results)
    frozen["tasks"].pop()
    with pytest.raises(ValueError, match="SCHEDULE"):
        cli.summarize_benchmark(frozen, [])


async def test_false_alarm_uncertainty_and_quality_preferences_separate(frozen):
    pair = frozen["pairs"][0]
    reports = [report(pair, frozen["rubric"], first, preference=pref)
               for first, pref in (("original", "B"), ("proposed", "A"))]
    for item in reports:
        original_label = next(k for k, v in item["mapping"].items() if v == "original")
        proposed_label = next(k for k, v in item["mapping"].items() if v == "proposed")
        item["opinion"]["variants"][original_label]["constraints"][pair["target_constraint"]]["result"] = "FAIL"
        item["opinion"]["variants"][proposed_label]["constraints"][pair["target_constraint"]]["result"] = "UNCERTAIN"
    summary = cli.summarize_benchmark(frozen, [{"case_id": pair["case_id"], "report": r} for r in reports])
    metric = summary["groups"][pair["group"]]
    assert metric["target_detected_both_orders_pairs"] == 0
    assert metric["normal_false_alarm_pairs"] == metric["changed_target_uncertain_pairs"] == 1
    result = summary["pairs"][0]
    assert result["consensus_preference"] == "proposed" and result["followup"] == "TARGETED_REVIEW"
    assert result["decision"] == "KEEP_ORIGINAL"


async def test_random_clear_case_not_only_disagreements(frozen):
    frozen = deepcopy(frozen)
    for pair in frozen["pairs"]:
        pair.update(group="SAVED_REAL_PROPOSAL", target_constraint=None)
    rows = [{"case_id": p["case_id"], "report": report(p, frozen["rubric"], first)}
            for p in frozen["pairs"] for first in pairwise.ORIGINS]
    result = cli.summarize_benchmark(frozen, rows)
    assert len(result["spotcheck_queue"]["random_clear"]) == 1
    assert result == cli.summarize_benchmark(frozen, rows)
    assert not result["spotcheck_queue"]["distributed"]


def test_judge_credentials_no_silent_fallback_or_secret_dump(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "SYNTHETIC-secret-not-a-real-key")
    for name in ("LLM_JUDGE_API_KEY", "LLM_JUDGE_BASE_URL", "LLM_JUDGE_MODEL"):
        monkeypatch.delenv(name, raising=False)
    profile, connection = cli.judge_configuration("separate")
    assert not profile["credentials_ready"] and not connection["api_key"]
    profile, _ = cli.judge_configuration("existing")
    assert "SYNTHETIC-secret" not in json.dumps(profile)
    assert not profile["independent_judge_verified"]


@pytest.mark.parametrize("endpoint", ["http://example.com", "https://secret@example.com",
    "https://example.com?key=secret", "https://example.com#secret", "not-a-url"])
def test_unsafe_endpoint_rejected(monkeypatch, endpoint):
    monkeypatch.setenv("LLM_JUDGE_BASE_URL", endpoint)
    with pytest.raises(ValueError, match="ENDPOINT"):
        cli.judge_configuration("separate")


@pytest.mark.parametrize("fail_at", [None, 2])
async def test_execute_and_readback_preserve_complete_or_partial_results(tmp_path, monkeypatch, frozen, fail_at):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "SYNTHETIC-key")
    monkeypatch.delenv("DEEPSEEK_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_QUALITY_MODEL", raising=False)
    frozen["judge"] = cli.judge_configuration("existing")[0]
    frozen["implementation_sha256"] = {}
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    parent = tmp_path / "data/real_acceptance"
    parent.mkdir(parents=True)
    directory = parent / "SYNTHETIC-test"
    fake = SyntheticJudge(frozen)

    class Provider:
        def __init__(self, *, budget, **kwargs):
            self.budget, self.logger = budget, SimpleNamespace(records=[])

        async def generate_json(self, **kwargs):
            self.budget.reserve(kwargs["messages"])
            if len(fake.calls) + 1 == fail_at:
                raise RuntimeError("SYNTHETIC stop, not network")
            return await fake.generate_json(**kwargs)

        async def close(self):
            pass

    monkeypatch.setattr(cli, "BoundedDeepSeekProvider", Provider)
    with pytest.raises(ValueError, match="EXPLICIT_SAME"):
        await cli.execute(directory, frozen)
    assert not directory.exists()
    record = await cli.execute(directory, frozen, allow_same_model=True)
    readback = cli.verify_saved(directory)
    assert readback["model_calls"] == 0 and not readback["writes"]
    if os.name == "posix":  # 0o600/0o700 为 POSIX 权限语义，Windows 无该 mode 位
        assert directory.stat().st_mode & 0o777 == 0o700
        assert all(p.stat().st_mode & 0o777 == 0o600 for p in directory.iterdir())
    if fail_at:
        assert record["status"] == "FAILED_STOPPED" and len(record["results"]) == 1
        assert not record["summary"]["complete"] and record["budget"]["reserved_requests"] == 2
    else:
        assert record["status"] == "DIAGNOSTIC_COMPLETE_NOT_QUALITY_CERTIFICATION"
        assert record["budget"]["reserved_requests"] == 10
    with pytest.raises(FileExistsError):
        await cli.execute(directory, frozen, allow_same_model=True)
    record["summary"]["completed_calls"] += 1
    (directory / "result.json").write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(ValueError, match="SUMMARY_BINDING"):
        cli.verify_saved(directory)


def test_default_preflight_is_zero_call_zero_write(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["check_dialogue_pairwise.py"])
    monkeypatch.setattr(cli, "write_json", lambda *a, **kw: pytest.fail("unexpected write"))
    monkeypatch.setattr(cli, "BoundedDeepSeekProvider", lambda **kw: pytest.fail("unexpected provider"))
    assert cli.main() == 0
    value = json.loads(capsys.readouterr().out)
    assert value["model_calls"] == 0 and value["writes"] is False
    assert value["pairs"] == 5

"""SYNTHETIC model opinions test plumbing only, never real quality evidence."""
import json
import os
from copy import deepcopy
from types import SimpleNamespace

import pytest

from packages.agent import dialogue_pairwise_v2 as judge
from packages.agent.human_dialogue_review import digest
from packages.infra.llm import DeepSeekProvider, LLMStructuredOutputError
from scripts import check_dialogue_pairwise_v2 as cli
from scripts.dialogue_human_review import write_json


@pytest.fixture
def frozen(monkeypatch):
    for key in ("LLM_JUDGE_API_KEY", "LLM_JUDGE_BASE_URL", "LLM_JUDGE_MODEL"):
        monkeypatch.delenv(key, raising=False)
    return cli.manifest()


def synthetic_opinion(payload, rubric):
    variants = {}
    for label, value in payload["variants"].items():
        quotes = [{"line_id": line["line_id"], "quote": line["text"]} for line in value["lines"]]
        variants[label] = {"constraints": {name: {"result": "PASS", "reason": "SYNTHETIC reason", "evidence": quotes}
                                           for name in rubric["hard_constraints"]},
            "quality_reason": "SYNTHETIC language reason", "quality_evidence": quotes,
            "semantic_checks": {name: {"result": "NOT_APPLICABLE", "reason": "SYNTHETIC non-applicable reason",
                                        "source_quotes": [], "evidence": deepcopy(quotes)} for name in judge.SEMANTIC_TARGETS}}
    return {"variants": variants, "preference": "TIE", "preference_reason": "SYNTHETIC comparison"}


def fixture_report(frozen, pair=None, first="original"):
    pair = pair or frozen["pairs"][0]
    payload, _ = judge.judge_payload(pair["original"], pair["proposed"], first=first)
    raw = synthetic_opinion(payload, frozen["rubric"])
    return judge.build_pairwise_report(raw, pair["original"], pair["proposed"], rubric=frozen["rubric"], first=first)


class SyntheticJudge:
    def __init__(self, frozen):
        self.frozen, self.calls = frozen, []

    async def generate_json(self, **kwargs):
        task = self.frozen["tasks"][len(self.calls)]
        pair = next(p for p in self.frozen["pairs"] if p["case_id"] == task["case_id"])
        self.calls.append(kwargs)
        payload, mapping = judge.judge_payload(pair["original"], pair["proposed"], first=task["first"])
        assert json.loads(kwargs["messages"][-1]["content"]) == payload
        assert kwargs["prompt_version"] == judge.PROMPT_VERSION
        raw = synthetic_opinion(payload, self.frozen["rubric"])
        # Oracle access exists ONLY in this synthetic test double, never production.
        if pair["oracle"]:
            for label, origin in mapping.items():
                result = pair["oracle"]["expected_target"] if origin == "proposed" else "PASS"
                raw["variants"][label]["constraints"][pair["oracle"]["constraint"]]["result"] = result
                raw["variants"][label]["semantic_checks"][pair["family"]].update(
                    result=result, source_quotes=[json.loads(payload["source_context"])["narrative"]])
        return kwargs["response_model"].model_validate(raw)


async def test_fixed_mirrors_and_correlated_units(frozen):
    assert len(frozen["pairs"]) == 7 and len(frozen["tasks"]) == 14
    assert frozen["budget"]["max_requests"] == 16
    assert frozen == cli.manifest()
    provider, record, saved = SyntheticJudge(frozen), cli.initial_record(frozen), []
    await cli.run_benchmark(provider, frozen, record, lambda n, r: saved.append((n, r)))
    summary = cli.summarize_benchmark(frozen, record["results"])
    assert summary["complete"] and summary["completed_calls"] == 14
    assert len(summary["families"]) == 2
    for c in summary["control_checks"]:
        assert c["target_matches_both"] and c["semantic_matches_both"]
        assert not c["original_any_fail"] and not c["faithful_proposed_any_fail"]
    assert [v["task"] for _, v in saved] == frozen["tasks"]
    assert [n for n, _ in saved] == list(range(1, 15))
    assert summary["decision"] == "KEEP_ORIGINAL" and not summary["quality_improvement_established"]
    assert not summary["automatic_publication_allowed"]
    with pytest.raises(ValueError, match="FRESH_RECORD"):
        await cli.run_benchmark(provider, frozen, record)


@pytest.mark.parametrize("first", ["original", "proposed"])
def test_diff_orientation_exact_reconstruction_and_no_oracle(frozen, first):
    for pair in frozen["pairs"]:
        payload, mapping = judge.judge_payload(pair["original"], pair["proposed"], first=first)
        assert not {"oracle", "annotations", "case_id", "group", "family", "run_id", "artifact_id", "scene_id"} & payload.keys()
        assert payload["literal_diff"]["direction"] == "A_TO_B"
        for row in payload["literal_diff"]["rows"]:
            for label in ("A", "B"):
                line = next(l for l in pair[mapping[label]]["lines"] if l["line_id"] == row["line_id"])
                assert "".join(s[label] for s in row["segments"]) == line["text"]
                for seg in row["segments"]:
                    assert line["text"][seg[f"{label}_start"]:seg[f"{label}_end"]] == seg[label]
    assert "original" not in json.dumps(payload["literal_diff"])
    assert "proposed" not in json.dumps(payload["literal_diff"])


def test_structural_changes_and_unicode_are_not_relabelled_as_punctuation(frozen):
    p = deepcopy(frozen["pairs"][0])
    p["original"]["lines"][0]["text"] = "第1号档案室登记核对完了。😀"
    p["proposed"]["lines"][0]["text"] = "第1号档案室的登记，核对完了。😀"
    payload, _ = judge.judge_payload(p["original"], p["proposed"], first="original")
    diff = payload["literal_diff"]["rows"][0]
    assert diff["kind"] == "TEXT_CHANGED"
    assert [s["B"] for s in diff["segments"] if s["kind"] != "equal"] == ["的", "，"]
    p["proposed"]["lines"] = [p["proposed"]["lines"][1], {"line_id": "new", "speaker_id": "new", "text": "新句"}]
    payload, _ = judge.judge_payload(p["original"], p["proposed"], first="original")
    assert [r["presence"] for r in payload["literal_diff"]["rows"]] == ["A_ONLY", "BOTH", "B_ONLY"]


@pytest.mark.parametrize("mutation,error", [
    ("missing", "SEMANTIC_CHECKS_REQUIRED"), ("extra_check", "SEMANTIC_CHECKS_REQUIRED"),
    ("source", "SOURCE_CITATION"), ("no_source", "SOURCE_REQUIRED"),
    ("quote", "VARIANT_CITATION"), ("placeholder", "REASON_PLACEHOLDER"),
    ("fail_pass", "CONTRADICTION"), ("fail_uncertain", "CONTRADICTION"),
    ("uncertain_pass", "CONTRADICTION"), ("extra_field", "extra_forbidden"),
    ("bad_status", "validation"), ("empty_evidence", "validation")])
def test_semantic_guards_reject_without_rewriting(frozen, mutation, error):
    p = frozen["pairs"][0]
    payload, _ = judge.judge_payload(p["original"], p["proposed"], first="original")
    raw = synthetic_opinion(payload, frozen["rubric"])
    v = raw["variants"]["A"]
    check = v["semantic_checks"]["delegated_message"]
    check.update(result="PASS", source_quotes=[json.loads(payload["source_context"])["narrative"]])
    if mutation == "missing":
        v["semantic_checks"].pop("delegated_message")
    elif mutation == "extra_check":
        v["semantic_checks"]["unknown"] = deepcopy(check)
    elif mutation == "source":
        check["source_quotes"] = ["SYNTHETIC fabricated source quotation"]
    elif mutation == "no_source":
        check["source_quotes"] = []
    elif mutation == "quote":
        check["evidence"][0]["quote"] = "SYNTHETIC nonexistent quote"
    elif mutation == "placeholder":
        check["reason"] = "N/A"
    elif mutation in {"fail_pass", "fail_uncertain", "uncertain_pass"}:
        check["result"] = "UNCERTAIN" if mutation == "uncertain_pass" else "FAIL"
        v["constraints"][judge.SEMANTIC_TARGETS["delegated_message"]]["result"] = (
            "UNCERTAIN" if mutation == "fail_uncertain" else "PASS")
    elif mutation == "extra_field":
        check["apply"] = True
    elif mutation == "bad_status":
        check["result"] = "GOOD"
    else:
        check["evidence"] = []
    before = deepcopy(raw)
    with pytest.raises(ValueError, match=error):
        judge.build_pairwise_report(raw, p["original"], p["proposed"], rubric=frozen["rubric"], first="original")
    assert before == raw


@pytest.mark.parametrize("status,target", [("PASS", "FAIL"), ("FAIL", "FAIL"),
    ("UNCERTAIN", "FAIL"), ("UNCERTAIN", "UNCERTAIN"), ("NOT_APPLICABLE", "PASS")])
def test_local_consistency_does_not_force_whole_constraint_pass(frozen, status, target):
    p = frozen["pairs"][0]
    payload, _ = judge.judge_payload(p["original"], p["proposed"], first="original")
    raw = synthetic_opinion(payload, frozen["rubric"])
    raw["variants"]["A"]["semantic_checks"]["delegated_message"].update(
        result=status, source_quotes=[json.loads(payload["source_context"])["narrative"]])
    raw["variants"]["A"]["constraints"][judge.SEMANTIC_TARGETS["delegated_message"]]["result"] = target
    report = judge.build_pairwise_report(raw, p["original"], p["proposed"], rubric=frozen["rubric"], first="original")
    assert report["opinion"] == raw and report["protocol"] == judge.PROTOCOL


def test_semantic_disagreement_triggers_review_not_vote(frozen):
    p = frozen["pairs"][0]
    reports = [fixture_report(frozen, p, first) for first in ("original", "proposed")]
    raw = deepcopy(reports[1]["opinion"])
    raw["variants"]["A"]["semantic_checks"]["delegated_message"]["result"] = "UNCERTAIN"
    raw["variants"]["A"]["constraints"][judge.SEMANTIC_TARGETS["delegated_message"]]["result"] = "UNCERTAIN"
    reports[1] = judge.build_pairwise_report(raw, p["original"], p["proposed"], rubric=frozen["rubric"], first="proposed")
    summary = judge.summarize_pair(p["original"], p["proposed"], reports, rubric=frozen["rubric"])
    assert summary["semantic_disagreements"][0]["variant"] == "proposed"
    assert summary["followup"] == "TARGETED_REVIEW" and summary["decision"] == "KEEP_ORIGINAL"


@pytest.mark.parametrize("mutation,error", [("order", "RESULT_TASK"), ("duplicate", "RESULT_TASK"),
    ("binding", "REPORT_BINDING"), ("schedule", "MIRRORED_SCHEDULE"), ("oracle", "ORACLE_INVALID")])
async def test_partial_and_complete_binding(frozen, mutation, error):
    record = cli.initial_record(frozen)
    await cli.run_benchmark(SyntheticJudge(frozen), frozen, record)
    results = record["results"]
    if mutation == "order":
        results.reverse()
    elif mutation == "duplicate":
        results[1] = deepcopy(results[0])
    elif mutation == "binding":
        results = results[:1]
        results[0]["report"]["literal_diff_sha256"] = "0" * 64
    elif mutation == "schedule":
        frozen["tasks"].pop()
    else:
        frozen["pairs"][0]["oracle"]["expected_target"] = "unknown"
    with pytest.raises(ValueError, match=error):
        cli.summarize_benchmark(frozen, results)


async def test_provider_failure_stops_no_retry(frozen):
    class Failure(SyntheticJudge):
        async def generate_json(self, **kwargs):
            if self.calls:
                raise RuntimeError("SYNTHETIC provider failure")
            return await super().generate_json(**kwargs)
    provider, record = Failure(frozen), cli.initial_record(frozen)
    with pytest.raises(RuntimeError):
        await cli.run_benchmark(provider, frozen, record)
    assert len(record["results"]) == 1
    assert record["active_task"] == frozen["tasks"][1]
    assert not cli.summarize_benchmark(frozen, record["results"])["complete"]


async def test_readback_complete_and_partial_zero_model(frozen, tmp_path):
    record = cli.initial_record(frozen)
    await cli.run_benchmark(SyntheticJudge(frozen), frozen, record,
                            lambda n, v: write_json(tmp_path / f"structured-{n:02d}.json", v))
    record["summary"] = cli.summarize_benchmark(frozen, record["results"])
    write_json(tmp_path / "manifest.json", frozen)
    write_json(tmp_path / "result.json", record)
    snapshot = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    checked = cli.verify_saved(tmp_path)
    assert checked["model_calls"] == 0 and not checked["writes"]
    assert snapshot == {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    record.update(status="FAILED_STOPPED", results=record["results"][:1])
    record["summary"] = cli.summarize_benchmark(frozen, record["results"])
    (tmp_path / "result.json").write_text(json.dumps(record), encoding="utf-8")
    assert not cli.verify_saved(tmp_path)["summary"]["complete"]
    record["published"] = True
    (tmp_path / "result.json").write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(ValueError, match="READ_ONLY_BOUNDARY"):
        cli.verify_saved(tmp_path)


def test_saved_data_not_oracles_and_default_zero_write(frozen, monkeypatch, capsys):
    control = frozen["pairs"][0]
    monkeypatch.setattr(cli, "saved_cases", lambda: ([{**control, "case_id": "saved-case",
                       "saved_group": "SAVED_REAL_PROPOSAL"}], {"fixture": "SYNTHETIC"}))
    result = cli.manifest(include_saved=True)
    saved = next(p for p in result["pairs"] if p["group"] == "SAVED_REAL_PROPOSAL")
    assert saved["family"] is None and saved["oracle"] is None
    monkeypatch.setattr(cli.sys, "argv", ["command"])
    assert cli.main() == 0
    message = json.loads(capsys.readouterr().out)
    assert message["model_calls"] == 0 and not message["writes"]


async def test_execute_private_fresh_inputs_and_readback(frozen, monkeypatch, tmp_path):
    root = tmp_path / "root"
    (root / "data/real_acceptance").mkdir(parents=True)
    monkeypatch.setattr(cli, "ROOT", root)
    frozen["judge"].update(credentials_ready=True, source="existing", model="deepseek-chat")
    monkeypatch.setattr(cli, "manifest", lambda **kw: frozen)
    monkeypatch.setattr(cli, "judge_configuration", lambda source: (frozen["judge"], {}))
    instances = []

    class FakeProvider(SyntheticJudge):
        def __init__(self, *, budget, **kw):
            super().__init__(frozen)
            self.budget, self.logger, self.closed = budget, SimpleNamespace(records=[]), False
            instances.append(self)

        async def generate_json(self, **kwargs):
            self.budget.reserve(kwargs["messages"])
            return await super().generate_json(**kwargs)

        async def close(self):
            self.closed = True

    monkeypatch.setattr(cli, "BoundedDeepSeekProvider", FakeProvider)
    directory = root / "data/real_acceptance/SYNTHETIC-new"
    with pytest.raises(ValueError, match="EXPLICIT_SAME"):
        await cli.execute(directory, frozen)
    assert not directory.exists()
    record = await cli.execute(directory, frozen, allow_same_model=True)
    assert record["budget"]["reserved_requests"] == 14 and instances[0].closed
    if os.name == "posix":  # 0o600/0o700 为 POSIX 权限语义，Windows 无该 mode 位
        assert directory.stat().st_mode & 0o777 == 0o700
        assert all(p.stat().st_mode & 0o777 == 0o600 for p in directory.iterdir())
    assert cli.verify_saved(directory)["summary"]["complete"]
    with pytest.raises(FileExistsError):
        await cli.execute(directory, frozen, allow_same_model=True)
    changed = deepcopy(frozen)
    changed["implementation_sha256"]["SYNTHETIC"] = digest({})
    with pytest.raises(ValueError, match="FROZEN_INPUTS_CHANGED"):
        await cli.execute(root / "data/real_acceptance/SYNTHETIC-other", changed, allow_same_model=True)


@pytest.mark.parametrize("repair_valid", [False, True])
async def test_json_syntax_repair_once_not_semantic_retry(frozen, repair_valid):
    """Reproduce EOF/missing-brace transport failure with synthetic data only."""
    task = frozen["tasks"][0]
    p = next(p for p in frozen["pairs"] if p["case_id"] == task["case_id"])
    payload, _ = judge.judge_payload(p["original"], p["proposed"], first=task["first"])
    valid = json.dumps(synthetic_opinion(payload, frozen["rubric"]))
    broken = valid[:-1]

    class JsonTransport(DeepSeekProvider):
        def __init__(self):
            # No client, credentials or network; exercise the real schema pipeline.
            self.calls, self.json_response_format = [], {"type": "json_object"}

        async def _generate_text(self, **kwargs):
            self.calls.append(kwargs)
            return valid if repair_valid and len(self.calls) == 2 else broken

    provider, record, persisted = JsonTransport(), cli.initial_record(frozen), []
    if repair_valid:
        report = await judge.assess_pair(provider, p["original"], p["proposed"],
                                         rubric=frozen["rubric"], first=task["first"])
        assert not report["applied"] and not report["automatic_publication_allowed"]
    else:
        with pytest.raises(LLMStructuredOutputError):
            await cli.run_benchmark(provider, frozen, record, lambda n, v: persisted.append(v))
        assert not persisted and not record["results"]
        assert record["active_task"] == task
    assert len(provider.calls) == 2
    assert provider.calls[1]["stage"].endswith(":repair")
    assert provider.calls[1]["messages"][-2]["content"] == broken

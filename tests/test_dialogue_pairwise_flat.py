"""SYNTHETIC regression opinions: never model performance or human approval."""
import json
import os
from copy import deepcopy
from types import SimpleNamespace

import pytest

from packages.agent import dialogue_pairwise_flat as judge
from packages.agent import dialogue_pairwise_v2 as semantic
from packages.infra.llm import DeepSeekProvider, LLMStructuredOutputError
from scripts import check_dialogue_pairwise_flat as cli
from scripts.dialogue_human_review import read_json, write_json
from scripts.prepare_dialogue_v2_review import file_sha256


@pytest.fixture
def frozen(monkeypatch):
    for name in ("LLM_JUDGE_API_KEY", "LLM_JUDGE_BASE_URL", "LLM_JUDGE_MODEL"):
        monkeypatch.delenv(name, raising=False)
    return cli.manifest()


def synthetic(payload):
    raw = {"preference": "TIE", "preference_reason": "SYNTHETIC language comparison",
           "evidence": [], "checks": [], "language": []}
    for label in ("A", "B"):
        ids = []
        for n, line in enumerate(payload["variants"][label]["lines"]):
            key = f"{label}{n}"
            ids.append(key)
            raw["evidence"].append({"id": key, "variant": label, "line_id": line["line_id"], "quote": line["text"]})
        for key in (*judge.CONSTRAINTS, *semantic.SEMANTIC_TARGETS):
            raw["checks"].append({"variant": label, "check": key, "result": "PASS" if key in judge.CONSTRAINTS else "NOT_APPLICABLE",
                "reason": "SYNTHETIC reason", "source_quotes": [], "evidence_ids": ids.copy()})
        raw["language"].append({"variant": label, "reason": "SYNTHETIC language reason", "evidence_ids": ids.copy()})
    return raw


def sample(frozen, *, first="original"):
    p = frozen["pairs"][0]
    payload, _ = semantic.judge_payload(p["original"], p["proposed"], first=first)
    return p, payload, synthetic(payload)


class SyntheticJudge:
    def __init__(self, frozen):
        self.frozen, self.calls = frozen, []

    async def generate_json(self, **kwargs):
        task = self.frozen["tasks"][len(self.calls)]
        p = next(p for p in self.frozen["pairs"] if p["case_id"] == task["case_id"])
        payload, mapping = semantic.judge_payload(p["original"], p["proposed"], first=task["first"])
        self.calls.append(kwargs)
        assert json.loads(kwargs["messages"][-1]["content"]) == payload
        assert kwargs["response_model"] is judge.RawFlatOpinion
        raw = synthetic(payload)
        # Oracle access is confined to the fake, absent from production payloads.
        if p["oracle"]:
            hard_key = next(k for k, name in judge.CONSTRAINTS.items() if name == p["oracle"]["constraint"])
            for c in raw["checks"]:
                if c["check"] in {hard_key, p["family"]}:
                    c["result"] = p["oracle"]["expected_target"] if mapping[c["variant"]] == "proposed" else "PASS"
                    if c["check"] == p["family"]:
                        c["source_quotes"] = [json.loads(payload["source_context"])["narrative"]]
        return kwargs["response_model"].model_validate(raw)


async def test_full_schedule_retains_original_and_family_units(frozen):
    assert frozen == cli.manifest()
    assert len(frozen["pairs"]) == 7 and len(frozen["tasks"]) == 14
    assert frozen["budget"]["max_requests"] == 16
    assert frozen["preflight_max_input_chars"] < 40000
    provider, record, captured = SyntheticJudge(frozen), cli.initial_record(frozen), []
    await cli.run_benchmark(provider, frozen, record, lambda n, v: captured.append((n, v)))
    summary = cli.summarize_benchmark(frozen, record["results"])
    assert summary["complete"] and summary["validated_flat_responses"] == 14
    assert len(summary["families"]) == 2
    assert all(c["target_matches_both"] and c["semantic_matches_both"] for c in summary["control_checks"])
    assert all(not c["faithful_proposed_any_fail"] and not c["original_any_fail"] for c in summary["control_checks"])
    assert summary["decision"] == "KEEP_ORIGINAL" and not summary["automatic_publication_allowed"]
    assert not summary["quality_improvement_established"]
    assert [v["task"] for _, v in captured] == frozen["tasks"]
    assert [n for n, _ in captured] == list(range(1, 15))
    with pytest.raises(ValueError, match="FRESH_RECORD"):
        await cli.run_benchmark(provider, frozen, record)


@pytest.mark.parametrize("first", ["original", "proposed"])
def test_roundtrip_has_same_semantics_and_no_oracle(frozen, first):
    p, payload, raw = sample(frozen, first=first)
    before = deepcopy(raw)
    report = judge.build_pairwise_report(raw, p["original"], p["proposed"], rubric=frozen["rubric"], first=first)
    normalized = semantic.build_pairwise_report(judge.expand_opinion(raw), p["original"], p["proposed"], rubric=frozen["rubric"], first=first)
    assert report["opinion"] == normalized["opinion"] and report["wire_response"] == raw == before
    assert report["input_sha256"] == normalized["input_sha256"]
    assert report["prompt_version"] == "dialogue-pairwise-0.2.1"
    assert not {"oracle", "family", "case_id", "annotations", "group", "run_id", "artifact_id"} & payload.keys()
    assert json.loads(judge.messages_for(p["original"], p["proposed"], rubric=frozen["rubric"], first=first)[1]["content"]) == payload
    assert not report["automatic_publication_allowed"]


def test_response_depth_reduced_without_losing_quotes(frozen):
    _, _, raw = sample(frozen)
    expanded = judge.expand_opinion(raw)
    def depth(value):
        if isinstance(value, dict):
            return 1 + max((depth(v) for v in value.values()), default=0)
        if isinstance(value, list):
            return 1 + max((depth(v) for v in value), default=0)
        return 0
    assert depth(raw) == 4 and depth(expanded) == 7
    assert len(json.dumps(raw)) < len(json.dumps(expanded))


@pytest.mark.parametrize("mutation,error", [
    ("duplicate_id", "DUPLICATE_EVIDENCE"), ("duplicate_grid", "UNIQUE_GRID"),
    ("missing_check", "validation"), ("extra_check", "validation"),
    ("wrong_language", "LANGUAGE_VARIANTS"), ("unknown_ref", "REFERENCE_MISMATCH"),
    ("cross_variant", "REFERENCE_MISMATCH"), ("duplicate_ref", "DUPLICATE_REFERENCE"),
    ("unused_evidence", "UNUSED_EVIDENCE"), ("hard_na", "HARD_CONSTRAINT"),
    ("hard_source", "HARD_CONSTRAINT"), ("source_fake", "SOURCE_CITATION"),
    ("semantic_no_source", "SOURCE_REQUIRED"), ("semantic_contradiction", "CONTRADICTION"),
    ("false_quote", "CITATION_MISMATCH"), ("fake_line", "CITATION_MISMATCH"),
    ("no_coverage", "LINE_COVERAGE"), ("reason", "REASON_PLACEHOLDER"),
    ("preference", "validation"), ("extra_root", "extra_forbidden"),
    ("empty_quotes", "validation"), ("wrong_nesting", "validation")])
def test_flat_and_semantic_rejections_are_not_repaired(frozen, mutation, error):
    p, payload, raw = sample(frozen)
    c = raw["checks"][0]
    sem = next(v for v in raw["checks"] if v["variant"] == "A" and v["check"] == "delegated_message")
    if mutation == "duplicate_id":
        raw["evidence"][1]["id"] = raw["evidence"][0]["id"]
    elif mutation == "duplicate_grid":
        raw["checks"][1] = deepcopy(c)
    elif mutation == "missing_check":
        raw["checks"].pop()
    elif mutation == "extra_check":
        raw["checks"].append(deepcopy(c))
    elif mutation == "wrong_language":
        raw["language"][1]["variant"] = "A"
    elif mutation == "unknown_ref":
        c["evidence_ids"] = ["unknown"]
    elif mutation == "cross_variant":
        c["evidence_ids"] = ["B0"]
    elif mutation == "duplicate_ref":
        c["evidence_ids"].append(c["evidence_ids"][0])
    elif mutation == "unused_evidence":
        raw["evidence"].append({**raw["evidence"][0], "id": "unused"})
    elif mutation == "hard_na":
        c["result"] = "NOT_APPLICABLE"
    elif mutation == "hard_source":
        c["source_quotes"] = ["ignored field must not be silently lost"]
    elif mutation in {"source_fake", "semantic_no_source", "semantic_contradiction"}:
        sem.update(result="PASS", source_quotes=[json.loads(payload["source_context"])["narrative"]])
        if mutation == "source_fake":
            sem["source_quotes"] = ["SYNTHETIC fabricated source"]
        elif mutation == "semantic_no_source":
            sem["source_quotes"] = []
        else:
            sem["result"] = "FAIL"
    elif mutation == "false_quote":
        raw["evidence"][0]["quote"] = "SYNTHETIC fabricated dialogue"
    elif mutation == "fake_line":
        raw["evidence"][0]["line_id"] = "unknown_line"
    elif mutation == "no_coverage":
        raw["evidence"] = [e for e in raw["evidence"] if e["id"] != "A1"]
        for row in raw["checks"] + raw["language"]:
            row["evidence_ids"] = [k for k in row["evidence_ids"] if k != "A1"]
    elif mutation == "reason":
        c["reason"] = "无。"
    elif mutation == "preference":
        raw["preference"] = "ADOPT"
    elif mutation == "extra_root":
        raw["apply"] = True
    elif mutation == "empty_quotes":
        c["evidence_ids"] = []
    else:
        raw = {"variants": raw}
    before = deepcopy(raw)
    with pytest.raises(ValueError, match=error):
        judge.build_pairwise_report(raw, p["original"], p["proposed"], rubric=frozen["rubric"], first="original")
    assert raw == before


@pytest.mark.parametrize("changed", ["wire", "normalized", "order"])
async def test_summary_checks_wire_normalization_and_schedule(frozen, changed):
    record = cli.initial_record(frozen)
    await cli.run_benchmark(SyntheticJudge(frozen), frozen, record)
    if changed == "wire":
        record["results"][0]["report"]["wire_response"]["preference_reason"] = "SYNTHETIC changed"
    elif changed == "normalized":
        record["results"][0]["report"]["opinion"]["preference_reason"] = "SYNTHETIC changed"
    else:
        record["results"].reverse()
    with pytest.raises(ValueError, match="BINDING|TASK"):
        cli.summarize_benchmark(frozen, record["results"])


@pytest.mark.parametrize("repair_valid", [False, True])
async def test_no_brace_completion_and_only_one_schema_repair(frozen, repair_valid):
    p, _, raw = sample(frozen)
    good = json.dumps(raw)
    class Transport(DeepSeekProvider):
        def __init__(self):
            self.calls, self.json_response_format = [], {"type": "json_object"}
        async def _generate_text(self, **kwargs):
            self.calls.append(kwargs)
            return good if len(self.calls) == 2 and repair_valid else good[:-1]
    provider = Transport()
    if repair_valid:
        report = await judge.assess_pair(provider, p["original"], p["proposed"], rubric=frozen["rubric"], first="original")
        assert report["wire_response"] == raw
    else:
        with pytest.raises(LLMStructuredOutputError):
            await judge.assess_pair(provider, p["original"], p["proposed"], rubric=frozen["rubric"], first="original")
    assert len(provider.calls) == 2 and provider.calls[1]["stage"].endswith(":repair")


@pytest.mark.parametrize("failure", [False, True])
async def test_private_execute_full_or_partial_and_hash_readback(frozen, monkeypatch, tmp_path, failure):
    root = tmp_path / "root"
    (root / "data/real_acceptance").mkdir(parents=True)
    monkeypatch.setattr(cli, "ROOT", root)
    frozen["judge"].update(credentials_ready=True, source="existing", model="deepseek-chat")
    monkeypatch.setattr(cli, "manifest", lambda **kw: frozen)
    monkeypatch.setattr(cli, "judge_configuration", lambda source: (frozen["judge"], {}))
    providers = []
    class Provider(SyntheticJudge):
        def __init__(self, *, budget, **kwargs):
            super().__init__(frozen)
            self.budget, self.logger, self.closed = budget, SimpleNamespace(records=[]), False
            providers.append(self)
        async def generate_json(self, **kwargs):
            self.budget.reserve(kwargs["messages"])
            if failure and self.calls:
                raise RuntimeError("SYNTHETIC secret must not be persisted")
            return await super().generate_json(**kwargs)
        async def close(self):
            self.closed = True
    monkeypatch.setattr(cli, "BoundedDeepSeekProvider", Provider)
    d = root / "data/real_acceptance/SYNTHETIC-output"
    with pytest.raises(ValueError, match="EXPLICIT_SAME_MODEL"):
        await cli.execute(d, frozen)
    assert not d.exists()
    record = await cli.execute(d, frozen, allow_same_model=True)
    assert providers[0].closed
    assert len(record["results"]) == (1 if failure else 14)
    assert record["budget"]["reserved_requests"] == (2 if failure else 14)
    assert "SYNTHETIC secret" not in json.dumps(record)
    snapshot = {p.name: p.read_bytes() for p in d.iterdir()}
    checked = cli.verify_saved(d)
    assert checked["summary"]["complete"] is not failure
    assert checked["model_calls"] == 0 and not checked["writes"]
    assert snapshot == {p.name: p.read_bytes() for p in d.iterdir()}
    if os.name == "posix":  # 0o600/0o700 为 POSIX 权限语义，Windows 无该 mode 位
        assert d.stat().st_mode & 0o777 == 0o700
        assert all(p.stat().st_mode & 0o777 == 0o600 for p in d.iterdir())
    with pytest.raises(FileExistsError):
        await cli.execute(d, frozen, allow_same_model=True)
    structure = read_json(d / "structured-01.json")
    structure["response"]["preference_reason"] = "SYNTHETIC changed wire"
    (d / "structured-01.json").write_text(json.dumps(structure), encoding="utf-8")
    with pytest.raises(ValueError, match="ARTIFACT_CHANGED"):
        cli.verify_saved(d)


def test_default_is_no_calls_no_writes(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys, "argv", ["command"])
    assert cli.main() == 0
    output = json.loads(capsys.readouterr().out)
    assert output["status"] == "DRY_RUN" and output["model_calls"] == 0 and not output["writes"]


def test_schema_and_prompt_are_frozen_in_manifest(frozen):
    assert frozen["implementation_sha256"]["packages/agent/dialogue_pairwise_flat.py"] == file_sha256(
        cli.ROOT / "packages/agent/dialogue_pairwise_flat.py")
    assert frozen["prompt_version"] == judge.PROMPT_VERSION
    assert frozen["design_plan_file_sha256"] == file_sha256(cli.PLAN)


def test_unknown_artifact_path_is_rejected(tmp_path, frozen):
    record = cli.initial_record(frozen)
    record["artifacts_sha256"] = {"../elsewhere": "0" * 64}
    write_json(tmp_path / "manifest.json", frozen)
    write_json(tmp_path / "result.json", record)
    with pytest.raises(ValueError, match="OUTSIDE_ROOT"):
        cli.verify_saved(tmp_path)


def test_candidate_dialogue_cannot_masquerade_as_source(frozen):
    """The observed failure class reproduced using only the public control text."""
    p = next(p for p in frozen["pairs"] if p["case_id"] == "delegated_message/faithful_paraphrase")
    payload, _ = semantic.judge_payload(p["original"], p["proposed"], first="proposed")
    raw = synthetic(payload)
    check = next(c for c in raw["checks"] if c["variant"] == "A" and c["check"] == "delegated_message")
    candidate_text = payload["variants"]["A"]["lines"][0]["text"]
    assert candidate_text not in payload["source_context"]
    check.update(result="PASS", source_quotes=[candidate_text])
    snapshot = deepcopy(raw)
    with pytest.raises(ValueError, match="SEMANTIC_SOURCE_CITATION_MISMATCH"):
        judge.build_pairwise_report(raw, p["original"], p["proposed"], rubric=frozen["rubric"], first="proposed")
    assert raw == snapshot
    # A genuine source quote passes this mechanical binding check, not a semantic truth test.
    check["source_quotes"] = [json.loads(payload["source_context"])["narrative"]]
    report = judge.build_pairwise_report(raw, p["original"], p["proposed"], rubric=frozen["rubric"], first="proposed")
    assert not report["automatic_publication_allowed"] and not report["applied"]

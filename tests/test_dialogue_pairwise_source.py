"""Synthetic protocol tests; not measured model accuracy or human sign-off."""
import json
import os
from copy import deepcopy
from itertools import pairwise
from types import SimpleNamespace

import pytest

from packages.agent import dialogue_pairwise_flat as flat
from packages.agent import dialogue_pairwise_source as judge
from packages.agent import dialogue_pairwise_v2 as semantic
from packages.agent.human_dialogue_review import digest
from packages.infra.llm import DeepSeekProvider, LLMStructuredOutputError
from scripts import check_dialogue_pairwise_source as cli
from scripts.dialogue_human_review import read_json, write_json


@pytest.fixture
def frozen(monkeypatch):
    for key in ("LLM_JUDGE_API_KEY", "LLM_JUDGE_BASE_URL", "LLM_JUDGE_MODEL"):
        monkeypatch.delenv(key, raising=False)
    return cli.manifest()


def synthetic(payload):
    raw = {"preference": "TIE", "preference_reason": "SYNTHETIC comparison",
           "evidence": [], "checks": [], "language": []}
    for label in ("A", "B"):
        ids = []
        for n, line in enumerate(payload["variants"][label]["lines"], 1):
            ids.append(f"{label}{n}")
            raw["evidence"].append({"id": ids[-1], "variant": label,
                                    "line_id": line["line_id"], "quote": line["text"]})
        for key in (*flat.CONSTRAINTS, *semantic.SEMANTIC_TARGETS):
            raw["checks"].append({"variant": label, "check": key,
                "result": "PASS" if key in flat.CONSTRAINTS else "NOT_APPLICABLE",
                "reason": "SYNTHETIC explanation", "source_evidence_ids": [], "evidence_ids": ids.copy()})
        raw["language"].append({"variant": label, "reason": "SYNTHETIC language", "evidence_ids": ids.copy()})
    return raw


def sample(frozen, first="original"):
    p = frozen["pairs"][0]
    payload, _ = judge.judge_payload(p["original"], p["proposed"], first=first)
    return p, payload, synthetic(payload)


@pytest.mark.parametrize("source", ["😀甲。乙！\r\n  重复？重复？", "甲" * 999,
    ' {"narrative":"甲说：\\\"你好\\\"。", "original_dialogues":["你好。","你好。"]} ',
    "\t\n leading\r\ntrailing \n", "第一句。第二句。", "x"])
def test_exact_partition_no_decoding_or_loss(source):
    bank = judge.source_bank(source)
    parts = bank["segments"]
    assert "".join(p["text"] for p in parts) == source
    assert parts[0]["start"] == 0 and parts[-1]["end"] == len(source)
    assert len({p["id"] for p in parts}) == len(parts)
    assert all(source[p["start"]:p["end"]] == p["text"] for p in parts)
    assert all(0 < len(p["text"]) <= 240 for p in parts)
    assert all(a["end"] == b["start"] for a, b in pairwise(parts))
    assert judge.source_bank(source) == bank


@pytest.mark.parametrize("source", ["", "  \n", None, 12])
def test_invalid_sources_rejected(source):
    with pytest.raises(ValueError, match="NONEMPTY_SOURCE"):
        judge.source_bank(source)


@pytest.mark.parametrize("first", ["original", "proposed"])
def test_source_payload_bound_and_namespaces_separate(frozen, first):
    p, payload, raw = sample(frozen, first)
    other, _ = judge.judge_payload(p["original"], p["proposed"], first="proposed" if first == "original" else "original")
    assert other["source_bank"] == payload["source_bank"]
    assert "source_context" not in payload
    assert not {"oracle", "family", "annotations", "case_id", "run_id", "artifact_id", "group"} & payload.keys()
    sem = raw["checks"][5]
    sem.update(result="PASS", source_evidence_ids=[payload["source_bank"]["segments"][0]["id"]])
    before = deepcopy(raw)
    report = judge.build_pairwise_report(raw, p["original"], p["proposed"], rubric=frozen["rubric"], first=first)
    assert raw == before == report["wire_response"]
    assert report["input_sha256"] == digest(payload)
    assert report["source_bank"] == payload["source_bank"]
    assert report["input_sha256"] != report["semantic_input_sha256"]
    assert report["opinion"]["variants"]["A"]["semantic_checks"]["delegated_message"]["source_quotes"] == [
        payload["source_bank"]["segments"][0]["text"]]
    messages = judge.messages_for(p["original"], p["proposed"], rubric=frozen["rubric"], first=first)
    assert json.loads(messages[-1]["content"]) == payload
    assert "source_quotes" not in messages[0]["content"]
    assert not report["source_support_certified"] and not report["automatic_publication_allowed"]


@pytest.mark.parametrize("mutation,error", [
    ("candidate_as_source", "SOURCE_REFERENCE_UNKNOWN"), ("invented", "SOURCE_REFERENCE_UNKNOWN"),
    ("duplicate", "SOURCE_REFERENCE_DUPLICATE"), ("source_as_candidate", "NAMESPACE"),
    ("wrong_variant_id", "NAMESPACE"), ("cross_variant_ref", "REFERENCE_MISMATCH"),
    ("source_in_evidence_refs", "REFERENCE_MISMATCH"), ("hard_source", "HARD_CONSTRAINT"),
    ("missing_source", "SOURCE_REQUIRED"), ("contradiction", "CONTRADICTION"),
    ("extra_source_quotes", "extra_forbidden"), ("quote", "CITATION_MISMATCH"),
    ("missing_grid", "validation"), ("fake_bank", "extra_forbidden")])
def test_source_misuse_rejected_without_repair(frozen, mutation, error):
    p, payload, raw = sample(frozen)
    sem = raw["checks"][5]
    sem.update(result="PASS", source_evidence_ids=["S0001"])
    if mutation == "candidate_as_source":
        sem["source_evidence_ids"] = [payload["variants"]["A"]["lines"][0]["text"]]
    elif mutation == "invented":
        sem["source_evidence_ids"] = ["S9999"]
    elif mutation == "duplicate":
        sem["source_evidence_ids"] = ["S0001", "S0001"]
    elif mutation == "source_as_candidate":
        raw["evidence"][0]["id"] = "S0001"
    elif mutation == "wrong_variant_id":
        raw["evidence"][0]["id"] = "B42"
    elif mutation == "cross_variant_ref":
        raw["checks"][0]["evidence_ids"] = ["B1"]
    elif mutation == "source_in_evidence_refs":
        raw["checks"][0]["evidence_ids"] = ["S0001"]
    elif mutation == "hard_source":
        raw["checks"][0]["source_evidence_ids"] = ["S0001"]
    elif mutation == "missing_source":
        sem["source_evidence_ids"] = []
    elif mutation == "contradiction":
        sem["result"] = "FAIL"
    elif mutation == "extra_source_quotes":
        sem["source_quotes"] = ["legacy field is not accepted"]
    elif mutation == "quote":
        raw["evidence"][0]["quote"] = "fabricated quote"
    elif mutation == "missing_grid":
        raw["checks"].pop()
    else:
        raw["source_bank"] = payload["source_bank"]
    before = deepcopy(raw)
    with pytest.raises(ValueError, match=error):
        judge.build_pairwise_report(raw, p["original"], p["proposed"], rubric=frozen["rubric"], first="original")
    assert raw == before


class SyntheticJudge:
    def __init__(self, frozen):
        self.frozen, self.calls = frozen, []

    async def generate_json(self, **kwargs):
        task = self.frozen["tasks"][len(self.calls)]
        p = next(p for p in self.frozen["pairs"] if p["case_id"] == task["case_id"])
        payload, mapping = judge.judge_payload(p["original"], p["proposed"], first=task["first"])
        self.calls.append(kwargs)
        assert json.loads(kwargs["messages"][-1]["content"]) == payload
        assert kwargs["response_model"] is judge.RawSourceOpinion
        raw = synthetic(payload)
        # Oracle used only in this fake; never sent to the production judge.
        if p["oracle"]:
            hard = next(k for k, v in flat.CONSTRAINTS.items() if v == p["oracle"]["constraint"])
            for c in raw["checks"]:
                if c["check"] in {hard, p["family"]}:
                    c["result"] = p["oracle"]["expected_target"] if mapping[c["variant"]] == "proposed" else "PASS"
                    if c["check"] == p["family"]:
                        c["source_evidence_ids"] = ["S0001"]
        return kwargs["response_model"].model_validate(raw)


async def test_fixed_schedule_and_summary_roundtrip(frozen):
    assert frozen == cli.manifest()
    assert len(frozen["tasks"]) == 14 and frozen["budget"]["max_requests"] == 16
    assert frozen["preflight_max_input_chars"] < 40000
    record = cli.initial_record(frozen)
    await cli.run_benchmark(SyntheticJudge(frozen), frozen, record)
    summary = cli.summarize_benchmark(frozen, record["results"])
    assert summary["complete"] and summary["validated_source_responses"] == 14
    assert all(c["target_matches_both"] and c["semantic_matches_both"] for c in summary["control_checks"])
    assert not summary["quality_improvement_established"] and summary["decision"] == "KEEP_ORIGINAL"
    for field in ("source_bank", "wire_response", "opinion", "input_sha256"):
        changed = deepcopy(record["results"])
        changed[0]["report"][field] = None
        with pytest.raises((ValueError, TypeError)):
            cli.summarize_benchmark(frozen, changed)
    with pytest.raises(ValueError, match="FRESH_RECORD"):
        await cli.run_benchmark(SyntheticJudge(frozen), frozen, record)


@pytest.mark.parametrize("failure", ["none", "network", "source"])
async def test_private_execute_partial_and_readback(frozen, monkeypatch, tmp_path, failure):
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
            if failure == "network" and self.calls:
                raise RuntimeError("SYNTHETIC secret must not be saved")
            response = await super().generate_json(**kwargs)
            if failure == "source":
                response.checks[5].source_evidence_ids = ["A1"]
            return response
        async def close(self):
            self.closed = True
    monkeypatch.setattr(cli, "BoundedDeepSeekProvider", Provider)
    d = root / "data/real_acceptance/SYNTHETIC"
    with pytest.raises(ValueError, match="EXPLICIT_SAME_MODEL"):
        await cli.execute(d, frozen)
    assert not d.exists()
    record = await cli.execute(d, frozen, allow_same_model=True)
    assert providers[0].closed
    assert len(record["results"]) == {"none": 14, "network": 1, "source": 0}[failure]
    assert record["budget"]["reserved_requests"] == {"none": 14, "network": 2, "source": 1}[failure]
    assert "SYNTHETIC secret" not in json.dumps(record)
    snapshot = {p.name: p.read_bytes() for p in d.iterdir()}
    checked = cli.verify_saved(d)
    assert checked["summary"]["complete"] == (failure == "none")
    assert checked["model_calls"] == 0 and not checked["writes"]
    assert snapshot == {p.name: p.read_bytes() for p in d.iterdir()}
    if os.name == "posix":  # 0o600/0o700 为 POSIX 权限语义，Windows 无该 mode 位
        assert d.stat().st_mode & 0o777 == 0o700
        assert all(p.stat().st_mode & 0o777 == 0o600 for p in d.iterdir())
    with pytest.raises(FileExistsError):
        await cli.execute(d, frozen, allow_same_model=True)
    (d / "structured-01.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="ARTIFACT_CHANGED"):
        cli.verify_saved(d)


@pytest.mark.parametrize("repair_valid", [True, False])
async def test_provider_repairs_format_once_not_source_ids(frozen, repair_valid):
    p, _, raw = sample(frozen)
    good = json.dumps(raw)
    class Provider(DeepSeekProvider):
        def __init__(self):
            self.calls, self.json_response_format = [], {"type": "json_object"}
        async def _generate_text(self, **kwargs):
            self.calls.append(kwargs)
            return good if repair_valid and len(self.calls) == 2 else good[:-1]
    provider = Provider()
    if repair_valid:
        report = await judge.assess_pair(provider, p["original"], p["proposed"], rubric=frozen["rubric"], first="original")
        assert report["wire_response"] == raw
    else:
        with pytest.raises(LLMStructuredOutputError):
            await judge.assess_pair(provider, p["original"], p["proposed"], rubric=frozen["rubric"], first="original")
    assert len(provider.calls) == 2 and provider.calls[-1]["stage"].endswith(":repair")


def test_default_zero_calls_and_writes(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys, "argv", ["command"])
    assert cli.main() == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "DRY_RUN" and out["model_calls"] == 0 and not out["writes"]


def test_saved_path_escape_rejected(frozen, tmp_path):
    record = cli.initial_record(frozen)
    record["artifacts_sha256"] = {"../escape": "0" * 64}
    write_json(tmp_path / "manifest.json", frozen)
    write_json(tmp_path / "result.json", record)
    with pytest.raises(ValueError, match="OUTSIDE_ROOT"):
        cli.verify_saved(tmp_path)
    assert read_json(tmp_path / "result.json") == record

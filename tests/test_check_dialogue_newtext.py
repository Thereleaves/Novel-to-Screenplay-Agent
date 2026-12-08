"""Synthetic transport and replay checks, never measured semantic accuracy."""
import json
import os
from copy import deepcopy
from types import SimpleNamespace

import pytest

from scripts import check_dialogue_newtext as cli


@pytest.fixture
def frozen():
    return cli.manifest()


class FakeProvider:
    async def generate_json(self, **kwargs):
        assert kwargs["prompt_version"] == "dialogue-obligations-0.1.2"
        assert cli.prompts.RELATION_DEFINITION in kwargs["messages"][0]["content"]
        assert cli.prompts.REPETITION_DEFINITION in kwargs["messages"][0]["content"]
        payload = json.loads(kwargs["messages"][-1]["content"])
        if "source_bank" in payload:
            raw = {"requirements": [{"check": c, "requirement": "NOT_REQUIRED",
                "claim": "SYNTHETIC source claim", "reason": "SYNTHETIC source reason", "source_evidence_ids": []}
                for c in sorted(cli.base.CHECKS)]}
        else:
            assert set(payload) == {"lines", "evaluation_scope"}
            line = payload["lines"][0]
            raw = {"observations": [{"check": c, "observation": "NOT_OBSERVED",
                "claim": "SYNTHETIC observation", "reason": "SYNTHETIC reason", "evidence": [
                    {"line_id": line["line_id"], "occurrence": 0, "quote": line["text"]}]}
                for c in sorted(cli.base.CHECKS)]}
        return kwargs["response_model"].model_validate(raw)


async def test_complete_and_partial_replay(frozen):
    record = cli.initial_record(frozen)
    captured = []
    await cli.run_benchmark(FakeProvider(), frozen, record, lambda n, v: captured.append(v))
    assert len(captured) == len(record["results"]) == 12
    assert [s["task"] for s in captured] == frozen["tasks"]
    for n in range(13):
        summary = cli.summarize(frozen, record["results"][:n])
        assert summary["accepted_extractions"] == n and summary["completed_cases"] == n // 3
        assert summary["complete"] == (n == 12)
        assert summary["decision"] == "KEEP_ORIGINAL" and not summary["semantic_fidelity_certified"]
    with pytest.raises(ValueError, match="FRESH_RECORD"):
        await cli.run_benchmark(FakeProvider(), frozen, record)
    changed = deepcopy(record["results"])
    changed[0]["report"]["input_sha256"] = "bad"
    with pytest.raises(ValueError, match="BINDING"):
        cli.summarize(frozen, changed)
    with pytest.raises(ValueError, match="ORDER"):
        cli.summarize(frozen, list(reversed(record["results"])))


@pytest.mark.parametrize("failure", ["none", "transport", "binding"])
@pytest.mark.skipif(os.name == 'nt', reason='POSIX private-file mode bits not expressible on Windows')
async def test_execute_private_failure_preservation(frozen, monkeypatch, tmp_path, failure):
    root = tmp_path / "root"
    (root / "data/real_acceptance").mkdir(parents=True)
    monkeypatch.setattr(cli, "ROOT", root)
    frozen["judge"].update(source="existing", credentials_ready=True, model="deepseek-chat")
    monkeypatch.setattr(cli, "manifest", lambda **kw: frozen)
    monkeypatch.setattr(cli, "judge_configuration", lambda source: (frozen["judge"], {}))
    providers = []
    class Provider(FakeProvider):
        def __init__(self, *, budget, **kwargs):
            self.budget, self.calls, self.closed = budget, 0, False
            self.logger = SimpleNamespace(records=[])
            providers.append(self)
        async def generate_json(self, **kwargs):
            self.budget.reserve(kwargs["messages"])
            self.calls += 1
            if failure == "transport" and self.calls == 2:
                raise RuntimeError("SYNTHETIC_SECRET")
            raw = await super().generate_json(**kwargs)
            if failure == "binding" and self.calls == 2:
                raw.observations[0].evidence[0].quote = "fabricated quotation"
            return raw
        async def close(self):
            self.closed = True
    monkeypatch.setattr(cli, "BoundedDeepSeekProvider", Provider)
    directory = root / "data/real_acceptance/SYNTHETIC"
    with pytest.raises(ValueError, match="EXPLICIT_SAME_MODEL"):
        await cli.execute(directory, frozen)
    assert not directory.exists()
    result = await cli.execute(directory, frozen, allow_same_model=True)
    assert len(result["results"]) == (12 if failure == "none" else 1)
    assert result["budget"]["reserved_requests"] == (12 if failure == "none" else 2)
    assert providers[0].closed and "SYNTHETIC_SECRET" not in json.dumps(result)
    snapshot = {p.name: p.read_bytes() for p in directory.iterdir()}
    verified = cli.verify_saved(directory)
    assert verified["summary"]["complete"] == (failure == "none")
    assert verified["model_calls"] == 0 and not verified["writes"]
    assert snapshot == {p.name: p.read_bytes() for p in directory.iterdir()}
    assert directory.stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in directory.iterdir())
    with pytest.raises(FileExistsError):
        await cli.execute(directory, frozen, allow_same_model=True)
    (directory / "structured-01.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="ARTIFACT_CHANGED"):
        cli.verify_saved(directory)


def test_default_zero_call(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys, "argv", ["command"])
    assert cli.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert not result["writes"] and result["model_calls"] == 0
    assert result["logical_calls"] == 12 and result["budget"]["max_requests"] == 14


def test_new_cases_and_requests_do_not_leak_author_labels():
    cases = cli.new_cases()
    assert len(cases) == 6 and len({p["family"] for p in cases}) == 2
    for pair in cases:
        assert set(pair) == {"case_id", "family", "original", "proposed"}
        for phase in ("SOURCE", "original", "proposed"):
            _, messages = cli.request_for(pair, phase)
            payload = json.loads(messages[-1]["content"])
            assert set(payload) == ({"source_bank", "adaptation_rules", "evaluation_scope"}
                                   if phase == "SOURCE" else {"lines", "evaluation_scope"})


def test_newtext_rejects_saved_case_expansion():
    with pytest.raises(ValueError, match="NO_SAVED_CASES"):
        cli.manifest(include_saved=True)


def test_changed_fixture_rejected(monkeypatch, tmp_path):
    fixture = tmp_path / "changed.json"
    fixture.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(cli, "FIXTURE", fixture)
    with pytest.raises(ValueError, match="FIXTURE_CHANGED"):
        cli.manifest()

"""The acceptance harness must not turn failures into unbounded paid retries."""
import json
import os
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from packages.infra.bounded_llm import RequestBudget
from scripts import check_segmented_chapter as probe


def test_fixture_plan_preserves_all_spans_and_repeated_dialogues():
    run = probe.fresh_session()
    plan = probe.manifest()
    spans = run.checkpoint()["payload"]["spans"]
    units = plan["plan"]["units"]
    assert plan["characters"] == 8632 and plan["chapter_count"] == 1
    assert len(units) == 4 and len(spans) == 117
    assert [sid for unit in units for sid in unit["source_span_ids"]] == [s["id"] for s in spans]
    assert [u["normalized_chars"] for u in units] == [2597, 2579, 2594, 856]
    expected = probe.expected_dialogues(spans)
    assert len(expected) == 16
    assert len({line["text"] for line in expected}) < len(expected)
    assert len({tuple(line["source_span_ids"]) for line in expected}) == 16
    assert probe.inspect_session(run)["dialogue_oracle"] == "NOT_READY"


def test_cli_default_does_not_create_files_or_require_a_key(tmp_path):
    env = dict(os.environ)
    env.pop("DEEPSEEK_API_KEY", None)
    env.pop("PYTHONPATH", None)
    result = subprocess.run([sys.executable, str(Path(probe.__file__).resolve())], cwd=tmp_path,
                            env=env, capture_output=True, text=True, timeout=15, check=False)
    assert result.returncode == 0
    assert json.loads(result.stdout)["status"] == "DRY_RUN_NO_WRITES_NO_MODEL"
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("retry", [True, 0, 1, None, "false", []])
def test_retry_requires_absent_or_literal_false(retry):
    with pytest.raises(ValueError, match="NO_RETRY"):
        probe.validate_command("analyze", {"retry": retry})
    probe.validate_command("analyze", {})
    probe.validate_command("analyze", {"retry": False})


def test_explicit_metadata_review_is_allowed_without_retry():
    probe.validate_command("review_scene_metadata", {"decision": {"scene_id": "local"}})
    with pytest.raises(ValueError, match="NO_RETRY"):
        probe.validate_command("review_scene_metadata", {"retry": True})


class InspectionSession:
    """Only tests the independent literal oracle, not runtime schema validation."""
    def __init__(self):
        self.payload = deepcopy(probe.fresh_session().checkpoint()["payload"])
        ids = self.payload["snapshot"]["analysis_units"]["units"][0]["source_span_ids"]
        spans = [s for s in self.payload["spans"] if s["id"] in ids]
        self.expected = probe.expected_dialogues(spans)
        self.story = {"characters": [{"id": name, "canonical_name": name} for name in ("林澈", "苏晚")],
                      "dialogues": [{"speaker_id": line["speaker"], "text": line["text"],
                                     "source_span_ids": line["source_span_ids"]} for line in self.expected]}
        self.payload["snapshot"]["candidate"] = {"story_structure": self.story, "structure_review_snapshot": None}
        self.generated = None

    def checkpoint(self):
        return {"payload": self.payload}

    def generation_result(self):
        return self.generated


@pytest.mark.parametrize("mutation", ["text", "speaker", "source", "order", "missing", "extra"])
def test_oracle_rejects_changes_even_for_repeated_text(mutation):
    run = InspectionSession()
    assert probe.inspect_session(run)["dialogue_oracle"] == "PASS"
    lines = run.story["dialogues"]
    if mutation == "text":
        lines[0]["text"] += "新增"
    elif mutation == "speaker":
        lines[0]["speaker_id"] = "苏晚"
    elif mutation == "source":
        lines[0]["source_span_ids"] = lines[-1]["source_span_ids"]
    elif mutation == "order":
        lines.reverse()
    elif mutation == "missing":
        lines.pop()
    else:
        lines.append(deepcopy(lines[0]))
    assert probe.inspect_session(run)["dialogue_oracle"] == "FAIL"


def test_generation_oracle_checks_all_units_not_only_current_one():
    run = InspectionSession()
    run.payload["snapshot"]["accepted_structure"] = {"characters": run.story["characters"]}
    all_lines = probe.expected_dialogues(run.payload["spans"])
    blocks = [{"block_type": "DIALOGUE", "speaker_id": line["speaker"], "text": line["text"],
               "source_span_ids": line["source_span_ids"]} for line in all_lines]
    run.generated = {"candidate": {"screenplay": {"scenes": [{"blocks": blocks}]}}}
    assert probe.inspect_session(run)["generation_oracle"]["status"] == "PASS"
    blocks[-1]["source_span_ids"] = blocks[0]["source_span_ids"]
    assert probe.inspect_session(run)["generation_oracle"]["status"] == "FAIL"


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    frozen = probe.manifest()
    monkeypatch.setattr(probe, "ROOT", tmp_path)
    monkeypatch.setattr(probe, "manifest", lambda: deepcopy(frozen))
    return tmp_path / "data/real_acceptance/probe"


@pytest.mark.asyncio
@pytest.mark.skipif(os.name == 'nt', reason='POSIX private-file mode bits not expressible on Windows')
async def test_init_and_inspect_are_no_model_and_init_never_overwrites(isolated, monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    result = await probe.execute(isolated, action="init")
    assert result["status"] == "INITIALIZED_NO_MODEL"
    assert (isolated.stat().st_mode & 0o777) == 0o700
    assert (await probe.execute(isolated, action="inspect"))["revision"] == 1
    with pytest.raises(FileExistsError):
        await probe.execute(isolated, action="init")
    budget = RequestBudget(isolated / "budget.sqlite", **probe.LIMITS)
    assert budget.status()["reserved_requests"] == 0
    assert not list(isolated.glob("step-*.json"))


@pytest.mark.asyncio
@pytest.mark.parametrize("target", ["source.txt", "manifest.json", "budget.sqlite", "chapters.sqlite"])
@pytest.mark.skipif(os.name == 'nt', reason='POSIX private-file mode bits not expressible on Windows')
async def test_missing_frozen_inputs_stop_without_recreation(isolated, target):
    await probe.execute(isolated, action="init")
    (isolated / target).unlink()
    with pytest.raises(ValueError, match="CHANGED_OR_INCOMPLETE"):
        await probe.execute(isolated, action="analyze", revision=1, request_id="test")
    assert not (isolated / target).exists()


@pytest.mark.asyncio
async def test_changed_implementation_and_stale_revision_stop(isolated, monkeypatch):
    await probe.execute(isolated, action="init")
    with pytest.raises(ValueError, match="CURRENT_REVISION"):
        await probe.execute(isolated, action="analyze", revision=0, request_id="test")
    changed = probe.manifest()
    changed["implementation_sha256"]["new.py"] = "changed"
    monkeypatch.setattr(probe, "manifest", lambda: changed)
    with pytest.raises(ValueError, match="CHANGED_OR_INCOMPLETE"):
        await probe.execute(isolated, action="analyze", revision=1, request_id="test")


@pytest.mark.asyncio
async def test_accept_cannot_bypass_oracle_before_analysis(isolated):
    await probe.execute(isolated, action="init")
    with pytest.raises(ValueError, match="DIALOGUE_MISMATCH"):
        await probe.execute(isolated, action="accept", revision=1, request_id="test", arguments={"decisions": {}})


@pytest.mark.asyncio
@pytest.mark.parametrize("status,inspection", [
    ("FAILED", {}), ("INCOMPLETE", {}), ("SUCCEEDED", {"dialogue_oracle": "FAIL"}),
    ("SUCCEEDED", {"generation_oracle": {"status": "FAIL"}}),
])
async def test_prior_failure_blocks_new_commands_but_not_inspection(isolated, status, inspection):
    await probe.execute(isolated, action="init")
    (isolated / "step-prior.json").write_text(json.dumps({"status": status, "inspection": inspection}))
    with pytest.raises(ValueError, match="PREVIOUS_EVIDENCE"):
        await probe.execute(isolated, action="analyze", revision=1, request_id="new")
    assert (await probe.execute(isolated, action="inspect"))["revision"] == 1


@pytest.mark.asyncio
async def test_runtime_failure_receipt_is_saved_and_cannot_be_retried(isolated):
    await probe.execute(isolated, action="init")
    # Invalid review has no model call; runtime still persists a FAILED receipt.
    result = await probe.execute(isolated, action="review_structure", revision=1, request_id="bad-review",
                                 arguments={"review_id": "nonexistent"})
    assert result["status"] == "FAILED" and result["readback_verified"]
    assert result["provider_calls"] == [] and result["budget"]["reserved_requests"] == 0
    assert json.loads((isolated / "step-bad-review.json").read_text()) == result
    with pytest.raises(ValueError, match="PREVIOUS_EVIDENCE"):
        await probe.execute(isolated, action="analyze", revision=result["result"]["revision"], request_id="new")


@pytest.mark.asyncio
@pytest.mark.skipif(os.name == 'nt', reason='POSIX private-file mode bits not expressible on Windows')
async def test_private_output_saved_before_normalization_and_never_overwritten(tmp_path):
    from pydantic import BaseModel
    class Output(BaseModel):
        text: str
    class Provider:
        calls = 0
        async def generate_json(self, **kwargs):
            self.calls += 1
            return Output(text="SYNTHETIC structured response, may fail later normalization")
    inner = Provider()
    wrapped = probe.RecordedProvider(inner, tmp_path, "generate")
    result = await wrapped.generate_json(stage="ADAPT_SCENE", prompt_version="test",
                                        messages=[{"content": "DO_NOT_PERSIST_INPUT"}], api_key="DO_NOT_PERSIST_SECRET")
    path = tmp_path / "structured-generate-001.json"
    data = json.loads(path.read_text())
    assert data["response"] == result.model_dump() and data["status"] == "UNNORMALIZED_MODEL_OUTPUT"
    assert "DO_NOT_PERSIST" not in path.read_text() and path.stat().st_mode & 0o777 == 0o600
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        await probe.RecordedProvider(inner, tmp_path, "generate").generate_json(stage="ADAPT_SCENE")
    assert inner.calls == 1 and path.read_bytes() == before


@pytest.mark.asyncio
async def test_diagnostic_failure_keeps_only_safe_type_and_does_not_retry(tmp_path):
    class Provider:
        calls = 0
        async def generate_json(self, **kwargs):
            self.calls += 1
            raise ValueError("PRIVATE_ERROR_BODY")
    inner = Provider()
    wrapped = probe.RecordedProvider(inner, tmp_path, "analysis")
    with pytest.raises(ValueError):
        await wrapped.generate_json(stage="EXTRACT_STRUCTURE")
    path = tmp_path / "structured-analysis-001.json"
    assert json.loads(path.read_text()) == {"status": "NO_STRUCTURED_RESPONSE", "error_type": "ValueError"}
    assert inner.calls == 1 and "PRIVATE_ERROR_BODY" not in path.read_text()

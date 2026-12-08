"""Independent story oracle and bounded real-model experiment guards."""
import json
import os
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from packages.infra.bounded_llm import RequestBudget
from scripts import check_narrative_chapter as probe


def test_original_story_plan_and_two_distinct_stop_events():
    session = probe.fresh_session()
    plan = probe.manifest()
    spans = session.checkpoint()["payload"]["spans"]
    assert plan["characters"] == 6305 and len(spans) == 60 and plan["chapter_count"] == 1
    units = plan["plan"]["units"]
    assert [u["normalized_chars"] for u in units] == [2579, 2563, 1158]
    assert [sid for u in units for sid in u["source_span_ids"]] == [s["id"] for s in spans]
    lines = probe.expected_dialogues(spans)
    assert len(lines) == 15 and {d["speaker"] for d in lines} == {"许宁", "周岑", "陈岳"}
    repeated = [d for d in lines if d["text"] == "先别动。"]
    assert len(repeated) == 2 and repeated[0]["source_span_ids"] != repeated[1]["source_span_ids"]
    assert probe.inspect_session(session)["dialogue_oracle"] == "NOT_READY"
    assert "not blind generalization" in plan["scope"]


def test_context_recheck_is_distinct_from_stopped_v1_run():
    plan = probe.manifest()
    assert plan["version"] == "narrative-acceptance-v2-context-v03"
    assert plan["run_id"] == "run:real-borrowed-light:context-v03"
    assert plan["run_id"] != "run:real-borrowed-light"
    assert plan["limits"] == {"max_requests": 26, "max_input_chars": 40000, "max_output_tokens": 8192}


def test_dry_run_needs_no_key_and_writes_nothing(tmp_path):
    env = dict(os.environ)
    env.pop("DEEPSEEK_API_KEY", None)
    env.pop("PYTHONPATH", None)
    result = subprocess.run([sys.executable, str(Path(probe.__file__).resolve())], cwd=tmp_path,
        env=env, text=True, capture_output=True, check=False, timeout=20)
    assert result.returncode == 0
    assert json.loads(result.stdout)["status"] == "DRY_RUN_NO_WRITES_NO_MODEL"
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("mutation", ["speaker", "quote", "missing", "duplicate"])
def test_oracle_is_checked_against_source_not_inferred_from_model(tmp_path, monkeypatch, mutation):
    oracle = json.loads(probe.ORACLE.read_text())
    if mutation == "speaker":
        oracle["dialogues"][0]["speaker"] = "周岑"
    elif mutation == "quote":
        oracle["dialogues"][0]["text"] = "改写"
    elif mutation == "missing":
        oracle["dialogues"].pop()
    else:
        oracle["dialogues"].append(oracle["dialogues"][-1])
    path = tmp_path / "oracle.json"
    path.write_text(json.dumps(oracle))
    monkeypatch.setattr(probe, "ORACLE", path)
    with pytest.raises(ValueError, match="ORACLE"):
        probe.expected_dialogues(probe.fresh_session().checkpoint()["payload"]["spans"])


class InspectionSession:
    def __init__(self):
        self.payload = deepcopy(probe.fresh_session().checkpoint()["payload"])
        ids = self.payload["snapshot"]["analysis_units"]["units"][0]["source_span_ids"]
        spans = [s for s in self.payload["spans"] if s["id"] in ids]
        lines = probe.expected_dialogues(spans)
        self.story = {"characters": [{"id": name, "canonical_name": name} for name in ("许宁", "周岑", "陈岳")],
            "scenes": [{"source_span_ids": list(ids)}],
            "dialogues": [{"speaker_id": d["speaker"], "text": d["text"], "source_span_ids": d["source_span_ids"]}
                          for d in lines]}
        self.payload["snapshot"]["candidate"] = {"story_structure": self.story, "structure_review_snapshot": None}
        self.generated = None

    def checkpoint(self):
        return {"payload": self.payload}

    def generation_result(self):
        return self.generated


@pytest.mark.parametrize("mutation", ["text", "speaker", "source", "order", "missing", "extra", "coverage"])
def test_exact_oracle_rejects_model_changes(mutation):
    session = InspectionSession()
    assert not probe.inspection_failed(probe.inspect_session(session))
    lines = session.story["dialogues"]
    if mutation == "text":
        lines[0]["text"] += "追加"
    elif mutation == "speaker":
        lines[0]["speaker_id"] = "周岑"
    elif mutation == "source":
        lines[0]["source_span_ids"] = lines[-1]["source_span_ids"]
    elif mutation == "order":
        lines.reverse()
    elif mutation == "missing":
        lines.pop()
    elif mutation == "extra":
        lines.append(deepcopy(lines[0]))
    else:
        session.story["scenes"][0]["source_span_ids"].pop()
    assert probe.inspection_failed(probe.inspect_session(session))


def test_generation_literal_pass_does_not_imply_semantic_approval():
    session = InspectionSession()
    session.payload["snapshot"]["accepted_structure"] = {"characters": session.story["characters"]}
    blocks = [{"block_type": "DIALOGUE", "speaker_id": d["speaker"], "text": d["text"],
               "source_span_ids": d["source_span_ids"]}
              for d in probe.expected_dialogues(session.payload["spans"])]
    session.generated = {"candidate": {"screenplay": {"scenes": [{"blocks": blocks}]}}}
    oracle = probe.inspect_session(session)["generation_oracle"]
    assert oracle["status"] == "PASS" and "REQUIRED" in oracle["semantic_review"]
    blocks.pop(9)  # Second identical quote is still a distinct required event.
    assert probe.inspect_session(session)["generation_oracle"]["status"] == "FAIL"


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    frozen = probe.manifest()
    monkeypatch.setattr(probe, "ROOT", tmp_path)
    monkeypatch.setattr(probe, "manifest", lambda: deepcopy(frozen))
    return tmp_path / "data/real_acceptance/probe"


@pytest.mark.asyncio
async def test_init_is_private_exclusive_zero_calls_and_inspect_read_only(isolated, monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    assert (await probe.execute(isolated, action="init"))["revision"] == 1
    originals = {p.name: p.read_bytes() for p in isolated.iterdir() if p.is_file()}
    assert (await probe.execute(isolated, action="inspect"))["revision"] == 1
    assert originals == {p.name: p.read_bytes() for p in isolated.iterdir() if p.is_file()}
    if os.name == "posix":  # 0o600/0o700 为 POSIX 权限语义，Windows 无该 mode 位
        assert isolated.stat().st_mode & 0o777 == 0o700
        for name in ("source.txt", "manifest.json", "budget.sqlite", "chapters.sqlite"):
            assert (isolated / name).stat().st_mode & 0o777 == 0o600
    assert RequestBudget(isolated / "budget.sqlite", **probe.LIMITS).status()["reserved_requests"] == 0
    with pytest.raises(FileExistsError):
        await probe.execute(isolated, action="init")


@pytest.mark.asyncio
@pytest.mark.parametrize("target", ["source.txt", "manifest.json", "budget.sqlite", "chapters.sqlite"])
async def test_missing_inputs_are_never_recreated(isolated, target):
    await probe.execute(isolated, action="init")
    (isolated / target).unlink()
    with pytest.raises(ValueError, match="CHANGED_OR_INCOMPLETE"):
        await probe.execute(isolated, action="analyze", revision=1, request_id="first")
    assert not (isolated / target).exists()


@pytest.mark.asyncio
async def test_stale_revision_unready_accept_and_changed_manifest(isolated, monkeypatch):
    await probe.execute(isolated, action="init")
    with pytest.raises(ValueError, match="CURRENT_REVISION"):
        await probe.execute(isolated, action="analyze", revision=0, request_id="first")
    with pytest.raises(ValueError, match="ORACLE_MISMATCH"):
        await probe.execute(isolated, action="accept", revision=1, request_id="first")
    changed = probe.manifest()
    changed["model"]["fast_model"] = "different"
    monkeypatch.setattr(probe, "manifest", lambda: changed)
    with pytest.raises(ValueError, match="CHANGED_OR_INCOMPLETE"):
        await probe.execute(isolated, action="analyze", revision=1, request_id="first")


@pytest.mark.asyncio
@pytest.mark.parametrize("previous", [
    {"status": "FAILED"}, {"status": "INCOMPLETE"},
    {"status": "SUCCEEDED", "inspection": {"source_coverage": "FAIL"}},
    {"status": "SUCCEEDED", "inspection": {"dialogue_oracle": "FAIL"}},
    {"status": "SUCCEEDED", "inspection": {"generation_oracle": {"status": "FAIL"}}}
])
async def test_previous_failure_cannot_be_bypassed_with_new_request(isolated, previous):
    await probe.execute(isolated, action="init")
    probe.private_json(isolated / "step-old.json", previous)
    with pytest.raises(ValueError, match="PREVIOUS_EVIDENCE"):
        await probe.execute(isolated, action="analyze", revision=1, request_id="new")
    assert (await probe.execute(isolated, action="inspect"))["revision"] == 1


@pytest.mark.asyncio
async def test_semantic_stop_remains_inspectable(isolated):
    await probe.execute(isolated, action="init")
    probe.private_json(isolated / "STOP.json", {"reason": "semantic mismatch"})
    with pytest.raises(ValueError, match="SEMANTIC_REVIEW"):
        await probe.execute(isolated, action="analyze", revision=1, request_id="new")
    assert (await probe.execute(isolated, action="inspect"))["revision"] == 1


@pytest.mark.asyncio
async def test_failed_local_review_saves_private_receipt_and_stops(isolated):
    await probe.execute(isolated, action="init")
    result = await probe.execute(isolated, action="review_structure", revision=1,
                                 request_id="bad", arguments={"review_id": "nonexistent"})
    assert result["status"] == "FAILED" and result["readback_verified"]
    assert result["provider_calls"] == [] and result["budget"]["reserved_requests"] == 0
    path = isolated / "step-bad.json"
    if os.name == "posix":  # 0o600 为 POSIX 权限语义，Windows 无该 mode 位
        assert json.loads(path.read_text()) == result and path.stat().st_mode & 0o777 == 0o600
    else:
        assert json.loads(path.read_text()) == result
    with pytest.raises(ValueError, match="PREVIOUS_EVIDENCE"):
        await probe.execute(isolated, action="analyze", revision=2, request_id="new")

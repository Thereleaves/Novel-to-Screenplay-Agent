import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from tests.agent.test_chapter_analysis import ChapterProvider, session
from tests.agent.test_chapter_runtime import setup


def claim(store, common):
    return store.claim(project_id="book", run_id="run:book",
        expected_source_sha256=common["source_sha256"], expected_revision=1,
        request_id="interrupted", command={"action": "analyze", "arguments": {}})[0]


def diagnostic(store, common):
    return store.diagnose(project_id="book", run_id="run:book",
                          expected_source_sha256=common["source_sha256"])


def recovery_args(store, common):
    return {"project_id": "book", "run_id": "run:book", "expected_source_sha256": common["source_sha256"],
        "expected_diagnostic_fingerprint": diagnostic(store, common)["fingerprint"],
        "recovery_request_id": "recover:1", "operator": "test-operator", "reason": "test worker stopped",
        "worker_stopped": True, "accept_unknown_call_outcome": True}


def test_diagnostic_is_read_only_and_omits_source_and_token(tmp_path):
    store, _, common = setup(tmp_path)
    assert diagnostic(store, common)["execution_state"] == "IDLE"
    token = claim(store, common)
    before = diagnostic(store, common)
    assert before == diagnostic(store, common)
    assert before["revision"] == 1 and before["execution_state"] == "CLAIMED"
    assert before["worker_liveness"] == "UNKNOWN"
    serialized = json.dumps(before, ensure_ascii=False)
    assert token not in serialized and "苏晚" not in serialized
    assert "candidate" not in before and "snapshot" not in before
    with sqlite3.connect(store.path) as db:
        assert db.execute("SELECT COUNT(*) FROM chapter_recoveries").fetchone()[0] == 0


@pytest.mark.asyncio
async def test_recovery_preserves_state_fences_old_worker_and_allows_explicit_new_request(tmp_path):
    store, runtime, common = setup(tmp_path)
    token = claim(store, common)
    args = recovery_args(store, common)
    recovered = store.recover_interrupted(**args)
    assert recovered["status"] == "INTERRUPTED" and recovered["revision"] == 2
    assert recovered["snapshot"] == session().snapshot()
    assert diagnostic(store, common)["execution_state"] == "IDLE"
    assert recovered["recovery"]["external_call_outcome"] == "UNKNOWN"
    # An old executor cannot commit even if it supplies the newer revision.
    for revision in (1, 2):
        with pytest.raises(ValueError, match="STALE_EXECUTION_TOKEN"):
            store.finish(session(), expected_revision=revision, request_id="interrupted",
                         token=token, status="SUCCEEDED")
    provider = ChapterProvider()
    replay = await runtime.execute(**common, expected_revision=1, request_id="interrupted",
                                    action="analyze", provider=provider)
    assert replay == recovered and not provider.calls
    with pytest.raises(ValueError, match="REVISION_CONFLICT"):
        await runtime.execute(**common, expected_revision=1, request_id="new",
                               action="analyze", provider=provider)
    resumed = await runtime.execute(**common, expected_revision=2, request_id="new",
                                    action="analyze", provider=provider)
    assert resumed["status"] == "SUCCEEDED" and resumed["revision"] == 3
    assert len(provider.calls) == 2
    assert store.recover_interrupted(**args) == recovered
    assert diagnostic(store, common)["revision"] == 3  # Old recovery replay cannot roll back.


@pytest.mark.parametrize("field,value", [("worker_stopped", False), ("worker_stopped", 1),
    ("accept_unknown_call_outcome", False), ("operator", " "), ("reason", "")])
def test_missing_recovery_acknowledgement_changes_nothing(tmp_path, field, value):
    store, _, common = setup(tmp_path)
    claim(store, common)
    before = diagnostic(store, common)
    args = recovery_args(store, common)
    args[field] = value
    with pytest.raises(ValueError, match="ACKNOWLEDGEMENT_REQUIRED"):
        store.recover_interrupted(**args)
    assert diagnostic(store, common) == before


def test_completed_worker_invalidates_diagnostic(tmp_path):
    store, _, common = setup(tmp_path)
    token = claim(store, common)
    args = recovery_args(store, common)
    store.finish(session(), expected_revision=1, request_id="interrupted", token=token, status="FAILED")
    with pytest.raises(ValueError, match="STALE_RECOVERY_DIAGNOSTIC"):
        store.recover_interrupted(**args)
    assert diagnostic(store, common)["revision"] == 2


def test_idle_recovery_and_mismatched_source_rejected(tmp_path):
    store, _, common = setup(tmp_path)
    with pytest.raises(ValueError, match="NO_ACTIVE_EXECUTION"):
        store.recover_interrupted(**recovery_args(store, common))
    with pytest.raises(ValueError, match="SOURCE_MISMATCH"):
        store.diagnose(project_id="book", run_id="run:book", expected_source_sha256="wrong")


def test_recovery_request_id_cannot_change_reason(tmp_path):
    store, _, common = setup(tmp_path)
    claim(store, common)
    args = recovery_args(store, common)
    store.recover_interrupted(**args)
    args["reason"] = "different"
    with pytest.raises(ValueError, match="IDEMPOTENCY_CONFLICT"):
        store.recover_interrupted(**args)


def test_recovery_receipt_failure_rolls_back_everything(tmp_path):
    store, _, common = setup(tmp_path)
    claim(store, common)
    before = diagnostic(store, common)
    with sqlite3.connect(store.path) as db:
        db.execute("""CREATE TRIGGER reject_recovery BEFORE INSERT ON chapter_recoveries
            BEGIN SELECT RAISE(ABORT, 'injected'); END""")
    with pytest.raises(sqlite3.IntegrityError):
        store.recover_interrupted(**recovery_args(store, common))
    assert diagnostic(store, common) == before
    with sqlite3.connect(store.path) as db:
        assert db.execute("SELECT COUNT(*) FROM chapter_checkpoint_requests").fetchone()[0] == 1


@pytest.mark.parametrize("exists", [True, False])
def test_diagnostic_cli_is_read_only_and_runs_without_pythonpath(tmp_path, exists):
    store, _, common = setup(tmp_path)
    claim(store, common)
    target = store.path if exists else tmp_path / "missing.sqlite"
    before = store.path.read_bytes()
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    script = Path(__file__).resolve().parents[2] / "scripts" / "inspect_chapter_execution.py"
    result = subprocess.run([sys.executable, str(script), str(target), "--project-id", "book",
        "--run-id", "run:book", "--source-sha256", common["source_sha256"]],
        cwd=tmp_path, env=env, capture_output=True, text=True, timeout=20, check=False)
    if exists:
        assert result.returncode == 0
        assert json.loads(result.stdout) == diagnostic(store, common)
    else:
        assert result.returncode == 1 and not target.exists()
        assert json.loads(result.stderr)["error"] == "CHAPTER_DIAGNOSTIC_FAILED"
    assert store.path.read_bytes() == before

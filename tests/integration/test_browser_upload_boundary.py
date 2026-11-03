"""Acceptance guard reads real DB state; fake Provider only for no-network tests."""
import hashlib
import json

import pytest

from scripts.acceptance_upload import UploadSession
from scripts.run_real_upload_acceptance import sample_paths
from tests.integration.test_upload_analysis_chain import (
    env as env,  # noqa: PLC0414 — pytest fixture export
)
from tests.integration.test_upload_analysis_chain import settled, start, upload


def session_for(workdir):
    sample, source, expected = sample_paths("dark_archive_browser")
    identity = {
        "sample": sample, "project_id": None, "run_id": None,
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "expected_sha256": hashlib.sha256(expected.read_bytes()).hexdigest(),
    }
    return UploadSession(workdir, identity), source


@pytest.mark.parametrize("matching", [True, False])
def test_guard_tracks_real_upload_and_never_accepts_wrong_source(env, matching):
    client, _, workdir = env
    guard, source = session_for(workdir)
    guard.refresh()
    assert guard.allowed("POST", "/api/projects")
    pid, _ = upload(client, source.read_text("utf-8") if matching else "不同的原文")
    guard.refresh()
    assert guard.identity["project_id"] == pid
    assert guard.source_matches is matching
    assert guard.allowed("POST", f"/api/projects/{pid}/runs/analyze") is matching
    assert not guard.allowed("POST", "/api/projects")
    assert not guard.allowed("POST", f"/api/projects/{pid}/sources")
    guard.identity["expected_sha256"] = "changed"
    with pytest.raises(ValueError, match="changed since analysis"):
        guard.refresh()


def test_guard_rejects_multiple_projects(env):
    client, _, workdir = env
    guard, _ = session_for(workdir)
    upload(client)
    upload(client)
    with pytest.raises(ValueError, match="one project"):
        guard.refresh()


def test_guard_saves_first_analysis_and_blocks_failed_fixed_oracle(env):
    client, _, workdir = env
    guard, _ = session_for(workdir)
    pid, _ = upload(client)
    rid = start(client, pid)
    assert settled(client, rid)["status"] == "WAITING_REVIEW"
    guard.refresh()
    original = (workdir / "analyze-structure.json").read_bytes()
    assert not json.loads((workdir / "analyze-quality.json").read_text())["passed"]
    assert not guard.allowed("POST", f"/api/runs/{rid}/resume")
    # Even if source matching passed, an incorrect oracle prevents generation.
    guard.source_matches = True
    assert not guard.allowed("POST", f"/api/runs/{rid}/resume")
    guard.refresh()
    assert (workdir / "analyze-structure.json").read_bytes() == original

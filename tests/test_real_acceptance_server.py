"""Explicit opt-in and write isolation for the real-model browser server."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.acceptance_upload import upload_write_allowed
from scripts.serve_real_acceptance import validate_workdir, write_allowed


def clean_cli_env():
    env = {**os.environ, "DEEPSEEK_API_KEY": "", "PYTHON_DOTENV_DISABLED": "1"}
    env.pop("PYTHONPATH", None)
    return env


def test_multi_scene_browser_sample_cannot_enable_writes(monkeypatch, tmp_path):
    from scripts import serve_real_acceptance as server

    monkeypatch.setattr(sys, "argv", ["server", "--execute", "--workdir", str(tmp_path)])
    monkeypatch.setattr(server, "validate_workdir", lambda _: (tmp_path, {"sample": "archive_courtyard"}))
    with pytest.raises(ValueError, match="read-only browser acceptance only"):
        server.main()
    assert list(tmp_path.iterdir()) == []


def test_server_default_does_not_start_or_require_credentials():
    result = subprocess.run(
        [sys.executable, "scripts/serve_real_acceptance.py"],
        env=clean_cli_env(),
        capture_output=True, text=True, timeout=10, check=False,
    )
    assert result.returncode == 0 and "DRY_RUN" in result.stdout


@pytest.mark.parametrize("flags,code", [
    (["--fresh-upload"], 0),
    (["--fresh-upload", "--read-only"], 2),
    (["--fresh-upload", "--workdir", "/tmp/unused"], 2),
    (["--read-only", "--readback-label", "export-check"], 0),
    (["--readback-label", "export-check"], 2),
    (["--read-only", "--readback-label", "../overwrite"], 2),
])
def test_fresh_server_explicit_mode_without_network(flags, code):
    result = subprocess.run(
        [sys.executable, "scripts/serve_real_acceptance.py", *flags],
        env=clean_cli_env(),
        capture_output=True, text=True, timeout=10, check=False,
    )
    assert result.returncode == code
    if code == 0:
        assert "DRY_RUN" in result.stdout


@pytest.mark.parametrize("project,source,matches,run,path,allowed", [
    (None, False, False, None, "/api/projects", True),
    (None, False, False, None, "/api/projects/p/sources", False),
    ("p", False, False, None, "/api/projects", False),
    ("p", False, False, None, "/api/projects/p/sources", True),
    ("p", False, False, None, "/api/projects/other/sources", False),
    ("p", False, False, None, "/api/projects/p/runs/analyze", False),
    ("p", True, False, None, "/api/projects/p/runs/analyze", False),
    ("p", True, True, None, "/api/projects/p/runs/analyze", True),
    ("p", True, True, "r", "/api/projects/p/runs/analyze", False),
    ("p", True, True, "r", "/api/projects/p/sources", False),
    ("p", True, False, "r", "/api/runs/r/resume", False),
    ("p", True, True, "r", "/api/runs/r/resume", True),
    ("p", True, True, "r", "/api/runs/r/reviews/line/accept", True),
    ("p", True, True, "r", "/api/runs/other/resume", False),
    ("p", True, True, "r", "/api/runs/other/reviews/line/accept", False),
])
def test_fresh_browser_write_sequence(project, source, matches, run, path, allowed):
    kwargs = {"project_id": project, "has_source": source, "source_matches": matches, "run_id": run}
    assert upload_write_allowed("POST", path, **kwargs) is allowed
    assert not upload_write_allowed("DELETE", path, **kwargs)
    assert upload_write_allowed("GET", path, **kwargs)


def test_server_rejects_external_or_missing_directory(tmp_path):
    with pytest.raises(ValueError, match="isolated"):
        validate_workdir(tmp_path)
    with pytest.raises(ValueError, match="database"):
        validate_workdir(Path("data/real_acceptance/nonexistent-server-test"))


@pytest.mark.parametrize("method,path,allowed", [
    ("GET", "/health", True),
    ("POST", "/api/runs/run:test/resume", True),
    ("POST", "/api/runs/run:test/reviews/line:test/accept", True),
    ("POST", "/api/runs/run:other/resume", False),
    ("POST", "/api/projects", False),
    ("POST", "/api/projects/proj/runs/analyze", False),
    ("DELETE", "/api/runs/run:test/resume", False),
])
def test_server_only_allows_selected_run_review_and_resume(method, path, allowed):
    assert write_allowed(method, path, "run:test", read_only=False) is allowed
    assert write_allowed(method, path, "run:test", read_only=True) is (method == "GET")

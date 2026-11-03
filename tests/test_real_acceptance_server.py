"""Explicit opt-in and write isolation for the real-model browser server."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.serve_real_acceptance import validate_workdir, write_allowed


def test_server_default_does_not_start_or_require_credentials():
    result = subprocess.run(
        [sys.executable, "scripts/serve_real_acceptance.py"],
        env={**os.environ, "DEEPSEEK_API_KEY": "", "PYTHON_DOTENV_DISABLED": "1"},
        capture_output=True, text=True, timeout=10, check=False,
    )
    assert result.returncode == 0 and "DRY_RUN" in result.stdout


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

"""Exercise the test-only launcher as a process, including fresh DB and shutdown.

Do not import its CLI module into pytest: it configures an isolated process-wide app.
"""

from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(os.name != "posix", reason="process lifecycle tests use POSIX SIGINT")


def wait_until(check, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if result := check():
            return result
        time.sleep(0.05)
    pytest.fail("acceptance server did not reach expected state")


@contextmanager
def server(tmp_path, *args, workdir=None):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    workdir = workdir or tmp_path / "seed"
    with (tmp_path / "server.log").open("w+") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "tests.acceptance.server", "--workdir", str(workdir),
             "--port", str(port), "--drain-timeout", "5", *args],
            cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT)},
            stdout=log, stderr=subprocess.STDOUT,
        )
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=2) as client:
            def healthy():
                if process.poll() is not None:
                    log.seek(0)
                    pytest.fail(log.read())
                try:
                    return client.get("/health").is_success
                except httpx.TransportError:
                    return False

            try:
                wait_until(healthy)
                yield client, process, workdir
            finally:
                if process.poll() is None:
                    process.send_signal(signal.SIGINT)
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=5)


def result(client, run_id):
    response = client.get(f"/api/runs/{run_id}/results")
    assert response.status_code == 200
    return response.json()


@pytest.mark.parametrize("scenario", ["success", "failure", "bad_quote"])
def test_fresh_single_review_block_and_terminal_result(tmp_path, scenario):
    with server(tmp_path, "--profile", "single", "--scenario", scenario) as (client, _, workdir):
        seed = json.loads((workdir / "seed.json").read_text())
        run = seed["run_id"]
        assert client.post(f"/api/runs/{run}/resume").status_code == 409
        assert client.get("/api/_acceptance/info").json()["provider_logical_calls"] == 0
        accept = seed["review_accept_example"]
        assert client.post(accept["url"], json=accept["body"]).status_code == 200
        assert client.post(f"/api/runs/{run}/resume").status_code == 202
        expected = "COMPLETED" if scenario == "success" else "FAILED"
        wait_until(lambda: result(client, run)["run_status"]["status"] == expected)
        output = result(client, run)
        assert client.get("/api/_acceptance/info").json()["provider_logical_calls"] == (
            2 if scenario == "bad_quote" else 1
        )
        if scenario == "success":
            assert output["screenplay"] and output["rolebooks"] and output["validation"]
            assert output["validation"]["content"]["passed"] is True
        else:
            assert output["screenplay"] is None
            assert output["rolebooks"] == []
            assert output["validation"] is None


def test_auto_release_starts_on_generation_not_server_start(tmp_path):
    with server(tmp_path, "--slow-seconds", "0.8") as (client, _, _):
        time.sleep(1)
        before = client.get("/api/_acceptance/info").json()
        assert before["d01_released"] is False
        assert client.post("/api/runs/run:acc:pending/resume").status_code == 202
        assert result(client, "run:acc:pending")["run_status"]["status"] == "RUNNING"
        wait_until(lambda: result(client, "run:acc:pending")["run_status"]["status"] == "COMPLETED")
        after = client.get("/api/_acceptance/info").json()
        assert after["d01_released"] is True
        assert after["started_at"] == before["started_at"]


def test_shutdown_releases_gated_job_and_restart_preserves_result(tmp_path):
    with server(tmp_path) as (client, process, workdir):
        assert client.post("/api/runs/run:acc:pending/resume").status_code == 202
        wait_until(lambda: client.get("/api/_acceptance/info").json()["provider_logical_calls"] == 1)
        assert result(client, "run:acc:pending")["run_status"]["status"] == "RUNNING"
        process.send_signal(signal.SIGINT)
        assert process.wait(timeout=10) == 0
    manifest = (workdir / "seed.json").read_bytes()
    with server(tmp_path, workdir=workdir) as (client, _, _):
        output = result(client, "run:acc:pending")
        assert output["run_status"]["status"] == "COMPLETED"
        assert output["screenplay"] and output["validation"]
        assert (workdir / "seed.json").read_bytes() == manifest


def test_shutdown_timeout_is_not_reported_as_success(tmp_path):
    with server(tmp_path, "--profile", "single", "--scenario", "slow",
                "--slow-seconds", "30", "--drain-timeout", "0.01") as (client, process, workdir):
        seed = json.loads((workdir / "seed.json").read_text())
        accept = seed["review_accept_example"]
        assert client.post(accept["url"], json=accept["body"]).status_code == 200
        assert client.post(f"/api/runs/{seed['run_id']}/resume").status_code == 202
        wait_until(lambda: client.get("/api/_acceptance/info").json()["provider_logical_calls"] == 1)
        process.send_signal(signal.SIGINT)
        assert process.wait(timeout=10) == 1


@pytest.mark.parametrize("mismatch", ["profile", "scenario", "database", "manifest"])
def test_unsafe_workdir_reuse_fails_without_overwriting(tmp_path, mismatch):
    with server(tmp_path, "--profile", "single") as (_, _, workdir):
        pass
    args = ["--profile", "single"]
    if mismatch == "profile":
        args = ["--profile", "multi"]
    elif mismatch == "scenario":
        args += ["--scenario", "failure"]
    elif mismatch == "database":
        (workdir / "acceptance.db").rename(workdir / "saved.db")
    else:
        (workdir / "seed.json").rename(workdir / "saved-seed.json")
    saved = {path.name: path.read_bytes() for path in workdir.iterdir() if path.is_file()}
    completed = subprocess.run(
        [sys.executable, "-m", "tests.acceptance.server", "--workdir", str(workdir), *args],
        cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT)},
        capture_output=True, text=True, timeout=15, check=False,
    )
    assert completed.returncode != 0
    assert "workdir" in completed.stderr
    assert saved == {path.name: path.read_bytes() for path in workdir.iterdir() if path.is_file()}

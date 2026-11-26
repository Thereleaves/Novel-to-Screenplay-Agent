"""Launcher failures must be actionable, offline and secret-safe."""
from unittest.mock import AsyncMock

import pytest

from scripts import serve_fresh_quality as server


@pytest.mark.parametrize("token", [None, "short-secret", "密" * 32])
def test_invalid_token_stops_before_evidence(monkeypatch, capsys, token):
    if token is None:
        monkeypatch.delenv("CHAPTER_ACCESS_TOKEN", raising=False)
    else:
        monkeypatch.setenv("CHAPTER_ACCESS_TOKEN", token)
    prepare = AsyncMock()
    monkeypatch.setattr(server.exporter, "prepare", prepare)
    with pytest.raises(SystemExit) as exc:
        server.main(["--execute"])
    assert exc.value.code == 2
    prepare.assert_not_called()
    error = capsys.readouterr().err
    assert "32 ASCII" in error
    assert token is None or token not in error


@pytest.mark.parametrize("port", ["0", "65536", "-1"])
def test_invalid_port_stops_before_evidence(monkeypatch, port):
    prepare = AsyncMock()
    monkeypatch.setattr(server.exporter, "prepare", prepare)
    with pytest.raises(SystemExit) as exc:
        server.main(["--port", port])
    assert exc.value.code == 2
    prepare.assert_not_called()


@pytest.mark.parametrize("execute", [False, True])
@pytest.mark.parametrize("exception,code", [
    (FileNotFoundError, "PRIVATE_EVIDENCE_MISSING"),
    (ValueError, "EVIDENCE_VERIFICATION_FAILED"),
    (KeyError, "EVIDENCE_VERIFICATION_FAILED"),
    (PermissionError, "EVIDENCE_READ_FAILED"),
])
def test_evidence_failure_closed_and_redacted(monkeypatch, capsys, execute, exception, code):
    monkeypatch.setenv("CHAPTER_ACCESS_TOKEN", "test-only-token-32-characters-long")
    monkeypatch.setattr(server.exporter, "prepare", AsyncMock(side_effect=exception("private-sensitive-value")))
    with pytest.raises(SystemExit) as exc:
        server.main(["--execute"] if execute else [])
    assert exc.value.code == 2
    captured = capsys.readouterr()
    assert code in captured.err and "private-sensitive-value" not in captured.err
    assert "Traceback" not in captured.err and not captured.out


def test_preflight_requires_no_token(monkeypatch, capsys):
    monkeypatch.delenv("CHAPTER_ACCESS_TOKEN", raising=False)
    monkeypatch.setattr(server.exporter, "prepare", AsyncMock(return_value={"report_sha256": "a" * 64}))
    server.main([])
    assert '"status": "VERIFIED_READ_ONLY"' in capsys.readouterr().out


async def test_factory_rejects_token_before_read(monkeypatch):
    prepare = AsyncMock()
    monkeypatch.setattr(server.exporter, "prepare", prepare)
    with pytest.raises(ValueError, match="STRONG_TOKEN_REQUIRED"):
        await server.create_app("short")
    prepare.assert_not_called()

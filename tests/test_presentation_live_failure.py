"""Read-only replay of one real failure; private evidence optional, no provider."""
import os

import pytest

from scripts import run_presentation_diagnostic as runner


def test_frozen_live_source_failure_remains_rejected_and_charged():
    if os.environ.get("LIVE_BROWSER_EVIDENCE") != "1":
        pytest.skip("Requires frozen private failed trial")
    public = runner.read(runner.ROOT / "notes/reviews/A_PRESENTATION_DIAGNOSTIC_FAILURE_2026-11-25.json")
    before = {p.name: runner.sha(p) for p in runner.OUTPUT.iterdir()}
    assert before == public["files_sha256"]
    plan = runner.read(runner.OUTPUT / "manifest.json")
    result = runner.read(runner.OUTPUT / "result.json")
    assert runner.digest(plan) == public["plan_sha256"] == result["manifest_sha256"]
    runner.verify_files(plan)
    row = runner.select(plan["inputs"], plan["scene_id"])
    raw = runner.read(runner.OUTPUT / "raw-source.json")
    assert raw["messages_sha256"] == runner.digest(runner.protocol.messages(row, "source"))
    with pytest.raises(ValueError, match="^SOURCE_QUOTE_OFFSETS_INVALID$"):
        runner.protocol.validated_source(raw["response"], row["source_payload"])
    with pytest.raises(ValueError, match="COMPLETE_REPORT_REQUIRED"):
        runner.replay()
    assert result["report"] is None and result["status"] == "FAILED"
    assert result["budget"]["new_attempts"] == result["budget"]["settled_attempts"] == 180
    assert result["budget"]["accounted_cny"] == 5.140142
    assert not (runner.OUTPUT / "raw-candidate.json").exists()
    assert before == {p.name: runner.sha(p) for p in runner.OUTPUT.iterdir()}

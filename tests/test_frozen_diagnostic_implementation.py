"""Historical diagnostic bytes are evidence, including trailing newlines."""
import hashlib
import json

import pytest

from scripts import check_dialogue_boundaries, check_dialogue_newtext

RUNNERS = (check_dialogue_boundaries, check_dialogue_newtext)
FROZEN_ENTRIES = sorted({
    (path, expected)
    for runner in RUNNERS
    for path, expected in json.loads(runner.OFFLINE.read_text(encoding="utf-8"))[
        "frozen_implementation_sha256"
    ].items()
})


@pytest.mark.parametrize("path,expected", FROZEN_ENTRIES, ids=[p for p, _ in FROZEN_ENTRIES])
def test_historical_implementation_bytes_are_preserved(path, expected):
    actual = hashlib.sha256((check_dialogue_boundaries.ROOT / path).read_bytes()).hexdigest()
    assert actual == expected, f"Frozen evidence implementation changed: {path}"


@pytest.mark.parametrize("runner", RUNNERS, ids=[r.__name__ for r in RUNNERS])
@pytest.mark.parametrize("path", [
    "scripts/check_dialogue_obligations.py",
    "scripts/check_dialogue_pairwise_source.py",
])
def test_implementation_mismatch_remains_blocking(monkeypatch, runner, path):
    original = runner.file_sha256
    target = runner.ROOT / path
    monkeypatch.setattr(runner, "file_sha256", lambda p: "0" * 64 if p == target else original(p))
    with pytest.raises(ValueError, match="^FROZEN_IMPLEMENTATION_CHANGED$"):
        runner.manifest()

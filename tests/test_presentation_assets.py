"""Bundled presentation text must not drift from the frozen acceptance source."""
from pathlib import Path


def test_bundled_two_scene_sample_matches_frozen_source():
    root = Path(__file__).resolve().parents[1]
    assert (root / "apps/web/src/assets/archive_courtyard.txt").read_text("utf-8") == (
        root / "notes/fixtures/original/archive_courtyard_20261103.txt"
    ).read_text("utf-8")

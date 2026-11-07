from types import SimpleNamespace

import pytest

from scripts import inspect_capacity_quality as quality


@pytest.mark.parametrize("result", [None, {"outcome": "FAILED", "candidate": None},
                                   {"outcome": "READY_CANDIDATE", "candidate": None}])
def test_quality_preparation_requires_complete_saved_candidate(tmp_path, monkeypatch, result):
    def store(path, *, read_only):
        assert read_only is True
        assert path == tmp_path / "medium.sqlite"
        def load(**kwargs):
            assert kwargs == {"project_id": "capacity-medium", "run_id": "run:capacity-medium",
                              "expected_source_sha256": "test-hash"}
            return SimpleNamespace(generation_result=lambda: result), 14
        return SimpleNamespace(load=load)
    monkeypatch.setattr(quality, "ChapterCheckpointStore", store)
    monkeypatch.setattr(quality, "inspect_tier", lambda _: {"source_sha256": "test-hash"})
    with pytest.raises(ValueError, match="COMPLETE_SAVED_CANDIDATE_REQUIRED"):
        quality.inspect(tmp_path, "medium")
    assert list(tmp_path.iterdir()) == []


def test_quality_inspection_never_creates_missing_database(tmp_path):
    with pytest.raises(ValueError, match="CHECKPOINT_DATABASE_NOT_FOUND"):
        quality.inspect(tmp_path, "medium")
    assert list(tmp_path.iterdir()) == []

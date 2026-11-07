from types import SimpleNamespace

from packages.infra.parsing import parse_text
from scripts import inspect_capacity_review as review


def test_review_aid_reports_mismatch_without_approval(tmp_path, monkeypatch):
    source = '第1章 房间\n\n林澈说：“等一下。”'
    spans = parse_text(source, filename="capacity-small.txt").spans
    snapshot = {"current_chapter_index": 0, "candidate": {
        "story_structure": {"characters": [{"id": "c", "canonical_name": "苏晚"}],
            "dialogues": [{"speaker_id": "c", "text": "等一下。"}],
            "scenes": [{"source_span_ids": [s.id for s in spans], "summary": "测试"}]},
        "pending_review_ids": ["review"], "structure_review_snapshot": None,
        "structure_core": {"unresolved": []}}}
    monkeypatch.setattr(review, "source_for", lambda _: source)
    monkeypatch.setattr(review, "inspect_tier", lambda _: {"source_sha256": "test"})
    monkeypatch.setattr(review, "ChapterCheckpointStore", lambda *a, **kw:
        SimpleNamespace(load=lambda **kw: (SimpleNamespace(snapshot=lambda: snapshot), 2)))
    result = review.inspect(tmp_path, "small")
    assert result["exact_span_coverage"]
    assert not result["exact_dialogue_oracle"]
    assert result["pending"] == ["review"]
    assert not result["automatic_approval"]
    snapshot["candidate"] = None
    snapshot["status"] = "PENDING"
    assert review.inspect(tmp_path, "small")["status"] == "NO_REVIEWABLE_STORY"

import pytest

from packages.infra.parsing import parse_text
from scripts.inspect_source_capacity import inspect_capacity


def test_plan_preserves_each_span_once_without_mutation():
    doc = parse_text("第一章 初见\n\n甲说：你好。\n\n第二章 再见\n\n乙说：再见。")
    before = doc.model_dump()
    report = inspect_capacity(doc, batch_chars=12)
    assert [sid for b in report["batches"] for sid in b["span_ids"]] == [s.id for s in doc.spans]
    assert "RUNTIME_SINGLE_CHAPTER_ONLY" in report["current_runtime_blockers"]
    assert all(b["chars"] <= 12 for b in report["batches"])
    assert doc.model_dump() == before
    assert report["provider_calls"] == 0


def test_long_paragraph_not_silently_truncated_or_split():
    doc = parse_text("长" * 30)
    report = inspect_capacity(doc, batch_chars=10, upload_hanzi=20)
    assert report["oversized_span_ids"] == [doc.spans[0].id]
    assert report["batches"][0]["chars"] == 30
    assert report["current_runtime_blockers"] == ["UPLOAD_HANZI_LIMIT"]
    assert report["planning_requires_review"]


def test_non_hanzi_counts_toward_batch_budget():
    report = inspect_capacity(parse_text("abcde\n\nfghij"), batch_chars=10)
    assert report["hanzi"] == 0
    assert len(report["batches"]) == 2  # Paragraph separator counts too.


@pytest.mark.parametrize("budget", [0, -1, True, 1.5, float("nan"), "6000"])
def test_reject_invalid_budget(budget):
    with pytest.raises(ValueError):
        inspect_capacity(parse_text("文字"), batch_chars=budget)

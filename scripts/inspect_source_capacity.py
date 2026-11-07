"""Offline capacity planning; batches are NOT semantic scenes or runtime approval."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.infra.parsing import NormalizedDocument, count_hanzi, parse_file


def inspect_capacity(doc: NormalizedDocument, *, batch_chars: int = 6000,
                     upload_hanzi: int = 12000) -> dict:
    if any(type(value) is not int or value <= 0 for value in (batch_chars, upload_hanzi)):
        raise ValueError("Budgets must be positive")
    batches: list[dict] = []
    oversized = []
    for span in doc.spans:
        size = len(span.normalized_text)
        if size > batch_chars:
            oversized.append(span.id)
        if (not batches or batches[-1]["chapter_index"] != span.chapter_index
                or batches[-1]["chars"] + 2 + size > batch_chars):
            batches.append({"chapter_index": span.chapter_index, "span_ids": [], "chars": 0})
        batch = batches[-1]
        batch["chars"] += size + (2 if batch["span_ids"] else 0)
        batch["span_ids"].append(span.id)
    chapters = len({s.chapter_index for s in doc.spans})
    hanzi = count_hanzi(doc.text)
    blockers = []
    if not doc.spans:
        blockers.append("EMPTY_SOURCE")
    if hanzi > upload_hanzi:
        blockers.append("UPLOAD_HANZI_LIMIT")
    if chapters > 1:
        blockers.append("RUNTIME_SINGLE_CHAPTER_ONLY")
    chapter_sizes = [len("\n\n".join(s.normalized_text for s in doc.spans if s.chapter_index == index))
                     for index in sorted({s.chapter_index for s in doc.spans})]
    return {
        "schema_version": "capacity-plan-0.1",
        "source_hash": doc.source_hash,
        "chars": len(doc.text), "hanzi": hanzi, "chapters": chapters,
        "upload_hanzi_budget": upload_hanzi, "batch_char_budget": batch_chars,
        "current_runtime_blockers": blockers,
        "current_runtime_scope": "production upload/analyze only; not the opt-in chapter experiment",
        "experimental_chapter_chars": chapter_sizes,
        "experimental_default_chapter_budget": 6000,
        "experimental_default_chapter_budget_exceeded": any(size > 6000 for size in chapter_sizes),
        "batches": batches, "oversized_span_ids": oversized,
        "planning_requires_review": bool(oversized),
        "provider_calls": 0,
        "scope": "Paragraph-preserving planning only. Character count is not token count. "
                 "Batches are not scenes and are not executable chapter splits. The separate "
                 "chapter experiment has bounded context and explicit identity reconciliation, "
                 "but does not split oversized chapters. An empty blocker list does not certify model capacity.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--batch-chars", type=int, default=6000)
    parser.add_argument("--upload-hanzi", type=int, default=12000,
                        help="Planning baseline; override to match deployed MAX_SOURCE_HANZI")
    args = parser.parse_args()
    doc = parse_file(args.source.read_bytes(), filename=args.source.name)
    print(json.dumps(inspect_capacity(doc, batch_chars=args.batch_chars,
                                     upload_hanzi=args.upload_hanzi), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Exact 200,000-character synthetic boundary fixture; offline by default.

Repeated inventory prose is deliberately not a representative literary novel.
No live model or implicit acceptance is performed by this script.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.api.chapter_experiment import ImportText, Initialize
from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.state import AgentState
from packages.infra.parsing import parse_text
from packages.storage.chapter_checkpoints import ChapterCheckpointStore

PROJECT = "capacity-200k"
RUN = "run:capacity-200k:20261115"
CHARACTERS = 200000


def padding(size: int) -> str:
    """Fill a synthetic fixture with whole sentences, never cut input text."""
    for fives in range(4):
        if size >= fives * 5 and (size - fives * 5) % 4 == 0:
            return "灯仍亮着。" * fives + "门关着。" * ((size - fives * 5) // 4)
    raise ValueError("FIXTURE_PADDING_TOO_SMALL")


def source_text() -> str:
    chapters = []
    for chapter in range(1, 41):
        paragraphs = [f"第{chapter}章 第{chapter}号登记室"]
        for index in range(10):
            text = (f"白天，苏晚在第{chapter}号登记室核对第{index + 1}项登记。"
                    f"登记编号为{chapter:02d}-{index + 1:02d}。文件袋一直封好，苏晚没有拆开文件袋。")
            if index == 0:
                text += '苏晚说：“我记住了。”'
            text += padding(480 - len(text))
            paragraphs.append(text)
        target = 4998 + (2 if chapter == 40 else 0)
        paragraphs[-1] += padding(target - len("\n\n".join(paragraphs)))
        chapters.append("\n\n".join(paragraphs))
    result = "\n\n".join(chapters)
    if len(result) != CHARACTERS:
        raise ValueError("FIXTURE_LENGTH_MISMATCH")
    return result


def fresh_session():
    source = source_text()
    body = ImportText(request_id="import", text=source, split_long_chapters=True)
    doc = parse_text(body.text, filename="chapter-experiment.txt")
    Initialize(request_id="import", source_artifact_id=f"experimental-source:{doc.source_hash}",
               spans=doc.spans, split_long_chapters=True)
    return ChapterAnalysisSession(doc.spans, state=AgentState(project_id=PROJECT, run_id=RUN,
        source_artifact_id=f"experimental-source:{doc.source_hash}"), split_long_chapters=True)


def manifest() -> dict:
    source = source_text()
    session = fresh_session()
    snapshot = session.snapshot()
    return {
        "version": "capacity-200k-v1", "source_characters": len(source),
        "source_utf8_bytes": len(source.encode()),
        "source_text_sha256": hashlib.sha256(source.encode()).hexdigest(),
        "source_sha256": snapshot["source_sha256"],
        "chapter_count": snapshot["chapter_count"],
        "source_spans": len(session.checkpoint()["payload"]["spans"]),
        "analysis_units": snapshot["analysis_units"],
        "independent_samples": 1, "fixture": "synthetic repetitive inventory; not natural fiction",
        "planned_checks": ["exact import boundary", "lossless SQLite reopen",
            "explicit review gates", "failure blocks candidate", "remaining-scene resume"],
        "live_budget_cny": 10, "live_model_calls": 0,
        "real_generation_verified": False, "semantic_quality_verified": False,
        "stop_conditions": ["source or implementation drift", "budget exhaustion",
            "provider failure or truncation", "content oracle mismatch", "unresolved review"],
    }


def prepare(directory: Path) -> dict:
    report = manifest()
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    (directory / "source.txt").write_text(source_text(), encoding="utf-8")
    (directory / "manifest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    session = fresh_session()
    store = ChapterCheckpointStore(directory / "chapters.sqlite")
    store.save(session, expected_revision=0, request_id="import")
    restored, revision = ChapterCheckpointStore(store.path).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=report["source_sha256"])
    if revision != 1 or restored.checkpoint() != session.checkpoint():
        raise ValueError("EXACT_READBACK_FAILED")
    result = {"status": "OFFLINE_IMPORT_READBACK_PASS_NOT_REAL_GENERATION",
              "source_characters": len(source_text()), "chapters": report["chapter_count"],
              "units": len(report["analysis_units"]["units"]), "model_calls": 0,
              "checkpoint_revision": revision, "source_sha256": report["source_sha256"]}
    (directory / "offline-result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(prepare(args.output_dir) if args.output_dir else manifest(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

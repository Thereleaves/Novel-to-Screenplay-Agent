"""Deterministic capacity fixtures and offline import/readback; no model calls.

Numbered inventory records deliberately repeat a template with distinct anchors.
This measures plumbing and budgets, not literary difficulty or semantic quality.
"""
from __future__ import annotations

import argparse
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
from scripts.inspect_source_capacity import inspect_capacity

TIERS = {"small": (2, 1500), "medium": (6, 2100), "large": (12, 2600)}


def source_for(tier: str) -> str:
    chapters, target = TIERS[tier]
    sections = []
    for chapter in range(1, chapters + 1):
        paragraphs = [f"第{chapter}章 第{chapter}号档案室",
            f"白天，林澈和苏晚进入第{chapter}号档案室。桌上放着封好的红色文件袋，两人没有拆开它。",
            f"林澈对苏晚说：“今天只核对第{chapter}号档案室的登记，不拆文件袋。”",
            "苏晚回答：“我记住了，核对完再登记。”"]
        record = 1
        # Every paragraph is unique; never clip a source paragraph to hit a size.
        while len("\n\n".join(paragraphs)) < target:
            paragraphs.append(f"苏晚核对第{chapter}室第{record}项登记：档案柜标签为{chapter}-{record}，"
                f"记录册上对应的编号也是{chapter}-{record}。林澈把这一项记为已核对。"
                "他们只看登记册和柜门标签，没有打开档案柜，也没有移动桌上的文件袋。")
            record += 1
        paragraphs.extend([f"苏晚对林澈说：“第{chapter}号档案室登记核对完了。”",
                           "林澈回答：“好，文件袋仍然不要拆。”",
                           "两人合上登记册，文件袋依旧封好放在桌上。"])
        sections.append("\n\n".join(paragraphs))
    return "\n\n".join(sections)


def inspect_tier(tier: str) -> dict:
    source = source_for(tier)
    body = ImportText(request_id="import", text=source)
    doc = parse_text(body.text, filename=f"capacity-{tier}.txt")
    Initialize(request_id="import", source_artifact_id=f"source:{doc.source_hash}", spans=doc.spans)
    run = ChapterAnalysisSession(doc.spans, state=AgentState(project_id=f"capacity-{tier}",
        run_id=f"run:capacity-{tier}", source_artifact_id=f"source:{doc.source_hash}"))
    report = inspect_capacity(doc)
    report.update(tier=tier, generated_source_chars=len(source), source_span_count=len(doc.spans),
        experiment_validation="PASS", source_sha256=run.snapshot()["source_sha256"],
        model_capacity_verified=False, semantic_quality_verified=False)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, help="Explicit fresh directory for sources and SQLite readback")
    args = parser.parse_args()
    reports = [inspect_tier(tier) for tier in TIERS]
    if args.output_dir is not None:
        args.output_dir.mkdir(mode=0o700, parents=True, exist_ok=False)
        for report in reports:
            tier = report["tier"]
            source = source_for(tier)
            (args.output_dir / f"{tier}.txt").write_text(source, "utf-8")
            doc = parse_text(source, filename=f"capacity-{tier}.txt")
            run = ChapterAnalysisSession(doc.spans, state=AgentState(project_id=f"capacity-{tier}",
                run_id=f"run:capacity-{tier}", source_artifact_id=f"source:{doc.source_hash}"))
            store = ChapterCheckpointStore(args.output_dir / f"{tier}.sqlite")
            store.save(run, expected_revision=0, request_id="import")
            restored, revision = ChapterCheckpointStore(store.path).load(project_id=f"capacity-{tier}",
                run_id=f"run:capacity-{tier}", expected_source_sha256=report["source_sha256"])
            if revision != 1 or restored.checkpoint() != run.checkpoint():
                raise ValueError("LOSSLESS_READBACK_FAILED")
            report["sqlite_exact_readback"] = True
        (args.output_dir / "report.json").write_text(json.dumps(reports, ensure_ascii=False, indent=2), "utf-8")
    print(json.dumps([{k: v for k, v in report.items() if k not in {"batches"}} for report in reports],
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

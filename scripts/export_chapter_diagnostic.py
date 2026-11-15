"""Verify saved single-candidate evidence against current storage, export read-only.

Default validates only. Export requires a fresh private directory. No model calls.
"""
from __future__ import annotations

import argparse
import json
import sys
from html import escape
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent import dialogue_obligation_definitions as prompts
from packages.agent import dialogue_obligations as base
from packages.agent.chapter_obligation_diagnostic import verify_saved_diagnostic
from packages.agent.human_dialogue_review import digest
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.diagnose_chapter_obligations import write_private
from scripts.export_dialogue_review import LABELS, sha

ROOT = Path(__file__).resolve().parents[1]


def load_view(public_path, database, *, root=ROOT):
    root, public_path = root.resolve(), public_path.resolve()
    if public_path.parent != root / "notes/reviews":
        raise ValueError("LOCAL_REVIEW_REPORT_REQUIRED")
    public_bytes = public_path.read_bytes()
    public = json.loads(public_bytes)
    directory = (root / public["private_evidence"]).resolve()
    if directory.parent != root / "data/real_acceptance":
        raise ValueError("PRIVATE_EVIDENCE_REQUIRED")
    hashes = public["artifacts_sha256"]
    required = {"manifest.json", "result.json", "budget.sqlite", "raw-source.json", "raw-candidate.json"}
    if set(hashes) != required or {p.name for p in directory.iterdir()} != required:
        raise ValueError("EVIDENCE_INVENTORY_MISMATCH")
    snapshot = {}
    for name, checksum in hashes.items():
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("UNSAFE_EVIDENCE_FILE")
        snapshot[name] = path.read_bytes()
        if sha(snapshot[name]) != checksum:
            raise ValueError("FROZEN_EVIDENCE_CHANGED")
    plan, result = (json.loads(snapshot[n]) for n in ("manifest.json", "result.json"))
    if (plan["kind"] != "SINGLE_SCENE_OBLIGATION_RUN_V1" or result["manifest_sha256"] != digest(plan)
            or result["status"] != "DIAGNOSTIC_SAVED_NOT_ACCEPTED"
            or result["published"] is not False or result["applied"] is not False
            or result["automatic_publication_allowed"] is not False):
        raise ValueError("COMPLETE_READ_ONLY_DIAGNOSTIC_REQUIRED")
    if result["artifacts_sha256"] != {n: h for n, h in hashes.items() if n != "result.json"}:
        raise ValueError("RESULT_ARTIFACT_BINDING_MISMATCH")
    for name, checksum in plan["implementation_sha256"].items():
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT.resolve()) or sha(path.read_bytes()) != checksum:
            raise ValueError("FROZEN_IMPLEMENTATION_CHANGED")
    inputs, report = plan["inputs"], result["report"]
    binding = inputs["binding"]
    store = ChapterCheckpointStore(database, read_only=True)

    def loader():
        return store.load(project_id=binding["project_id"], run_id=binding["run_id"],
                          expected_source_sha256=binding["source_sha256"])

    verified = verify_saved_diagnostic(loader, inputs, report)["report"]
    if verified["screenplay_scene_id"] != plan["scene_id"] or plan["prompt_version"] != prompts.PROMPT_VERSION:
        raise ValueError("SCENE_OR_PROMPT_MISMATCH")
    row = next(r for r in inputs["scenes"] if r["screenplay_scene_id"] == plan["scene_id"])
    request = row["input"]
    messages = [prompts.messages_for_source(request), prompts.messages_for_candidate(request)]
    if plan["message_sha256"] != [digest(m) for m in messages]:
        raise ValueError("REQUEST_CONTEXT_MISMATCH")
    for phase, key, context in zip(("SOURCE", "CANDIDATE"), ("requirements", "observations"), messages, strict=True):
        raw = json.loads(snapshot[f"raw-{phase.lower()}.json"])
        if raw != {"phase": phase, "input_sha256": row["input_sha256"],
                   "messages_sha256": digest(context), "response": report[key]["wire_response"]}:
            raise ValueError("RAW_RESPONSE_REPORT_MISMATCH")
    if public_path.read_bytes() != public_bytes or any((directory / n).read_bytes() != b for n, b in snapshot.items()):
        raise ValueError("EVIDENCE_CHANGED_DURING_READ")
    return {"kind": "OFFLINE_SINGLE_CANDIDATE_DIAGNOSTIC_REVIEW", "read_only": True, "model_calls": 0,
        "decision": "KEEP_ORIGINAL", "applied": False, "published": False,
        "semantic_fidelity_certified": False, "quality_improvement_established": False,
        "provenance": {"report": str(public_path.relative_to(root)), "report_sha256": sha(public_bytes),
                       "result_sha256": sha(snapshot["result.json"]), "binding": binding},
        "source": base.source_payload(request),
        "candidate": {"identity": {"run_id": request["run_id"], "artifact_id": request["artifact_id"],
            "scene_id": row["screenplay_scene_id"], "source_scene_id": row["source_scene_id"]},
            "payload": base.candidate_payload(request), "original_line_identity": request["lines"]},
        "diagnostic": verified}


def render_html(view):
    def code(value):
        return "<pre>" + escape(json.dumps(value, ensure_ascii=False, indent=2)) + "</pre>"

    report = view["diagnostic"]
    parts = ["<!doctype html><html lang='zh-CN'><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width,initial-scale=1'>",
        "<meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'\">",
        "<title>单候选台词诊断</title><style>body{max-width:1000px;margin:2rem auto;padding:1rem;font:16px/1.7 system-ui;overflow-wrap:anywhere}pre{white-space:pre-wrap;background:#f2f4f7;padding:1rem}aside{background:#fff1ca;padding:1rem}</style>",
        "<h1>单候选台词诊断</h1><aside>离线保存结果，不是原稿/改稿比较。仅覆盖受托传话与叙事性重复，不认证完整保真或台词质量。只读，不批准、不应用、不发布。</aside>",
        "<h2>" + escape(LABELS[report["outcome"]["status"]]) + "</h2>",
        "<p>实际调用提示词：" + escape(report["prompt_version"]) + "。原始记录中的旧版号标识校验结构，不代表实际调用旧提示词。</p>",
        "<p>导出时已对当前数据库重建绑定；文件不提供独立真实性认证，也不能保证之后版本未变化。含私有原文与台词，请仅授权共享。</p>",
        "<h2>已保存候选台词</h2>"]
    for line in view["candidate"]["payload"]["lines"]:
        parts.append("<p>" + escape(f'{line["line_id"]} · {line["speaker"]}：{line["text"]}') + "</p>")
    bank = {s["id"]: s["text"] for s in view["source"]["source_bank"]["segments"]}
    parts.append("<h2>原文要求（模型提取）</h2>")
    for row in report["requirements"]["wire_response"]["requirements"]:
        parts += ["<h3>" + escape(LABELS[row["check"]] + " · " + LABELS[row["requirement"]]) + "</h3>",
                  "<p>" + escape(row["claim"]) + "</p><p>理由：" + escape(row["reason"]) + "</p>"]
        for sid in row["source_evidence_ids"]:
            parts.append("<blockquote>" + escape(sid + "：" + bank[sid]) + "</blockquote>")
    parts.append("<h2>候选观察与精确引文（模型提取）</h2>")
    for row in report["observations"]["wire_response"]["observations"]:
        parts += ["<h3>" + escape(LABELS[row["check"]] + " · " + LABELS[row["observation"]]) + "</h3>",
                  "<p>" + escape(row["claim"]) + "</p><p>理由：" + escape(row["reason"]) + "</p>"]
        for quote in row["evidence"]:
            parts.append("<blockquote>" + escape(f'{quote["line_id"]} · 出现序号 {quote["occurrence"]}（从0起）：{quote["quote"]}') + "</blockquote>")
    parts += ["<details><summary>原始诊断、程序定位及状态矩阵</summary>", code(report), "</details>"]
    parts += ["<details><summary>完整原文、规则与范围</summary>", code(view["source"]), "</details>",
              "<details><summary>来源绑定及两种场景 ID</summary>", code(view["provenance"]), code(view["candidate"]["identity"]), "</details></html>"]
    return "".join(parts)


def export(view, directory, *, root=ROOT):
    directory = directory.resolve()
    if directory.parent != (root / "data/real_acceptance").resolve():
        raise ValueError("FRESH_PRIVATE_OUTPUT_REQUIRED")
    html = render_html(view)
    directory.mkdir(mode=0o700, exist_ok=False)
    write_private(directory / "review.json", view)
    # Reuse exclusive private creation; HTML is written as text, not JSON.
    import os
    with os.fdopen(os.open(directory / "review.html", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        f.write(html)
    write_private(directory / "receipt.json", {"kind": view["kind"], "model_calls": 0,
        "files_sha256": {n: sha((directory / n).read_bytes()) for n in ("review.json", "review.html")}})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--export-dir", type=Path)
    args = parser.parse_args()
    try:
        view = load_view(args.report, args.database)
        if args.export_dir:
            export(view, args.export_dir)
    except (ValueError, KeyError, TypeError, OSError):
        parser.exit(2, "SINGLE_DIAGNOSTIC_EXPORT_REJECTED\n")
    print(json.dumps({"status": "EXPORTED_READ_ONLY" if args.export_dir else "VERIFIED_NO_WRITE", "model_calls": 0}))


if __name__ == "__main__":
    main()

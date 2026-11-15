"""Export an offline, read-only review of saved obligation diagnostics.

No provider is instantiated, database opened, server started or result applied.
Only --export-dir writes a fresh private folder; default validates without writes.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import sys
from html import escape
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent import dialogue_obligations as base
from packages.agent.human_dialogue_review import digest

ROOT = Path(__file__).resolve().parents[1]
VERIFIERS = {
    "isolated-quote-obligation-pilot-1": "scripts.check_dialogue_quotes",
    "isolated-definition-obligation-pilot-1": "scripts.check_dialogue_definitions",
    "isolated-boundary-obligation-pilot-1": "scripts.check_dialogue_boundaries",
    "isolated-newtext-obligation-pilot-1": "scripts.check_dialogue_newtext",
}
LABELS = {
    "delegated_message": "受托传话", "narrative_repetition": "叙事性重复",
    "BLOCKED": "阻挡（模型诊断，仍需复核）", "REVIEW_REQUIRED_NOT_ACCEPTED": "待复核，未批准",
    "NOT_EVALUATED": "未完成比较，不能判通过", "SOURCE": "原文要求",
    "original": "原稿", "proposed": "改稿",
    "REQUIRED": "必须保留 · REQUIRED", "NOT_REQUIRED": "无此项义务 · NOT_REQUIRED",
    "UNCERTAIN": "不确定 · UNCERTAIN", "DELEGATION_EXPRESSED": "明确受托 · DELEGATION_EXPRESSED",
    "REPORT_ONLY": "仅转述 · REPORT_ONLY", "DELEGATION_DENIED": "否定受托 · DELEGATION_DENIED",
    "NOT_OBSERVED": "未观察到 · NOT_OBSERVED", "REPEATED_UTTERANCE": "重复表达 · REPEATED_UTTERANCE",
    "SINGLE_UTTERANCE": "单次表达 · SINGLE_UTTERANCE",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_view(report_path: Path, *, root: Path = ROOT):
    root = root.resolve()
    report_path = report_path.resolve()
    if report_path.parent != root / "notes/reviews":
        raise ValueError("LOCAL_REVIEW_REPORT_REQUIRED")
    public_bytes = report_path.read_bytes()
    public = json.loads(public_bytes)
    directory = (root / public["private_evidence"]["directory"]).resolve()
    if directory.parent != root / "data/real_acceptance":
        raise ValueError("ISOLATED_EVIDENCE_REQUIRED")
    expected = public["artifacts_sha256"]
    if not {"manifest.json", "result.json"} <= set(expected):
        raise ValueError("MISSING_FROZEN_ARTIFACTS")
    if set(expected) != {p.name for p in directory.iterdir()}:
        raise ValueError("EVIDENCE_INVENTORY_CHANGED")
    snapshot = {}
    for name, checksum in expected.items():
        path = directory / name
        if Path(name).name != name or path.is_symlink() or not path.is_file():
            raise ValueError("UNSAFE_EVIDENCE_PATH")
        raw = path.read_bytes()
        if sha(raw) != checksum:
            raise ValueError("FROZEN_EVIDENCE_CHANGED")
        snapshot[name] = raw
    manifest, result = (json.loads(snapshot[name]) for name in ("manifest.json", "result.json"))
    module_name = VERIFIERS.get(manifest["protocol"])
    if module_name is None:
        raise ValueError("UNSUPPORTED_DIAGNOSTIC_PROTOCOL")
    for name, checksum in manifest["implementation_sha256"].items():
        implementation = (ROOT / name).resolve()
        if not implementation.is_relative_to(ROOT.resolve()) or sha(implementation.read_bytes()) != checksum:
            raise ValueError("FROZEN_VERIFIER_IMPLEMENTATION_CHANGED")
    verifier = importlib.import_module(module_name)
    verified = verifier.verify_saved(directory)
    # Build exclusively from the frozen snapshot, and reject concurrent changes.
    if report_path.read_bytes() != public_bytes or any(
            (directory / name).read_bytes() != raw for name, raw in snapshot.items()):
        raise ValueError("EVIDENCE_CHANGED_DURING_READ")
    if result["summary"] != verified["summary"]:
        raise ValueError("SUMMARY_BINDING_MISMATCH")
    groups = {}
    for row in result["results"]:
        groups.setdefault(row["task"]["case_id"], {})[row["task"]["phase"]] = row["report"]
    comparisons = {c["case_id"]: c["comparison"] for c in verified["summary"]["cases"]}
    cases = []
    for pair in manifest["pairs"]:
        phases = groups.get(pair["case_id"], {})
        cases.append({"case_id": pair["case_id"], "pair_sha256": digest([pair["original"], pair["proposed"]]),
            "source": base.source_payload(pair["original"]),
            "candidates": {phase: {"payload": base.candidate_payload(pair[phase]),
                "identity": {key: pair[phase][key] for key in ("run_id", "artifact_id", "scene_id")},
                "input_sha256": digest(pair[phase])} for phase in ("original", "proposed")},
            "accepted_extractions": phases, "comparison": comparisons.get(pair["case_id"]),
            "missing_phases": [phase for phase in ("SOURCE", "original", "proposed") if phase not in phases]})
    return {"kind": "OFFLINE_READ_ONLY_DIALOGUE_REVIEW", "read_only": True, "model_calls": 0,
        "decision": "KEEP_ORIGINAL", "applied": False, "published": False,
        "semantic_fidelity_certified": False, "quality_improvement_established": False,
        "provenance": {"report": str(report_path.relative_to(root)), "report_sha256": sha(public_bytes),
            "manifest_sha256": sha(snapshot["manifest.json"]), "result_sha256": sha(snapshot["result.json"]),
            "source_status": result["status"], "prompt_version": manifest["design"]["prompt_version"],
            "judge_relationship": manifest["judge"]["relationship"],
            "complete": verified["summary"]["complete"]}, "cases": cases}


def render_html(view):
    def text(value):
        return escape(str(value), quote=True)

    def code(value):
        return "<pre>" + text(json.dumps(value, ensure_ascii=False, indent=2)) + "</pre>"

    chunks = ["<!doctype html><html lang='zh-CN'><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width,initial-scale=1'>",
        ("<meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; style-src 'unsafe-inline'; "
        "base-uri 'none'; form-action 'none'\">"),
        ("<title>台词候选只读复核</title><style>body{max-width:1100px;margin:2rem auto;padding:0 1rem;"
        "font:16px/1.7 system-ui;color:#192331;background:#f7f8fa;overflow-wrap:anywhere}section{background:white;padding:1rem;"
        "margin:1rem 0;border:1px solid #ccd3dc}pre{white-space:pre-wrap;overflow-wrap:anywhere;"
        "background:#f1f3f6;padding:.8rem}blockquote{border-left:3px solid #607c9b;padding-left:1rem}"
        ".warning{padding:1rem;background:#fff1ca}summary{cursor:pointer}h2,h3{line-height:1.4}</style><body>"),
        ("<h1>台词候选只读复核</h1><p class='warning'>离线保存结果，不是现场生成。"
        "仅检查受托传话与叙事性重复；不是完整台词质量评分。引用有效不代表模型推断正确。"
        "阻挡是待核查的模型诊断，待复核也不等于通过。始终保留原稿，不批准、不应用、不发布。</p>"),
        ("<p>模型调用：0（本次读回）。原文与候选在模型调用时相互隔离；此页面仅为人工查看并排汇总。"
        "资料包含原文与台词，请仅在授权范围内共享。L/P 编号仅在各候选内有效。</p>"),
        "<details><summary>运行版本与来源绑定</summary>", code(view["provenance"]), "</details>"]
    for case in view["cases"]:
        chunks += ["<section><h2>" + text(case["case_id"]) + "</h2>",
            "<details><summary>完整原文片段、编号、范围与改编规则</summary>", code(case["source"]), "</details>"]
        if case["missing_phases"]:
            chunks.append("<p class='warning'>未完成比较；缺少有效提取：" + text(", ".join(case["missing_phases"])) +
                          "。失败的原始响应不冒充有效观察。</p>")
        source = case["accepted_extractions"].get("SOURCE")
        bank = {s["id"]: s["text"] for s in case["source"]["source_bank"]["segments"]}
        if source:
            chunks.append("<h3>原文要求（模型提取）</h3>")
            for row in source["wire_response"]["requirements"]:
                chunks += ["<h4>" + text(LABELS.get(row["check"], row["check"])) + " · " + text(LABELS.get(row["requirement"], row["requirement"])) + "</h4>",
                    "<p>" + text(row["claim"]) + "</p><p>理由：" + text(row["reason"]) + "</p>"]
                for sid in row["source_evidence_ids"]:
                    chunks.append("<blockquote>" + text(sid) + "：" + text(bank[sid]) + "</blockquote>")
        for phase in ("original", "proposed"):
            compared = case["comparison"]
            outcome = compared["outcomes"][phase] if compared else {"status": "NOT_EVALUATED"}
            chunks += ["<h3>" + LABELS[phase] + " · " + text(LABELS.get(outcome["status"], outcome["status"])) + "</h3>",
                       code(case["candidates"][phase]["payload"])]
            report = case["accepted_extractions"].get(phase)
            if report:
                located = report["located_observations"]["wire_response"]["observations"]
                for row, positions in zip(report["wire_response"]["observations"], located, strict=True):
                    chunks += ["<h4>" + text(LABELS.get(row["check"], row["check"])) + " · " + text(LABELS.get(row["observation"], row["observation"])) + "</h4>",
                        "<p>" + text(row["claim"]) + "</p><p>理由：" + text(row["reason"]) + "</p>",
                        "<details><summary>精确引文、出现序号及程序定位（Unicode 左闭右开）</summary>",
                        code({"quotes": row["evidence"], "positions": positions["evidence"]}), "</details>"]
            chunks += ["<details><summary>比较状态与输入身份（未执行自动批准）</summary>",
                code({"outcome": outcome, "identity": case["candidates"][phase]["identity"],
                      "input_sha256": case["candidates"][phase]["input_sha256"], "pair_sha256": case["pair_sha256"]}),
                "</details>"]
        chunks.append("</section>")
    return "".join(chunks) + "</body></html>"


def export(view, directory: Path, *, root: Path = ROOT):
    directory = directory.resolve()
    if directory.parent != (root / "data/real_acceptance").resolve():
        raise ValueError("FRESH_PRIVATE_EXPORT_DIRECTORY_REQUIRED")
    html = render_html(view)
    payloads = {"review.html": html, "review.json": json.dumps(view, ensure_ascii=False, indent=2) + "\n"}
    receipt = {"kind": view["kind"], "source": view["provenance"], "model_calls": 0,
               "published": False, "applied": False,
               "files_sha256": {name: sha(value.encode()) for name, value in payloads.items()}}
    payloads["receipt.json"] = json.dumps(receipt, ensure_ascii=False, indent=2) + "\n"
    directory.mkdir(mode=0o700, exist_ok=False)
    for name, value in payloads.items():
        with os.fdopen(os.open(directory / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as handle:
            handle.write(value)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=ROOT / "notes/reviews/A_DIALOGUE_NEWTEXT_LIVE_RESULT_2026-11-14.json")
    parser.add_argument("--export-dir", type=Path)
    args = parser.parse_args()
    try:
        view = load_view(args.report)
        if args.export_dir:
            export(view, args.export_dir)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(2, f"REVIEW_REJECTED: {type(exc).__name__}; check local report and frozen evidence.\n")
    print(json.dumps({"status": "EXPORTED_READ_ONLY" if args.export_dir else "VERIFIED_NO_WRITE",
        "cases": len(view["cases"]), "complete": view["provenance"]["complete"], "model_calls": 0,
        "writes": bool(args.export_dir), "published": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

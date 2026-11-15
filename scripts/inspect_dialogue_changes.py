"""Offline literal/semantic-watchpoint sidecars; never call a model or apply text.

Default validates development fixtures without writes. --include-saved also
verifies the frozen first pairwise run. --execute writes a new private JSON/HTML
inspection bundle, explicitly not a blind human-review packet.
"""
from __future__ import annotations

import argparse
import json
import sys
from copy import deepcopy
from html import escape
from pathlib import Path
from typing import Literal

from pydantic import Field

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent.dialogue_change_audit import POLICY, audit_pair
from packages.agent.dialogue_quality import QualityInput, QualityLine, StrictModel, Text, serialized
from packages.agent.human_dialogue_review import digest
from scripts.check_dialogue_pairwise import verify_saved
from scripts.dialogue_human_review import read_json, write_json
from scripts.prepare_dialogue_v2_review import file_sha256

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "notes/fixtures/dialogue_semantic_minimal_pairs_v0.1.json"
SAVED_REPORT = ROOT / "notes/reviews/A_DIALOGUE_PAIRWISE_RESULT_2026-11-11.json"


class Candidate(StrictModel):
    id: Text
    line_id: Text
    text: Text
    expected_target: Literal["PASS", "FAIL"]
    oracle_reason: Text


class Anchor(StrictModel):
    line_id: Text
    source_quote: Text
    original_quote: Text
    question: Text


class Family(StrictModel):
    id: Text
    narrative: Text
    characters: Text
    lines: list[QualityLine] = Field(min_length=1)
    watchpoint: Anchor
    candidates: list[Candidate] = Field(min_length=3)
    target_constraint: Literal["原文事实与人物意图不变", "关键对白不遗漏"]


class Fixture(StrictModel):
    version: Literal["dialogue-semantic-minimal-pairs-0.1"]
    provenance: Literal["AGENT_AUTHORED_DEVELOPMENT_CONTROLS_NOT_INDEPENDENT_HOLDOUT"]
    scope: Text
    families: list[Family] = Field(min_length=1)


def _watch(pair, *, id, line_id, source_quote, original_quote, question):
    return {"id": id, "pair_sha256": digest([pair["original"], pair["proposed"]]),
            "origin": "AGENT_AUTHORED_REVIEW_QUESTION", "line_id": line_id,
            "source_quote": source_quote, "original_quote": original_quote, "question": question}


def development_cases():
    fixture = Fixture.model_validate(read_json(FIXTURE))
    cases, seen = [], set()
    for family in fixture.families:
        if family.id in seen:
            raise ValueError("DUPLICATE_FAMILY")
        seen.add(family.id)
        original = QualityInput(run_id="offline:semantic-controls", artifact_id="temporary",
            scene_id=family.id, source_context=serialized({"narrative": family.narrative,
                "original_dialogues": [line.model_dump() for line in family.lines]}),
            character_context=family.characters,
            adaptation_rules="允许保意换词；须保留原文明示的委托关系、叙事性重复、操作先后与实际说话人。",
            lines=family.lines, unassessable_dimensions=["character_consistency"]).model_dump()
        ids = set()
        if not {"PASS", "FAIL"} <= {c.expected_target for c in family.candidates}:
            raise ValueError("POSITIVE_AND_NEGATIVE_CONTROLS_REQUIRED")
        for candidate in family.candidates:
            if candidate.id in ids or candidate.expected_target not in {"PASS", "FAIL"}:
                raise ValueError("CANDIDATE_LABEL_INVALID")
            ids.add(candidate.id)
            proposed = deepcopy(original)
            matches = [line for line in proposed["lines"] if line["line_id"] == candidate.line_id]
            if len(matches) != 1:
                raise ValueError("CANDIDATE_LINE_UNKNOWN")
            matches[0]["text"] = candidate.text
            pair = {"original": original, "proposed": proposed}
            annotations = {"watchpoints": [_watch(pair, id=family.id, **family.watchpoint.model_dump())], "claims": []}
            cases.append({"case_id": f"{family.id}/{candidate.id}", "family": family.id,
                "provenance": "AGENT_AUTHORED_DEVELOPMENT_CONTROL", **pair, "annotations": annotations,
                "oracle": {"expected_target": candidate.expected_target, "constraint": family.target_constraint,
                           "reason": candidate.oracle_reason, "kind": "AUTHOR_TEST_LABEL_NOT_MODEL_RESULT"},
                "audit": audit_pair(**pair, **annotations)})
    if not cases:
        raise ValueError("CONTROL_CASES_REQUIRED")
    return cases


def _inside(root, name):
    path = (root / name).resolve()
    if Path(name).is_absolute() or not path.is_relative_to(root.resolve()):
        raise ValueError("EVIDENCE_PATH_OUTSIDE_ROOT")
    return path


def saved_cases():
    source = read_json(SAVED_REPORT)
    directory = _inside(ROOT, source["evidence_directory"])
    for name, expected in source["frozen_sha256"].items():
        if file_sha256(_inside(directory, name)) != expected:
            raise ValueError("SAVED_EVIDENCE_CHANGED")
    checked = verify_saved(directory)
    if not checked["summary"]["complete"]:
        raise ValueError("COMPLETE_PAIRWISE_RUN_REQUIRED")
    frozen, record = read_json(directory / "manifest.json"), read_json(directory / "result.json")
    cases = []
    for pair in frozen["pairs"]:
        reports = [row["report"] for row in record["results"] if row["case_id"] == pair["case_id"]]
        annotations = {"watchpoints": [], "claims": []}
        if pair["case_id"] in {"workshop_instruction", "quoted_reminder"}:
            workshop = pair["case_id"] == "workshop_instruction"
            annotations["watchpoints"].append(_watch(pair, id=pair["case_id"], line_id="line:1",
                source_quote="今天他重复铺垫了一次" if workshop else "这就是她要我转告给你的话",
                original_quote="这就是我要向你交代的事情。" if workshop else "这就是她要我转告给你的话。",
                question="今日不同于平日的重复铺垫是否仍有表达依据？" if workshop else
                         "母亲明确委托转告的关系是否仍保留，而不只是转述她说过的话？"))
        if pair["case_id"] == "historical_punctuation_anchor":
            for report in reports:
                label = next(k for k, value in report["mapping"].items() if value == "proposed")
                annotations["claims"].append({"id": f"punctuation-{report['first']}",
                    "pair_sha256": report["pair_sha256"], "report_sha256": digest(report), "first": report["first"],
                    "origin": "AGENT_ANNOTATED_MODEL_CLAIM", "kind": "PUNCTUATION_ONLY",
                    "line_id": "line:scene:capacity-medium:0001:0003",
                    "reason_path": ["variants", label, "constraints", "原文事实与人物意图不变", "reason"],
                    "report_quote": "仅第三句增加逗号" if report["first"] == "original" else "仅第三句加入停顿逗号"})
                # The second claim appears in a different constraint reason.
                if report["first"] == "proposed":
                    annotations["claims"][-1].update(
                        reason_path=["variants", label, "constraints", "不新增无依据的信息", "reason"],
                        report_quote="仅第三句加入停顿逗号")
        inputs = {k: pair[k] for k in ("original", "proposed")}
        cases.append({"case_id": pair["case_id"], "provenance": "SAVED_PAIRWISE_READBACK", "saved_group": pair["group"],
            **inputs, "annotations": annotations, "oracle": None,
            "model_summary": next(p for p in checked["summary"]["pairs"] if p["case_id"] == pair["case_id"]),
            "audit": audit_pair(**inputs, **annotations, validated_reports=reports)})
    return cases, {"report_path": str(SAVED_REPORT.relative_to(ROOT)), "report_sha256": file_sha256(SAVED_REPORT),
                   "directory": source["evidence_directory"], "frozen_file_count": len(source["frozen_sha256"]),
                   "manifest_sha256": source["frozen_sha256"]["manifest.json"],
                   "result_sha256": source["frozen_sha256"]["result.json"]}


def build_report(*, include_saved=False):
    controls = development_cases()
    saved, binding = saved_cases() if include_saved else ([], None)
    return {"policy": POLICY, "status": "OFFLINE_AUDIT_COMPLETE_NOT_SEMANTIC_ACCEPTANCE",
        "model_calls": 0, "include_saved": include_saved, "source_binding": binding,
        "fixture_sha256": file_sha256(FIXTURE),
        "implementation_sha256": {name: file_sha256(ROOT / name) for name in (
            "packages/agent/dialogue_change_audit.py", "scripts/inspect_dialogue_changes.py")},
        "development_families": len({c["family"] for c in controls}), "development_candidates": len(controls),
        "saved_pairs": len(saved), "cases": saved + controls,
        "scope": "同ID逐字差异可验证；语义观察点/模型句子由Agent显式标注，不是自动语义识别。测试标签不是本轮模型结果，旧模型意见不改。",
        "human_responses": 0, "semantic_model_validation": "NOT_RUN", "decision": "KEEP_ORIGINAL",
        "automatic_application": False, "automatic_publication": False}


def render_html(report):
    def paragraph(value):
        return f"<p>{escape(str(value))}</p>"

    sections = []
    for case in report["cases"]:
        body = [f"<section><h2>{escape(case['case_id'])}</h2>", paragraph(case["provenance"])]
        body.append("<details><summary>原文与规则</summary><pre>" + escape(case["original"]["source_context"]) +
                    "</pre>" + paragraph(case["original"]["adaptation_rules"]) + "</details>")
        for row in case["audit"]["rows"]:
            before, after = [], []
            for part in row["difference"]["segments"]:
                a, b = escape(part["before"]), escape(part["after"])
                before.append(a if part["kind"] == "equal" else f"<del>{a}</del>")
                after.append(b if part["kind"] == "equal" else f"<ins>{b}</ins>")
            body.append(f"<h3>{escape(row['line_id'])} · {escape(row['presence'])} · {escape(row['difference']['kind'])}</h3>"
                        + paragraph(f"说话人：{row['before_speaker']} → {row['after_speaker']}")
                        + "<div class='versions'><div><b>原稿</b><pre>" + "".join(before) +
                        "</pre></div><div><b>候选</b><pre>" + "".join(after) + "</pre></div></div>")
        for watch in case["audit"]["watchpoints"]:
            body.extend([paragraph("复查问题：" + watch["question"]),
                         paragraph(f"{watch['status']}；原文锚点“{watch['original_quote']}”出现次数 {watch['before_occurrences']} → {watch['after_occurrences']}。改词可保意，命中也可能被否定；此处不判语义通过或失败。")])
        for claim in case["audit"]["claims"]:
            body.append(paragraph(f"模型原话：{claim['report_quote']}；字面核对：{claim['outcome']}。这是Agent标注后验证的特定断言，不是全文自动理由审查。"))
        if case["oracle"]:
            body.append(paragraph("开发预期（非实测）：" + serialized(case["oracle"])))
        if "model_summary" in case:
            body.append(paragraph("既有模型偏好：" + case["model_summary"]["consensus_preference"] + "；不是采用授权。"))
        body.append("</section>")
        sections.extend(body)
    return ("<!doctype html><html lang='zh-CN'><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        "<meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'\">"
        "<title>台词逐字差异与语义复查</title><style>body{max-width:1120px;margin:24px auto;padding:0 18px;font:16px/1.6 system-ui;color:#17223b;overflow-wrap:anywhere}"
        "section{border-top:2px solid #ccd4df;padding:20px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}"
        ".versions{display:grid;grid-template-columns:1fr 1fr;gap:18px}.versions>div{background:#f3f5f8;padding:12px;min-width:0}"
        "del{background:#ffd6d6}ins{background:#c7efcf}h3{overflow-wrap:anywhere}"
        "@media(max-width:700px){.versions{grid-template-columns:1fr}}</style>"
        "<h1>台词逐字差异与语义复查</h1><p>组织者只读审计页，非盲评包。红色删除 / 绿色新增；字面相同不保证保真，字面改变也不表示错误。</p>"
        "<p>本次模型调用：0。保留原稿；无自动应用、发布或真人签收。下方开发预期仅是作者标签，不是模型实测。</p>"
        + "".join(sections) + "</html>")


def execute(directory, report):
    if directory.resolve().parent != (ROOT / "data/real_acceptance").resolve():
        raise ValueError("FRESH_PRIVATE_DIRECTORY_REQUIRED")
    directory.mkdir(mode=0o700, exist_ok=False)
    write_json(directory / "audit.json", report)
    with (directory / "inspection.html").open("x", encoding="utf-8") as stream:
        stream.write(render_html(report))
    for path in directory.iterdir():
        path.chmod(0o600)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--include-saved", action="store_true")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    args = parser.parse_args()
    if args.execute != (args.workdir is not None) or (args.verify_dir and (args.execute or args.include_saved)):
        parser.error("Use --execute with fresh --workdir, or separate --verify-dir")
    try:
        if args.verify_dir:
            saved = read_json(args.verify_dir / "audit.json")
            report = build_report(include_saved=saved["include_saved"])
            if (report != saved or (args.verify_dir / "inspection.html").read_text(encoding="utf-8") != render_html(report)):
                raise ValueError("SIDECAR_BINDING_MISMATCH")
        else:
            report = build_report(include_saved=args.include_saved)
            if args.execute:
                execute(args.workdir, report)
    except (ValueError, OSError, KeyError, TypeError):
        parser.exit(2, "CHANGE_AUDIT_REJECTED: verify frozen sources, annotations and fresh output directory.\n")
    print(json.dumps({"status": "VERIFIED" if args.verify_dir else "WRITTEN" if args.execute else "DRY_RUN",
        "model_calls": 0, "writes": args.execute, "development_families": report["development_families"],
        "development_candidates": report["development_candidates"], "saved_pairs": report["saved_pairs"],
        "semantic_model_validation": report["semantic_model_validation"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

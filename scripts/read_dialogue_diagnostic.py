"""Offline plain-text review of saved diagnostics. No Provider, edits or publication."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent.dialogue_quality import DIMENSIONS, QualityInput, QualityReport, serialized

LABELS = {"naturalness": "自然度", "character_consistency": "人物一致性", "context_fit": "情境贴合",
          "performability": "可表演性", "economy_and_rhythm": "简洁与节奏"}


def digest(value):
    return hashlib.sha256(serialized(value).encode()).hexdigest()


def render(manifest, record):
    if record.get("manifest_sha256") != digest(manifest):
        raise ValueError("MANIFEST_BINDING_MISMATCH")
    samples = {s["case"]: s for s in manifest["cases"]}
    if len(samples) != len(manifest["cases"]):
        raise ValueError("DUPLICATE_CASE")
    out = ["台词评分诊断 · 只读审阅版", "模型意见不等于语义认证；所有建议均不可自动应用。",
           "分项分数不合成总分，不用高分抵消事实、归属或遗漏问题。",
           "输入哈希用于关联记录，不是数字签名或防篡改证明。",
           f"运行状态：{record['status']}；有效报告：{len(record['results'])}/{len(samples)}",
           f"提示词：{manifest['prompt_version']}；原始失败记录保留，不算有效评分。"]
    seen = set()
    for item in record["results"]:
        name = item["case"]
        if name not in samples or name in seen:
            raise ValueError("UNBOUND_OR_DUPLICATE_REPORT")
        seen.add(name)
        sample = samples[name]
        request = QualityInput.model_validate(sample["request"])
        report = QualityReport.model_validate(item["report"])
        if (report.input_sha256 != digest(request.model_dump())
                or report.rubric_sha256 != digest(manifest["rubric"])
                or report.prompt_version != manifest["prompt_version"]
                or report.evaluation_scope != request.evaluation_scope
                or (report.run_id, report.artifact_id, report.scene_id) !=
                   (request.run_id, request.artifact_id, request.scene_id)):
            raise ValueError("REPORT_BINDING_MISMATCH")
        assessment = report.assessment
        if (set(assessment.dimensions) != DIMENSIONS or
                set(assessment.constraints) != set(manifest["rubric"]["hard_constraints"])):
            raise ValueError("ASSESSMENT_KEYS_MISMATCH")
        lines = {line.line_id: line.text for line in request.lines}
        covered = set()
        for entry in [*assessment.dimensions.values(), *assessment.constraints.values()]:
            for evidence in entry.evidence:
                if evidence.line_id not in lines or evidence.quote not in lines[evidence.line_id]:
                    raise ValueError("ASSESSMENT_QUOTATION_UNBOUND")
                covered.add(evidence.line_id)
        if covered != set(lines):
            raise ValueError("ASSESSMENT_LINE_COVERAGE_INCOMPLETE")
        problems = [key for key, value in assessment.constraints.items() if value.result != "PASS"]
        unsupported = [key for key in request.unassessable_dimensions if assessment.dimensions[key].score is not None]
        out += ["", f"样例：{name}（标签仅在评审后展示）", f"范围：{request.evaluation_scope}",
                "优先处理：" + ("、".join(problems) if problems else "本报告未标记硬约束失败；仍非人工签收"),
                "无依据评分：" + ("、".join(unsupported) if unsupported else "未发现与已声明缺证据维度冲突的分数"),
                "原文与场景依据：" + request.source_context,
                "人物依据：" + request.character_context,
                "改编约束：" + request.adaptation_rules,
                "待评台词：", *[f"  {line.line_id} / {line.speaker_id}：{line.text}" for line in request.lines],
                "硬约束（模型判断）："]
        for key, value in assessment.constraints.items():
            out.append(f"  [{value.result}] {key}：{value.reason}")
        out.append("分项评价（模型意见）：")
        for key, value in assessment.dimensions.items():
            score = "不可评估" if value.score is None else f"{value.score}/5"
            if key in unsupported:
                score += " [无依据评分，禁止当成有效评价]"
            out += [f"  {LABELS[key]}：{score}", f"    理由：{value.reason}",
                    f"    未审建议（不可直接采用）：{value.suggestion}",
                    "    引用：" + "；".join(f"{e.line_id}「{e.quote}」" for e in value.evidence)]
        if sample.get("review_focus"):
            out.append("人工/agent建议核查重点：" + sample["review_focus"])
    missing = [name for name in samples if name not in seen]
    if missing:
        out += ["", "未取得有效报告：" + "、".join(missing), "不得以其他样例的分数替代。"]
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--output", type=Path, help="Optional new UTF-8 text file; refuses overwrite")
    args = parser.parse_args()
    text = render(json.loads((args.directory / "manifest.json").read_text()),
                  json.loads((args.directory / "result.json").read_text()))
    if args.output:
        with args.output.open("x", encoding="utf-8") as file:
            file.write(text)
        print(f"Saved read-only review: {args.output}")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()

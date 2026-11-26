"""Bound agent reservations for the frozen score baseline; never edit scores."""
from __future__ import annotations

import argparse
import asyncio
import json

from packages.agent.quality_review_gate import quality_review_gate
from scripts import run_fresh_quality as trial

OUTPUT = trial.ROOT / "data/real_acceptance/fresh-quality-review-20261125"
RESERVATIONS = [
    (0, "constraint", "不新增无依据的信息", "CONCLUSION_REASON_CONFLICT",
     "虽将原文叙述转为对白",
     "原文第25行已明确写出江岚对老梁说及相同直接引语；并非本次把叙述改成对白。该理由事实错误，不能将PASS解释成评审理由已可靠。"),
    (1, "dimension", "performability", "SCORE_BASIS_UNCLEAR",
     "不构成障碍",
     "模型给4分但描述气口清晰、可处理且无障碍，建议无需改动。未明确指出相对5分锚点的具体缺口，不能据此改字或添加标点。"),
    (1, "dimension", "character_consistency", "SCORE_BASIS_UNCLEAR",
     "缺少更鲜明的个人语体特征",
     "量表要求符合有依据的人物特征，并不要求添加更鲜明口癖。输入traits是分析所得摘要，不等于原文明示个人语体；扣分依据仍需复核，不能授权补写人物声音。"),
]


def review(record):
    reports = record["report"]["reports"]
    findings = [[] for _ in reports]
    for index, kind, target, code, quote, explanation in RESERVATIONS:
        report = reports[index]
        findings[index].append({"report_sha256": trial.digest(report), "reviewer": "A engineering review",
            "reviewer_kind": "AGENT", "target_kind": kind, "target": target, "code": code,
            "severity": "REVIEW", "report_quote": quote, "explanation": explanation})
    return {"kind": "FRESH_QUALITY_AGENT_REVIEW_V1", "report_sha256": trial.digest(record["report"]),
            "gates": [quality_review_gate(r, findings=f) for r, f in zip(reports, findings, strict=True)],
            "decision": "KEEP_ORIGINAL", "model_calls": 0, "model_report_modified": False,
            "independent_human_acceptance": False, "automatic_publication_allowed": False}


async def execute(export=False):
    await trial.replay()
    record = trial.read(trial.OUTPUT / "result.json")
    plan = trial.read(trial.OUTPUT / "manifest.json")
    source = json.loads(plan["inputs"]["scenes"][0]["request"]["messages"][1]["content"])["source_context"]
    exact = "江岚对老梁说：“你看的是复印件，原件还在柜里。”"
    trial.require(exact in source, "DIRECT_SOURCE_SPEECH_PROOF_REQUIRED")
    result = {**review(record), "source_proof": exact,
              "source_input_sha256": plan["inputs"]["scenes"][0]["input_sha256"]}
    if export:
        OUTPUT.mkdir(mode=0o700, exist_ok=False)
        trial.write_private(OUTPUT / "review.json", result)
    return {"status": "AGENT_RESERVATIONS_BOUND", "review_sha256": trial.digest(result),
            "states": [g["state"] for g in result["gates"]], "model_calls": 0, "writes": export}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(execute(args.export)), ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Standalone read-only score/evidence page. Not a workbench import format."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
from html import escape

from scripts import review_fresh_quality as review

trial = review.trial
OUTPUT = trial.ROOT / "data/real_acceptance/fresh-quality-view-20261125"
LABELS = {"naturalness": "自然度", "character_consistency": "人物一致性", "context_fit": "情境贴合",
          "performability": "可表演性", "economy_and_rhythm": "简洁与节奏"}
STATES = {"NEEDS_REVIEW": "需复核", "BLOCKED": "已阻挡", "AWAITING_HUMAN_CONFIRMATION": "等待人工确认"}


def p(value):
    return "<p>" + escape(str(value)) + "</p>"


async def prepare():
    await review.execute()
    return view_from_saved()


def view_from_saved():
    """Assemble only after the caller has verified saved evidence and bindings."""
    record = trial.read(trial.OUTPUT / "result.json")
    plan = trial.read(trial.OUTPUT / "manifest.json")
    verified = review.review(record)
    saved = trial.read(review.OUTPUT / "review.json")
    trial.require(all(saved.get(k) == v for k, v in verified.items()), "SAVED_REVIEW_CHANGED")
    source_input = plan["inputs"]["scenes"][0]["input_sha256"]
    source = json.loads(plan["inputs"]["scenes"][0]["request"]["messages"][1]["content"])["source_context"]
    expected_proof = "江岚对老梁说：“你看的是复印件，原件还在柜里。”"
    trial.require(saved.get("source_input_sha256") == source_input
                  and saved.get("source_proof") == expected_proof and expected_proof in source,
                  "SAVED_REVIEW_PROOF_CHANGED")
    trial.require(trial.digest(saved) == trial.digest({**verified, "source_proof": expected_proof,
                  "source_input_sha256": source_input}), "SAVED_REVIEW_CHANGED")
    return {"kind": "FRESH_QUALITY_STANDALONE_VIEW_V1", "report": record["report"],
            "review": saved, "inputs": plan["inputs"], "model_calls": 0,
            "workbench_import_supported": False, "report_sha256": trial.digest(record["report"])}


def render(view):
    report = view["report"]
    reports = {r["scene_id"]: r for r in report["reports"]}
    gates = {g["report_sha256"]: g for g in view["review"]["gates"]}
    body = ["<h1>台词评分与复核记录</h1>",
            ("<aside><strong>保留原稿 · 未接受 · 未发布</strong><p>以下分数是模型原始意见，不是质量认证。"
            "无总分、无提升率、未改稿。工程异议单独展示，不覆盖模型理由。</p>"
            "<p>独立只读页面，尚未接入主工作台；不是可导入的评分报告。</p></aside>"),
            p(f"运行：{report['binding']['run_id']} · revision {report['binding']['revision']}"),
            p("候选摘要：" + report["binding"]["candidate_sha256"]),
            p("评分报告摘要：" + view["report_sha256"]),
            p("量表：" + view["inputs"]["rubric"]["version"] + " · 尚未完成校准"),
            p("表格中的“—”表示缺少判断依据，不等于0分；无台词场不评分。")]
    for number, row in enumerate(view["inputs"]["scenes"], 1):
        body.append(f"<section class='scene'><h2>第 {number} 场</h2>" + p(row["screenplay_scene_id"]))
        if row["request"] is None:
            body.append("<p class='na'>不适用：本场无台词，不生成分数，不计为失败或满分。</p></section>")
            continue
        r = reports[row["source_scene_id"]]
        gate = gates[trial.digest(r)]
        body.append(p("复核状态：" + STATES[gate["state"]]))
        request = json.loads(row["request"]["messages"][1]["content"])
        body.append("<h3>实际待评台词</h3>")
        for line in request["lines"]:
            body.append("<blockquote class='dialogue'>" + p(line["text"]) + p(line["speaker_id"] + " · " + line["line_id"]) + "</blockquote>")
        body.append("<h3>模型原始分数</h3><table><thead><tr><th>维度</th><th>分数 / 5</th></tr></thead><tbody>")
        for key, label in LABELS.items():
            value = r["assessment"]["dimensions"][key]["score"]
            body.append("<tr><td>" + label + "</td><td class='score'>" + ("—" if value is None else str(value)) + "</td></tr>")
        body.append("</tbody></table><h3>工程复核异议（不修改原评分）</h3>")
        if not gate["findings"]:
            body.append(p("未记录本轮额外工程异议；仍不代表自动通过或真人签收。"))
        for finding in gate["findings"]:
            body.append("<article class='finding'>" + p(finding["target"] + " · " + finding["code"])
                        + p("模型原话：" + finding["report_quote"]) + p("复核说明：" + finding["explanation"]) + "</article>")
        for risk in gate["risks"]:
            body.append(p("风险标记：" + risk["code"] + " · " + risk["target"]))
        body.append("<h3>模型完整理由与引用</h3>")
        for kind in ("dimensions", "constraints"):
            for key, item in r["assessment"][kind].items():
                body.append("<article><h4>" + escape(LABELS.get(key, key)) + "</h4>")
                if kind == "constraints":
                    body.append(p("模型约束结论：" + item["result"] + "（不是自动验收结论）"))
                body.append(p(item["reason"]))
                if "suggestion" in item:
                    body.append(p("模型建议：" + item["suggestion"]))
                for evidence in item["evidence"]:
                    body.append("<blockquote>" + p(evidence["quote"]) + p(evidence["line_id"]) + "</blockquote>")
                body.append("</article>")
        body.append("</section>")
    body.append("<section><h2>直接对白核查依据</h2>" + p(view["review"]["source_proof"]) +
                p("该原文用于核对第1场模型理由；不是新增剧本台词。") + "</section>")
    return """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>台词评分与复核记录</title><style>
*{box-sizing:border-box}body{font:16px/1.65 system-ui,sans-serif;background:#f1f4f8;color:#19283b;margin:0}
main{max-width:1000px;margin:auto;padding:24px}section,aside{background:white;border:1px solid #d6dfe9;
border-radius:10px;margin:20px 0;padding:24px}aside,.finding{background:#fff5d9;padding:18px}
p,blockquote,h4{overflow-wrap:anywhere;white-space:pre-wrap}blockquote{margin:12px 0;padding:12px;
background:#f2f6fa;border-left:3px solid #547b9e}article{border-top:1px solid #d6dfe9;margin-top:16px}
table{border-collapse:collapse;width:100%}th,td{text-align:left;border-bottom:1px solid #d6dfe9;padding:10px}
.score{font-weight:bold}.na{background:#edf2f8;padding:14px}
@media(max-width:600px){main{padding:10px}section,aside{padding:14px}h1{font-size:26px}}
</style><main>""" + "".join(body) + "</main></html>"


async def execute(export=False):
    view = await prepare()
    if export:
        OUTPUT.mkdir(mode=0o700, exist_ok=False)
        trial.write_private(OUTPUT / "view.json", view)
        with os.fdopen(os.open(OUTPUT / "review.html", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
                       "w", encoding="utf-8") as handle:
            handle.write(render(view))
        trial.write_private(OUTPUT / "receipt.json", {"model_calls": 0, "published": False,
            "report_sha256": view["report_sha256"],
            "sha256": {n: trial.sha(OUTPUT / n) for n in ("view.json", "review.html")}})
    return {"status": "EXPORTED_NOT_ACCEPTED" if export else "VERIFIED_NOT_ACCEPTED", "model_calls": 0,
            "workbench_import_supported": False, "output": str(OUTPUT)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", action="store_true")
    print(json.dumps(asyncio.run(execute(parser.parse_args().export)), ensure_ascii=False))


if __name__ == "__main__":
    main()

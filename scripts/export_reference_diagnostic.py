"""Read-only standalone review page for the v0.2 trial, not a workbench import."""
from __future__ import annotations

import argparse
import json
import os
from html import escape

from scripts import run_presentation_reference_diagnostic as trial

OUTPUT = trial.ROOT / "data/real_acceptance/presentation-reference-review-20261125"
NAMES = {"delegated_message": "转述／受托传话", "narrative_repetition": "叙事性重复"}


def paragraph(value):
    return "<p>" + escape(str(value)) + "</p>"


def render(report):
    source = {r["check"]: r for r in report["source"]["raw_response"]["requirements"]}
    observed = {r["check"]: r for r in report["candidate"]["observations"]}
    evidence = {r["check"]: r for r in report["source"]["resolved"]}
    reviews = {r["check"]: r["flags"] for r in report["source"]["presentation_reviews"]}
    candidate_evidence = {r["check"]: r["blocks"] for r in report["candidate_evidence"]}
    body = ["<h1>同一候选：呈现范围诊断复核</h1>",
            ("<aside><strong>保留原稿 · 待复核 · 未发布</strong><p>引用与完整文本回执校验通过，不代表语义正确或台词质量提升。"
             "旧 BLOCKED 未被覆盖。本页不是工作台可导入的 review.json。</p></aside>"),
            paragraph(f"运行：{report['binding']['run_id']} · revision {report['binding']['revision']}"),
            paragraph(f"场景：{report['scene_id']}"),
            paragraph(f"候选摘要：{report['binding']['candidate_sha256']}"),
            ("<section><h2>工程复核边界</h2><p>没有已绑定说话事件却要求转成台词的判断不能自动执行。"
             "动作中的转述不等于直接发言；动作说明与台词的信息重合，也不自动证明发生了两次发言。"
             "下列均展示原始模型意见及实际证据，不将这些解释改写成已验证事实。</p></section>")]
    for check, title in NAMES.items():
        a, b = source[check], observed[check]
        body.append("<section><h2>" + escape(title) + "</h2><div class='columns'><article><h3>原文流：模型要求</h3>")
        body += [paragraph(a["requirement"] + " · " + a["presentation_scope"]), paragraph(a["claim"]),
                 paragraph("理由：" + a["reason"]), paragraph("形式依据：" + a["presentation_reason"]),
                 paragraph("待复核标记：" + ("；".join(reviews[check]) or "无结构标记；仍未认证语义"))]
        for item in evidence[check]["evidence"]:
            body += [paragraph(item["id"] + " · " + item["source_span_id"]),
                     "<blockquote>" + escape(item["text"]) + "</blockquote>"]
        body.append("</article><article><h3>候选流：模型观察</h3>")
        body += [paragraph(b["observation"]), paragraph(b["claim"]), paragraph("理由：" + b["reason"])]
        for item in candidate_evidence[check]:
            body += [paragraph(item["block_id"] + " · " + item["block_type"]),
                     "<blockquote>" + escape(item["text"]) + "</blockquote>"]
        body.append("</article></div></section>")
    body.append("<section><h2>候选完整回执</h2><p>逐块文本与保存候选一致；不证明模型理解了全部内容。</p>")
    for receipt in report["candidate"]["coverage"]:
        body.append("<article class='receipt'>" + paragraph(receipt["block_id"] + " · " + receipt["block_type"])
                    + "<blockquote>" + escape(receipt["text"]) + "</blockquote></article>")
    body.append("</section>")
    return """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>呈现范围诊断复核</title><style>
*{box-sizing:border-box}body{font:16px/1.7 system-ui,sans-serif;color:#182334;background:#f3f5f8;margin:0}
main{max-width:1180px;margin:auto;padding:24px}h1{font-size:28px}h2{font-size:22px}
section,aside{background:white;padding:20px;margin:20px 0;border:1px solid #d8dfe8;border-radius:10px}
aside{background:#fff5d9;border-left:5px solid #9b6500}p,blockquote{white-space:pre-wrap;overflow-wrap:anywhere}
blockquote{background:#f4f7fb;border-left:3px solid #5279a5;margin:12px 0;padding:12px}
.columns{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:24px}
article{min-width:0}.receipt{border-top:1px solid #d8dfe8}
@media(max-width:700px){main{padding:12px}.columns{grid-template-columns:1fr}section,aside{padding:14px}}
</style><main>""" + "".join(body) + "</main></html>"


def prepare():
    verified = trial.replay()
    record = trial.read(trial.OUTPUT / "result.json")
    return {"kind": "REFERENCE_SCOPE_STANDALONE_VIEW_V2", "verified_report_sha256": verified["report_sha256"],
            "report": record["report"], "model_calls": 0, "workbench_import_supported": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    view = prepare()
    html = render(view["report"])
    if args.export:
        OUTPUT.mkdir(mode=0o700, exist_ok=False)
        trial.write_private(OUTPUT / "scope-review.json", view)
        with os.fdopen(os.open(OUTPUT / "review.html", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
                       "w", encoding="utf-8") as handle:
            handle.write(html)
        trial.write_private(OUTPUT / "receipt.json", {"model_calls": 0, "published": False,
            "report_sha256": view["verified_report_sha256"],
            "files_sha256": {name: trial.sha(OUTPUT / name) for name in ("scope-review.json", "review.html")}})
    print(json.dumps({"status": "EXPORTED_REVIEW_REQUIRED" if args.export else "VERIFIED_REVIEW_REQUIRED",
                      "model_calls": 0, "report_sha256": view["verified_report_sha256"]}))


if __name__ == "__main__":
    main()

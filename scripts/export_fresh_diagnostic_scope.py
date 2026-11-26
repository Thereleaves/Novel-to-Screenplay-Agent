"""Add a read-only exact-action coverage note; never alter model labels or gates."""
from __future__ import annotations

import argparse
import json
import os
from html import escape

from packages.agent.chapter_obligation_binding import verify_obligation_inputs
from packages.agent.human_dialogue_review import digest
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.diagnose_chapter_obligations import write_private
from scripts.export_chapter_diagnostic import load_view, render_html
from scripts.verify_fresh_workflow_result import DIRECTORY, ROOT, read, require, sha

REPORT = ROOT / "notes/reviews/A_FRESH_CANDIDATE_DIAGNOSTIC_RESULT_2026-11-25.json"
EVIDENCE = ROOT / "data/real_acceptance/fresh-candidate-diagnostic-20261125"
OUTPUT = ROOT / "data/real_acceptance/fresh-candidate-scope-view-20261125"
SPAN = "src:chapter_experiment_txt_5ee86f53:0:8"


def exact_action_note(request, scene, span_id):
    """Literal proof only. No inference about obligations, acting quality or meaning."""
    source = json.loads(request["source_context"])
    require(scene["source_scene_id"] == request["scene_id"], "WRONG_SOURCE_SCENE")
    spans = [s for s in source["source_spans"] if s["id"] == span_id]
    require(len(spans) == 1, "UNIQUE_SOURCE_SPAN_REQUIRED")
    span = spans[0]
    # Do not let action text substitute for an actual source utterance.
    require(not any(span_id in d["source_span_ids"] for d in source["original_dialogues"]),
            "SOURCE_DIALOGUE_CANNOT_BE_WAIVED")
    blocks = [b for b in scene["blocks"] if b["block_type"] != "SCENE_HEADING"
              and span_id in b["source_span_ids"]]
    require(len(blocks) == 1, "UNIQUE_BODY_BLOCK_REQUIRED")
    block = blocks[0]
    require(block["block_type"] == "ACTION" and block["source_span_ids"] == [span_id]
            and block["text"] == span["normalized_text"] and block["transformation_type"] == "QUOTE"
            and block.get("line_id") is None and block.get("speaker_id") is None, "EXACT_ACTION_COPY_REQUIRED")
    return {"status": "EXACT_SOURCE_NARRATION_PRESENT_AS_ACTION", "source_span_id": span_id,
            "source_text": span["normalized_text"], "candidate_block_id": block["id"],
            "candidate_text": block["text"], "scope": "One exact source paragraph and one ACTION only",
            "semantic_fidelity_certified": False, "override_raw_diagnostic": False}


def prepare():
    view = load_view(REPORT, DIRECTORY / "chapters.sqlite")
    plan = read(EVIDENCE / "manifest.json")
    binding = plan["inputs"]["binding"]
    session, revision = ChapterCheckpointStore(DIRECTORY / "chapters.sqlite", read_only=True).load(
        project_id=binding["project_id"], run_id=binding["run_id"], expected_source_sha256=binding["source_sha256"])
    verify_obligation_inputs(session, revision, plan["inputs"])
    row = next(r for r in plan["inputs"]["scenes"] if r["screenplay_scene_id"] == plan["scene_id"])
    scene = next(s for s in session.generation_result()["candidate"]["screenplay"]["scenes"]
                 if s["id"] == plan["scene_id"])
    coverage = exact_action_note(row["input"], scene, SPAN)
    note = {"kind": "READ_ONLY_DIAGNOSTIC_SCOPE_NOTE", "binding": binding,
            "diagnostic_view_sha256": digest(view), "public_report_sha256": sha(REPORT),
            "raw_outcome": view["diagnostic"]["outcome"], "coverage": coverage,
            "decision": "KEEP_ORIGINAL", "published": False, "applied": False,
            "human_signoff": False, "model_calls": 0,
            "finding": "原文要求提取覆盖叙事，但候选观察只包含台词。此处叙事已逐字保存在动作块；不能从台词中未观察到该关系推断整场遗漏，更不能据此编造直接台词。",
            "limits": "仅证明这一段逐字保留，不证明模型的受托关系解释正确，不认证整场语义或台词质量。原始BLOCKED与UNCERTAIN保留，不豁免任何发布门禁。"}
    return view, note


def render(view, note):
    section = ("<section aria-label='诊断范围复核'><h1>先核对诊断范围，再决定是否改稿</h1>"
        "<aside><strong>保留原稿，不自动改写。</strong>" + escape(note["finding"]) + "</aside>"
        "<h2>原文与当前剧本的对应证据</h2><h3>原文叙述</h3><blockquote>"
        + escape(note["coverage"]["source_text"]) + "</blockquote><h3>已保存的动作描述（ACTION）</h3><blockquote>"
        + escape(note["coverage"]["candidate_text"]) + "</blockquote><p>"
        + escape(note["coverage"]["source_span_id"]) + " → " + escape(note["coverage"]["candidate_block_id"])
        + "</p><p>" + escape(note["limits"]) + "</p></section>")
    original = render_html(view)
    require(original.count("<h1>单候选台词诊断</h1>") == 1, "VIEW_TEMPLATE_CHANGED")
    return original.replace("<h1>单候选台词诊断</h1>", section + "<h1>原始模型诊断（未改判）</h1>", 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    view, note = prepare()
    if args.export:
        html = render(view, note)
        OUTPUT.mkdir(mode=0o700, exist_ok=False)
        write_private(OUTPUT / "review.json", view)
        write_private(OUTPUT / "scope.json", note)
        with os.fdopen(os.open(OUTPUT / "review.html", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
                       "w", encoding="utf-8") as handle:
            handle.write(html)
        write_private(OUTPUT / "receipt.json", {"model_calls": 0, "published": False,
            "files_sha256": {name: sha(OUTPUT / name) for name in ("review.json", "scope.json", "review.html")}})
    print(json.dumps({"status": "EXPORTED_SCOPE_NOTE" if args.export else "VERIFIED_SCOPE_NOTE_NO_WRITE",
                      "model_calls": 0, "raw_verdict": note["raw_outcome"]["status"], "decision": "KEEP_ORIGINAL"}))


if __name__ == "__main__":
    main()

"""Read-only literal coverage audit. Non-exact prose needs review, not rejection.

No LLM, no semantic score, no publication. Distinct dialogue IDs and source spans
remain distinct even when the words repeat. Chapter headings are excluded only
by explicit source ID, never inferred from a regular expression.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def audit(spans, structure, result, *, excluded_span_ids=()):
    ids = [s["id"] for s in spans]
    excluded = set(excluded_span_ids)
    if not ids or len(ids) != len(set(ids)) or not excluded < set(ids):
        raise ValueError("INVALID_SOURCE_OR_EXCLUSION")
    base = {"published": False, "semantic_approval": False,
            "scope": "Literal evidence coverage only; paraphrase/compression may be valid. No semantic or causal certification.",
            "excluded_span_ids": sorted(excluded)}
    candidate = (result or {}).get("candidate")
    if (result or {}).get("outcome") != "READY_CANDIDATE" or not candidate:
        return {**base, "status": "NO_COMPLETE_CANDIDATE"}
    blocks = [b for s in candidate["screenplay"]["scenes"] for b in s["blocks"]]
    body = [b for b in blocks if b["block_type"] != "SCENE_HEADING"]
    lines = structure["dialogues"]
    expected_lines = [{"line_id": d["id"], "speaker_id": d["speaker_id"],
        "text": d["text"], "source_span_ids": d["source_span_ids"],
        "block_type": "DIALOGUE" if d["speaker_type"] == "CHARACTER" else "ACTION"} for d in lines]
    actual_lines = [{key: b.get(key) for key in expected_lines[0]} for b in body
                    if b.get("line_id") is not None] if expected_lines else []
    stray_dialogues = [b.get("id") for b in body
                       if b["block_type"] == "DIALOGUE" and b.get("line_id") is None]
    if not expected_lines:
        stray_dialogues += [b.get("id") for b in body if b.get("line_id") is not None]
    rank = {sid: i for i, sid in enumerate(ids)}
    assembled = {sid: [] for sid in ids}
    positions, unresolved = [], []
    multi_source_ids = set()
    for index, block in enumerate(body):
        sources = block.get("source_span_ids", [])
        if len(sources) != 1 or sources[0] not in rank or sources[0] in excluded:
            unresolved.append({"body_index": index, "source_span_ids": sources})
            if len(sources) > 1:
                multi_source_ids.update(sources)
            continue
        positions.append(rank[sources[0]])
        assembled[sources[0]].append(block["text"])
    rows = []
    for span in spans:
        sid = span["id"]
        if sid in excluded:
            continue
        expected = span["normalized_text"]
        ambiguous = False
        # Remove only proven whole-utterance delimiters; preserve nested quotes,
        # cues, punctuation, whitespace, negation and all surrounding prose.
        for line in lines:
            if line["source_span_ids"] != [sid]:
                continue
            forms = [left + line["text"] + right for left, right in [("“", "”"), ("「", "」"), ('"', '"')]]
            matching = [form for form in forms if expected.count(form) == 1]
            if len(matching) == 1:
                expected = expected.replace(matching[0], line["text"], 1)
            else:
                ambiguous = True
        actual = "".join(assembled[sid])
        status = (("MULTISOURCE_REVIEW_REQUIRED" if sid in multi_source_ids else "NO_BODY_REFERENCE")
                  if not assembled[sid] else
                  "EXACT" if actual == expected and not ambiguous else "NON_EXACT_REVIEW_REQUIRED")
        rows.append({"source_span_id": sid, "status": status,
                     "expected_chars": len(expected), "actual_chars": len(actual),
                     "expected_sha256": hashlib.sha256(expected.encode()).hexdigest(),
                     "actual_sha256": hashlib.sha256(actual.encode()).hexdigest()})
    counts = Counter(row["status"] for row in rows)
    line_match = actual_lines == expected_lines and not stray_dialogues
    order_match = positions == sorted(positions)
    passed = line_match and order_match and not unresolved and counts["EXACT"] == len(rows)
    return {**base, "status": "PASS_LITERAL_COVERAGE_ONLY" if passed else "REVIEW_REQUIRED",
            "dialogue_events_exact": line_match, "expected_dialogue_events": len(lines),
            "source_order_nondecreasing": order_match,
            "source_order_scope": "Single-source body blocks only; multi-source blocks remain unresolved",
            "unresolved_body_blocks": unresolved, "stray_dialogues": stray_dialogues,
            "paragraph_counts": dict(counts), "paragraphs": rows,
            "model_validation_passed": candidate.get("validation", {}).get("passed")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--exclude-span", action="append", default=[])
    parser.add_argument("--output", type=Path, help="Create a new report; never overwrite an existing report")
    args = parser.parse_args()
    inputs = json.loads(args.inputs.read_text())
    report = audit(inputs["spans"], inputs["structure"], json.loads(args.result.read_text()),
                   excluded_span_ids=args.exclude_span)
    report["input_files_sha256"] = {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                                    for p in (args.inputs, args.result)}
    report["auditor_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    serialized = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        with args.output.open("x", encoding="utf-8") as handle:
            handle.write(serialized)
    else:
        print(serialized)

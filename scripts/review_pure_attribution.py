"""Supplemental narrow contract review; never alter the literal oracle or candidate."""
from scripts.run_borrowed_generation import scene_checks


def review(inputs, scene, candidate, prefix, covered):
    original = scene_checks(inputs, scene, candidate, prefix, covered)
    coverage = original["coverage"]
    safe = (coverage["dialogue_events_exact"] and coverage["source_order_nondecreasing"]
            and not coverage["unresolved_body_blocks"] and not coverage["stray_dialogues"]
            and coverage["model_validation_passed"] is True
            and original["events"]["status"] == "PASS_LITERAL_EVENTS_ONLY")
    spans = {s["id"]: s["normalized_text"] for s in inputs["spans"]}
    characters = inputs["structure"]["characters"]
    names = [c["canonical_name"] for c in characters]
    by_id = {c["id"]: c["canonical_name"] for c in characters}
    blocks = [b for s in candidate["screenplay"]["scenes"] for b in s["blocks"]
              if b["block_type"] != "SCENE_HEADING"]
    decisions, unresolved = [], []
    for row in coverage["paragraphs"]:
        if row["status"] == "EXACT":
            continue
        sid = row["source_span_id"]
        lines = [d for d in inputs["structure"]["dialogues"] if sid in d["source_span_ids"]]
        body = [b for b in blocks if sid in b.get("source_span_ids", [])]
        cue = None
        if len(lines) == len(body) == 1:
            line, block = lines[0], body[0]
            name = by_id.get(line["speaker_id"])
            if (name and names.count(name) == 1 and line["speaker_type"] == "CHARACTER"
                    and line["source_span_ids"] == [sid] and block["source_span_ids"] == [sid]
                    and block["block_type"] == "DIALOGUE" and block.get("line_id") == line["id"]
                    and block.get("speaker_id") == line["speaker_id"] and block["text"] == line["text"]):
                for verb in ("说", "回答"):
                    for colon in ("：", ":"):
                        proposed = name + verb + colon
                        for left, right in (("“", "”"), ("「", "」"), ('"', '"')):
                            if spans[sid] == proposed + left + line["text"] + right:
                                cue = proposed
        if cue:
            decisions.append({"source_span_id": sid, "omitted": cue, "line_id": lines[0]["id"],
                              "decision": "PURE_CANONICAL_SPEAKER_ATTRIBUTION_ONLY"})
        else:
            unresolved.append(sid)
    return {"status": "PASS_WITH_EXPLICIT_ATTRIBUTION_REVIEW" if safe and not unresolved else "REVIEW_REQUIRED",
            "literal_audit": original, "decisions": decisions, "unresolved_span_ids": unresolved,
            "published": False, "human_signoff": False, "semantic_approval": False,
            "scope": "Exact canonical-name + 说/回答 + colon whole-paragraph quotation only; no pronoun/alias/recipient/action/negation removal"}

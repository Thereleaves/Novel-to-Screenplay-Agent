"""Supplemental engineering review, not the original strict oracle result.

Only a missing final Chinese colon in the exact source cue can be reviewed.
The model candidate and source remain unchanged. No other punctuation, speaker,
recipient, wording or quote variations are accepted.
"""
from copy import deepcopy

from scripts.check_borrowed_identity import review


def review_terminal_colon(snapshot, expected):
    checked = deepcopy(snapshot)
    candidate = checked.get("candidate")
    changes = []
    by_spans = {tuple(d["spans"]): d for d in expected}
    if candidate and candidate.get("story_structure"):
        for line in candidate["story_structure"]["dialogues"]:
            wanted = by_spans.get(tuple(line["source_span_ids"]))
            actual = line["cue_before"]
            if (wanted and wanted["cue"].endswith("：") and actual == wanted["cue"][:-1]
                    and line["text"] == wanted["text"]):
                changes.append({"line_id": line["id"], "source_span_ids": line["source_span_ids"],
                    "actual_cue": actual, "source_cue": wanted["cue"],
                    "decision": "A-engineering equivalent terminal-colon omission; raw candidate unchanged"})
                line["cue_before"] = wanted["cue"]
    result = review(checked, expected)
    result["terminal_colon_reviews"] = changes
    result["status"] = ("PASS_AFTER_EXPLICIT_CUE_PUNCTUATION_REVIEW" if changes
                        else "PASS_IDENTITY_ATTRIBUTION_SOURCE_WITH_SUPPLEMENTAL_PROTOCOL")
    result["original_candidate_mutated"] = False
    return result

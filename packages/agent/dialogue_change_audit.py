"""Exact, reversible text changes plus explicitly bound review annotations.

No model, rewriting, keyword-based semantic verdict or publication. Watchpoints
are supplied by an analyst; changed anchors request review, not semantic FAIL.
"""
from __future__ import annotations

from difflib import SequenceMatcher
from typing import Literal
from unicodedata import category

from pydantic import Field

from packages.agent.dialogue_pairwise import mechanical_checks, validate_pair
from packages.agent.dialogue_quality import StrictModel, Text
from packages.agent.human_dialogue_review import digest

POLICY = "dialogue-change-audit-1"


def text_difference(before: str, after: str):
    """Unicode code-point offsets, end-exclusive; no stripping/normalization.

    The deterministic alignment is not guaranteed to be a minimal edit script
    or a semantic alignment, especially with repeated text.
    """
    if type(before) is not str or type(after) is not str:
        raise ValueError("DIFF_STRINGS_REQUIRED")
    segments = [{"kind": kind, "before_start": a, "before_end": b,
                 "after_start": c, "after_end": d, "before": before[a:b], "after": after[c:d]}
                for kind, a, b, c, d in SequenceMatcher(None, before, after, autojunk=False).get_opcodes()]
    def punctuation(char):
        return category(char).startswith("P")

    def without(text, predicate):
        return "".join(c for c in text if not predicate(c))
    if before == after:
        kind = "UNCHANGED"
    elif without(before, punctuation) == without(after, punctuation):
        kind = "PUNCTUATION_ONLY"
    elif without(before, str.isspace) == without(after, str.isspace):
        kind = "WHITESPACE_ONLY"
    elif without(before, lambda c: punctuation(c) or c.isspace()) == without(after, lambda c: punctuation(c) or c.isspace()):
        kind = "PUNCTUATION_AND_WHITESPACE"
    else:
        kind = "TEXT_CHANGED"
    return {"kind": kind, "offset_unit": "UNICODE_CODE_POINT_END_EXCLUSIVE",
            "segments": segments, "semantic_fidelity": "NOT_CERTIFIED"}


class Watchpoint(StrictModel):
    id: Text
    pair_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    origin: Literal["AGENT_AUTHORED_REVIEW_QUESTION"]
    line_id: Text
    source_quote: Text
    original_quote: Text
    question: Text


class LiteralClaim(StrictModel):
    id: Text
    pair_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    first: Literal["original", "proposed"]
    origin: Literal["AGENT_ANNOTATED_MODEL_CLAIM"]
    kind: Literal["PUNCTUATION_ONLY"]
    line_id: Text
    reason_path: list[Text] = Field(min_length=1)
    report_quote: Text


def _reason_at(opinion, path):
    valid = (path == ["preference_reason"] or
             (len(path) == 3 and path[0] == "variants" and path[1] in {"A", "B"} and path[2] == "quality_reason") or
             (len(path) == 5 and path[0] == "variants" and path[1] in {"A", "B"}
              and path[2] == "constraints" and path[4] == "reason"))
    if not valid:
        raise ValueError("CLAIM_REASON_PATH_INVALID")
    current = opinion
    for key in path:
        if not isinstance(current, dict) or key not in current:
            raise ValueError("CLAIM_REASON_PATH_INVALID")
        current = current[key]
    if not isinstance(current, str):
        raise TypeError("CLAIM_REASON_PATH_INVALID")
    return current


def audit_pair(original, proposed, *, watchpoints=(), claims=(), validated_reports=()):
    """Caller validates saved reports first. Annotations bind exact pairs/reports.

    This is a sidecar, never a replacement for the original model report.
    """
    before, after = validate_pair(original, proposed)
    pair_hash = digest([before.model_dump(), after.model_dump()])
    left, right = ({line.line_id: line for line in request.lines} for request in (before, after))
    ids = list(left) + [key for key in right if key not in left]
    rows = []
    for key in ids:
        a, b = left.get(key), right.get(key)
        rows.append({"line_id": key, "presence": "BOTH" if a and b else "REMOVED" if a else "ADDED",
                     "before_speaker": a.speaker_id if a else None,
                     "after_speaker": b.speaker_id if b else None,
                     "before": a.text if a else None, "after": b.text if b else None,
                     "difference": text_difference(a.text if a else "", b.text if b else "")})
    watched, seen = [], set()
    for value in watchpoints:
        item = Watchpoint.model_validate(value)
        a, b = left.get(item.line_id), right.get(item.line_id)
        if (item.pair_sha256 != pair_hash or item.id in seen or a is None
                or item.source_quote not in before.source_context or item.original_quote not in a.text):
            raise ValueError("WATCHPOINT_BINDING_MISMATCH")
        seen.add(item.id)
        original_count = a.text.count(item.original_quote)
        proposed_count = b.text.count(item.original_quote) if b else 0
        # Exact non-overlapping counts do not prove meaning; negated mentions can match too.
        status = ("ANCHOR_CHANGED_REVIEW_REQUIRED" if proposed_count != original_count or b is None
                  or a.speaker_id != b.speaker_id else "EXACT_ANCHOR_PRESENT_NOT_SEMANTIC_PROOF")
        watched.append({**item.model_dump(), "status": status, "before_occurrences": original_count,
                        "after_occurrences": proposed_count, "semantic_result": "NOT_ASSESSED"})
    checked, seen = [], set()
    reports = {r["first"]: r for r in validated_reports}
    if len(reports) != len(validated_reports):
        raise ValueError("DUPLICATE_CLAIM_REPORT")
    for value in claims:
        claim = LiteralClaim.model_validate(value)
        report = reports.get(claim.first)
        if (claim.pair_sha256 != pair_hash or claim.id in seen or report is None
                or report["pair_sha256"] != pair_hash or digest(report) != claim.report_sha256
                or claim.report_quote not in _reason_at(report["opinion"], claim.reason_path)):
            raise ValueError("CLAIM_BINDING_MISMATCH")
        seen.add(claim.id)
        row = next((row for row in rows if row["line_id"] == claim.line_id), None)
        if row is None:
            raise ValueError("CLAIM_LINE_UNKNOWN")
        outcome = ("NOT_COMPARABLE" if row["presence"] != "BOTH" else
                   "SUPPORTED_LITERAL_TEXT_ONLY" if row["difference"]["kind"] == claim.kind else
                   "CONTRADICTED_BY_LITERAL_DIFF")
        checked.append({**claim.model_dump(), "outcome": outcome,
                        "actual_change_kind": row["difference"]["kind"]})
    return {"policy": POLICY, "pair_sha256": pair_hash, "rows": rows,
            "mechanical_checks": mechanical_checks(before, after), "watchpoints": watched, "claims": checked,
            "watchpoint_coverage": "EXPLICIT_LIMITED_WATCHPOINTS" if watched else "NOT_CONFIGURED",
            "semantic_result": "NOT_ASSESSED", "model_reports_modified": False,
            "human_signoff": False, "decision": "KEEP_ORIGINAL", "automatic_application": False,
            "automatic_publication": False}

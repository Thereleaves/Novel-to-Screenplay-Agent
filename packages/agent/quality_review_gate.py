"""Conservative, separately bound review state; never rewrite a model opinion.

Call after validating report ownership/quotations. Free-text contradictions are
not detected by keyword matching; explicit reviewer findings can only add risk.
"""
from typing import Literal

from pydantic import Field

from packages.agent.dialogue_proposal import digest
from packages.agent.dialogue_quality import QualityReport, StrictModel, Text

POLICY = "quality-review-gate-1"


class ReviewFinding(StrictModel):
    report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    reviewer: Text
    reviewer_kind: Literal["HUMAN", "AGENT"]
    target_kind: Literal["constraint", "dimension"]
    target: Text
    code: Literal["CONCLUSION_REASON_CONFLICT", "MEANING_CHANGE_RISK", "SCORE_BASIS_UNCLEAR"]
    severity: Literal["BLOCK", "REVIEW"]
    report_quote: Text
    explanation: Text


def quality_review_gate(report, *, findings=()):
    """Derive workflow flags, not semantic truth or permission to adopt text."""
    report = QualityReport.model_validate(report)
    report_hash = digest(report.model_dump())
    risks = []
    for name, item in sorted(report.assessment.constraints.items()):
        if item.result != "PASS":
            risks.append({"code": f"MODEL_CONSTRAINT_{item.result}", "target": name,
                "severity": "BLOCK" if item.result == "FAIL" else "REVIEW", "origin": "MODEL_REPORT"})
    for name, item in sorted(report.assessment.dimensions.items()):
        if item.score is None:
            risks.append({"code": "MISSING_DIMENSION_CONTEXT", "target": name,
                          "severity": "REVIEW", "origin": "MODEL_REPORT"})
        elif item.score in (2, 4):
            # Legacy report schemas have no machine-checkable score-gap field.
            # This does NOT assert that a 2/4 score or its explanation is wrong.
            risks.append({"code": "INTERMEDIATE_SCORE_BASIS_NEEDS_REVIEW", "target": name,
                          "severity": "REVIEW", "origin": "SYSTEM_POLICY"})
    for name in sorted(report.unsupported_score_dimensions):
        risks.append({"code": "UNSUPPORTED_NUMERIC_SCORE", "target": name,
                      "severity": "REVIEW", "origin": "SYSTEM_POLICY"})
    checked, seen = [], set()
    for value in findings:
        finding = ReviewFinding.model_validate(value)
        items = (report.assessment.constraints if finding.target_kind == "constraint"
                 else report.assessment.dimensions)
        item = items.get(finding.target)
        if (finding.report_sha256 != report_hash or item is None
                or finding.report_quote not in item.reason):
            raise ValueError("REVIEW_FINDING_BINDING_MISMATCH")
        key = digest(finding.model_dump())
        if key in seen:
            raise ValueError("DUPLICATE_REVIEW_FINDING")
        seen.add(key)
        checked.append(finding.model_dump())
        risks.append({"code": finding.code, "target": finding.target, "severity": finding.severity,
                      "origin": f"{finding.reviewer_kind}_REVIEW"})
    state = ("BLOCKED" if any(r["severity"] == "BLOCK" for r in risks) else
             "NEEDS_REVIEW" if risks else "AWAITING_HUMAN_CONFIRMATION")
    return {"policy_version": POLICY, "report_sha256": report_hash, "state": state,
            "risks": risks, "findings": checked, "free_text_consistency": "NOT_AUTOMATICALLY_VERIFIED",
            "human_confirmation_required": True, "automatic_adoption_allowed": False,
            "automatic_publication_allowed": False, "model_report_modified": False}

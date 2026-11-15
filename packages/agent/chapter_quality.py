"""Read-only binding of saved assessments to a complete chapter candidate.

Hashes detect stale/mismatched data, not authenticity or semantic correctness.
No network provider is accepted by this adapter.
"""
from __future__ import annotations

import hashlib

from pydantic import Field, StrictInt

from packages.agent.dialogue_quality import (
    SAVED_CANDIDATE_RULES,
    QualityReport,
    StrictModel,
    build_quality_report,
    prepare_scene_quality_input,
    serialized,
)
from packages.agent.quality_review_gate import quality_review_gate
from packages.domain import CanonicalScreenplay, SourceSpan, StoryStructure

# Keep saved input identity stable. Prompt 0.1.3 disambiguates this exact legacy
# template's operation prefix from its candidate-content constraints.
RULES = SAVED_CANDIDATE_RULES


class SavedCandidateBinding(StrictModel):
    project_id: str
    run_id: str
    source_sha256: str
    revision: StrictInt = Field(ge=1)
    candidate_sha256: str


class SavedQualityBundle(SavedCandidateBinding):
    reports: list[QualityReport] = Field(min_length=1)


def candidate_quality_inputs(session):
    result = session.generation_result()
    if not result or result["outcome"] != "READY_CANDIDATE" or not result["candidate"]:
        raise ValueError("COMPLETE_SAVED_CANDIDATE_REQUIRED")
    candidate = result["candidate"]
    snapshot = session.snapshot()
    screenplay = CanonicalScreenplay.model_validate(candidate["screenplay"])
    structure = StoryStructure.model_validate(snapshot["accepted_structure"])
    spans = [SourceSpan.model_validate(s) for s in session.checkpoint()["payload"]["spans"]]
    requests = [prepare_scene_quality_input(screenplay, structure, spans,
        scene_id=scene.source_scene_id, run_id=snapshot["run_id"], artifact_id=screenplay.id,
        adaptation_rules=RULES) for scene in screenplay.scenes]
    return candidate, requests


async def validate_saved_quality_report(report, request, *, rubric):
    """Rebuild a report in memory, including input hashes and quoted evidence."""
    report = QualityReport.model_validate(report)
    verified = build_quality_report(report.assessment, request, rubric=rubric,
                                    prompt_version=report.prompt_version)
    if verified.model_dump() != report.model_dump():
        raise ValueError("QUALITY_REPORT_MISMATCH")
    return verified.model_dump()


async def read_candidate_quality(session, revision: int, bundle, *, rubric: dict):
    candidate, requests = candidate_quality_inputs(session)
    snapshot = session.snapshot()
    binding = {key: snapshot[key] for key in ("project_id", "run_id", "source_sha256")}
    binding.update(revision=revision,
                   candidate_sha256=hashlib.sha256(serialized(candidate).encode()).hexdigest())
    reports = []
    if bundle is not None:
        saved = SavedQualityBundle.model_validate(bundle)
        if saved.model_dump(exclude={"reports"}) != binding:
            raise ValueError("QUALITY_BINDING_MISMATCH")
        expected = {request.scene_id: request for request in requests}
        seen = set()
        for report in saved.reports:
            if report.scene_id not in expected or report.scene_id in seen:
                raise ValueError("QUALITY_SCENE_MISMATCH")
            seen.add(report.scene_id)
            reports.append(await validate_saved_quality_report(
                report, expected[report.scene_id], rubric=rubric))
    assessed = {report["scene_id"] for report in reports}
    return {**binding, "status": "ASSESSED" if len(assessed) == len(requests) else (
        "PARTIALLY_ASSESSED" if assessed else "NOT_ASSESSED"),
        "reports": reports, "review_gates": [quality_review_gate(r) for r in reports],
        "unassessed_scene_ids": [r.scene_id for r in requests if r.scene_id not in assessed],
        "model_calls": 0, "automatic_publication_allowed": False,
        "suggestions_actionable": False}

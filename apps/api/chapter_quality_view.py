"""Read-only HTTP adapter including empty scenes and bound review findings.

Kept outside the frozen model runtime so historical trials remain replayable.
"""
from packages.agent.chapter_obligation_binding import prepare_obligation_inputs
from packages.agent.chapter_quality import SavedQualityBundle, validate_saved_quality_report
from packages.agent.dialogue_quality import QualityInput
from packages.agent.human_dialogue_review import digest
from packages.agent.quality_review_gate import ReviewFinding, quality_review_gate


async def read_quality_view(session, revision, bundle, *, rubric, findings=()):
    manifest = prepare_obligation_inputs(session, revision)
    binding = {k: manifest["binding"][k] for k in
               ("project_id", "run_id", "source_sha256", "revision", "candidate_sha256")}
    requests = {r["source_scene_id"]: QualityInput.model_validate(r["input"])
                for r in manifest["scenes"] if r["input"] is not None}
    empty = [r["source_scene_id"] for r in manifest["scenes"] if r["input"] is None]
    reports, seen = [], set()
    if bundle is not None:
        saved = SavedQualityBundle.model_validate(bundle)
        if digest(saved.model_dump(exclude={"reports"})) != digest(binding):
            raise ValueError("QUALITY_BINDING_MISMATCH")
        for report in saved.reports:
            if report.scene_id not in requests or report.scene_id in seen:
                raise ValueError("QUALITY_SCENE_MISMATCH")
            seen.add(report.scene_id)
            reports.append(await validate_saved_quality_report(report, requests[report.scene_id], rubric=rubric))
    parsed = [ReviewFinding.model_validate(f).model_dump() for f in findings]
    hashes = {digest(r) for r in reports}
    if any(f["report_sha256"] not in hashes for f in parsed):
        raise ValueError("REVIEW_FINDING_BINDING_MISMATCH")
    gates, review_rows = [], []
    for report in reports:
        selected = [f for f in parsed if f["report_sha256"] == digest(report)]
        gate = quality_review_gate(report, findings=selected)
        gates.append(gate)
        review_rows.append({"scene_id": report["scene_id"], "input_sha256": report["input_sha256"],
                            "findings": gate["findings"]})
    return {**binding, "status": "NOT_APPLICABLE" if not requests else (
        "ASSESSED" if len(seen) == len(requests) else "PARTIALLY_ASSESSED" if seen else "NOT_ASSESSED"),
        "reports": reports, "review_gates": gates, "review_findings": review_rows,
        "unassessed_scene_ids": [s for s in requests if s not in seen], "no_dialogue_scene_ids": empty,
        "model_calls": 0, "suggestions_actionable": False, "automatic_publication_allowed": False}

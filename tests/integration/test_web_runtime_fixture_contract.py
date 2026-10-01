"""Browser fixtures must satisfy the real C response models and A invariants."""

import json
from pathlib import Path

from apps.api.routers.runtime import (
    AcceptReviewResponse,
    ResumeAcceptedResponse,
    RunResultsResponse,
    SourceSpansResponse,
    StructureSnapshotResponse,
)
from packages.agent.validation import (
    validate_evidence_integrity,
    validate_references,
    validate_rolebook_consistency,
)


def test_web_runtime_fixture_uses_real_response_contracts():
    payload = json.loads((Path(__file__).resolve().parents[2]
                         / "apps/web/tests/fixtures/runtime.json").read_text(encoding="utf-8"))
    structure = StructureSnapshotResponse.model_validate(payload["structure"])
    spans = SourceSpansResponse.model_validate(payload["spans"])
    accepted = AcceptReviewResponse.model_validate(payload["accept"])
    resumed = ResumeAcceptedResponse.model_validate(payload["resume"])
    results = RunResultsResponse.model_validate(payload["results"])
    assert accepted.run_status.phase.value == "ADAPT"
    assert accepted.run_status.status.value == "PENDING"
    assert resumed.run_status.status.value == "RUNNING"
    assert results.validation is None
    screenplay = results.screenplay.content
    rolebooks = [item.content for item in results.rolebooks]
    assert validate_references(
        source_spans=spans.spans, structure=structure.structure,
        screenplay=screenplay, rolebooks=rolebooks,
    ).passed
    assert validate_evidence_integrity(
        source_spans=spans.spans, structure=structure.structure, screenplay=screenplay,
    ).passed
    assert validate_rolebook_consistency(screenplay=screenplay, rolebooks=rolebooks).passed

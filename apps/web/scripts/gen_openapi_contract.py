"""D-side OpenAPI contract snapshot generator (Runtime five endpoints).

Augments the real-store OpenAPI baseline (apps/web/openapi-schema.json,
exported from FastAPI) with the five runtime endpoints declared in
C_D_RUNTIME_OPENAPI_RESPONSE_MODELS.md:

  - GET  /api/runs/{run_id}/structure
  - GET  /api/projects/{project_id}/sources/{source_id}/spans
  - POST /api/runs/{run_id}/reviews/{review_id}/accept
  - POST /api/runs/{run_id}/resume                    (HTTP 202)
  - GET  /api/runs/{run_id}/results

Nested payloads reuse the real Domain contracts (StoryStructure / SourceSpan /
RunStatus / CanonicalScreenplay / Rolebook / ValidationReport) through an
ephemeral FastAPI app, so the emitted JSON Schema style (top-level components
with $ref) matches the existing generated types exactly.

NOT backend runtime code: this is a D-side tooling script.  Once C's PR #34 is
merged and the real backend exposes these endpoints, running
`npm run openapi:generate` against localhost:8000 must reproduce the same
schemas — diff openapi-contract.json against the live export to detect drift.

Usage (from repo root or anywhere):
    python apps/web/scripts/gen_openapi_contract.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Literal

from pydantic import Field

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

from fastapi import APIRouter, FastAPI

from packages.agent.state import AgentRuntimeModel, RunStatus
from packages.domain.models import (
    CanonicalScreenplay,
    NonEmptyStr,
    NonNegativeInt,
    Rolebook,
    SourceSpan,
    StoryStructure,
    ValidationReport,
)

BASELINE = REPO_ROOT / "apps" / "web" / "openapi-schema.json"
OUT = REPO_ROOT / "apps" / "web" / "openapi-contract.json"


# ─── response models (contract per C_D_RUNTIME_OPENAPI_RESPONSE_MODELS.md) ───


class StructureSnapshotResponse(AgentRuntimeModel):
    """GET /api/runs/{run_id}/structure — 200"""

    artifact_id: NonEmptyStr
    version: NonNegativeInt
    schema_version: str
    structure: StoryStructure
    run_status: RunStatus


class SourceSpansResponse(AgentRuntimeModel):
    """GET /api/projects/{project_id}/sources/{source_id}/spans — 200"""

    source_id: NonEmptyStr
    project_id: NonEmptyStr
    spans: list[SourceSpan]


class ReviewAcceptResponse(AgentRuntimeModel):
    """POST /api/runs/{run_id}/reviews/{review_id}/accept — 200"""

    decision_id: NonEmptyStr
    structure_artifact_id: NonEmptyStr
    run_status: RunStatus
    stale_artifact_ids: list[str] = Field(default_factory=list)
    replayed: bool


class ResumeResponse(AgentRuntimeModel):
    """POST /api/runs/{run_id}/resume — 202 (scheduling accepted)"""

    accepted: bool
    run_status: RunStatus


class ScreenplayEnvelope(AgentRuntimeModel):
    """Materialized screenplay result (null in RunResults when not ready)."""

    artifact_id: NonEmptyStr
    type: Literal["SCREENPLAY"] = "SCREENPLAY"
    version: NonNegativeInt
    schema_version: Literal["0.1"] = "0.1"
    content: CanonicalScreenplay


class RolebookEnvelope(AgentRuntimeModel):
    """Materialized rolebook result (empty list in RunResults when not ready)."""

    artifact_id: NonEmptyStr
    type: Literal["ROLEBOOK"] = "ROLEBOOK"
    version: NonNegativeInt
    schema_version: Literal["0.1"] = "0.1"
    content: Rolebook


class ValidationEnvelope(AgentRuntimeModel):
    """Materialized validation result (null in RunResults when not ready)."""

    artifact_id: NonEmptyStr
    type: Literal["VALIDATION"] = "VALIDATION"
    version: NonNegativeInt
    schema_version: Literal["0.1"] = "0.1"
    content: ValidationReport


class RunResultsResponse(AgentRuntimeModel):
    """GET /api/runs/{run_id}/results — 200

    Unmaterialized artifacts are explicit: screenplay/validation are null,
    rolebooks is an empty list. Consumers must render "not ready" instead of
    claiming the task completed.
    """

    run_status: RunStatus
    screenplay: ScreenplayEnvelope | None = None
    rolebooks: list[RolebookEnvelope] = Field(default_factory=list)
    validation: ValidationEnvelope | None = None


# ─── ephemeral router: contract-only, no logic ──────────────────────────────

router = APIRouter()


@router.get(
    "/api/runs/{run_id}/structure",
    response_model=StructureSnapshotResponse,
    tags=["runs"],
)
def _structure(run_id: str) -> StructureSnapshotResponse:
    raise NotImplementedError("contract snapshot only")


@router.get(
    "/api/projects/{project_id}/sources/{source_id}/spans",
    response_model=SourceSpansResponse,
    tags=["sources"],
)
def _spans(project_id: str, source_id: str) -> SourceSpansResponse:
    raise NotImplementedError("contract snapshot only")


@router.post(
    "/api/runs/{run_id}/reviews/{review_id}/accept",
    response_model=ReviewAcceptResponse,
    tags=["runs"],
)
def _accept(run_id: str, review_id: str) -> ReviewAcceptResponse:
    raise NotImplementedError("contract snapshot only")


@router.post(
    "/api/runs/{run_id}/resume",
    response_model=ResumeResponse,
    status_code=202,
    tags=["runs"],
)
def _resume(run_id: str) -> ResumeResponse:
    raise NotImplementedError("contract snapshot only")


@router.get(
    "/api/runs/{run_id}/results",
    response_model=RunResultsResponse,
    tags=["runs"],
)
def _results(run_id: str) -> RunResultsResponse:
    raise NotImplementedError("contract snapshot only")


def build() -> dict:
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))

    ephemeral = FastAPI(title="novel-to-screenplay (contract snapshot)")
    ephemeral.include_router(router)
    five = ephemeral.openapi()

    merged = {
        "openapi": baseline["openapi"],
        "info": dict(baseline["info"]),
        "servers": baseline.get("servers", []),
        "paths": dict(baseline["paths"]),
        "components": {
            "schemas": dict(baseline["components"]["schemas"]),
        },
    }
    merged["paths"].update(five["paths"])
    for name, schema in five["components"]["schemas"].items():
        merged["components"]["schemas"][name] = schema
    return merged


def main() -> None:
    merged = build()
    OUT.write_text(
        json.dumps(merged, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    added = sorted(
        set(merged["paths"]) - set(json.loads(BASELINE.read_text(encoding="utf-8"))["paths"])
    )
    print(f"wrote {OUT.relative_to(REPO_ROOT)}")
    print(f"baseline paths: {json.loads(BASELINE.read_text(encoding='utf-8'))['paths'].keys()}")
    print(f"added paths ({len(added)}):")
    for p in added:
        print("  ", p)
    print(f"total paths: {len(merged['paths'])}, schemas: {len(merged['components']['schemas'])}")


if __name__ == "__main__":
    main()

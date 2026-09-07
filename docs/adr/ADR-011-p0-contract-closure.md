# ADR-011: P0 Contract Closure

## Context

A1 contract review identified unstable entity ID ownership, an untyped correction payload,
missing top-level artifact schema versions, and an incomplete dialogue speaker invariant.
The external run projection also needs separation from internal Agent state, but its exact
model belongs to A2.

## Decision

- Canonical entity IDs are assigned by deterministic application code, not generated freely
  by an LLM.
- P0 correction rules use a discriminated union with typed Alias Remap and Reassign Speaker
  payloads.
- Persisted or cross-API top-level artifacts declare `schema_version = "0.1"`; this is distinct
  from an artifact's revision `version`.
- `DialogueLine` requires a non-empty `speaker_id` when `speaker_type == CHARACTER`.
- `AgentState` remains internal; the exact external `RunStatus`/`RunEnvelope` contract is
  deferred to A2.

## Consequences

- B's raw semantic output must pass deterministic normalization and ID assignment before it
  becomes a canonical Domain Model.
- C can expose correction variants and artifact schema versions through OpenAPI.
- D can use stable IDs and generated correction types without defining a second shape.
- This is a breaking contract refinement from Domain Schema v0.1 to v0.1.1. Fixtures and API
  consumers must update before merge.
- No correction propagation, AgentState, RunStatus implementation, or migration framework is
  introduced by this ADR.
- The run-state contract is a known A2 dependency; its absence is not an A1.1 Domain defect.
- `NormalizedDocument` and P0 `Chapter` remain C-owned private parser types outside Domain;
  shared Chapter modelling is reconsidered in P1.
- Package discovery already supports both `packages*` and `apps*`, so C can retain `apps/api`.
- Domain Contract revision v0.1.1 is the review revision; artifact `schema_version = "0.1"`
  remains the first P0 JSON shape family and artifact `version` remains its revision counter.

## Follow-up

- B completed the task-by-task AI Semantic Contract Matrix in `ebf5f55`; its sole blocker is
  addressed by ADR-012 and awaits re-review.
- B/C close the contract review and the PR passes merge/main regression gates.
- A2 then implements AgentState and the exact RunStatus/RunEnvelope schema before C freezes
  the final run-state API.

## Status

Accepted for A1.1 implementation; B matrix complete, B fix re-review and C final review pending.

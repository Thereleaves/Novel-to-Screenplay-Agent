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

## Status

Accepted for A1.1 implementation; B/C contract review pending.

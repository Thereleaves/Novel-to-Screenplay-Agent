# ADR-013: Agent Runtime Contract

- Status: Accepted and implemented on the A2 feature branch
- Date: 2026-09-08
- Owners: A (contract), C (persistence and FastAPI adapter)

## Context

The merged C runtime foundation already contains parser, provider, SQLite/artifact, `agent_runs`,
and FastAPI skeletons. Its `AgentRun` record is intentionally provisional: `id` is the logical run
identifier, `stage` and `status` are strings, `checkpoint` and `error` are text fields, and no run
endpoint or canonical response model exists.

The project therefore needs one serializable Agent runtime contract before C freezes persistence and
the run API. This runtime state is distinct from the artifact contracts in `packages.domain`. The
contract must also distinguish an export operation that is still running from a completed run, and
must not duplicate review state or artifact pointers.

ADR-012 already records the dialogue-block speaker invariant, so the runtime decision uses the next
available number instead of rewriting ADR history.

## Decision

1. `AgentState` is the strict Pydantic v2 internal runtime state. It is JSON serializable and contains
   identifiers, `Phase`, optional `Task`, lifecycle, progress, artifact identifiers, review and
   correction identifiers, shared validation issues, retry counts, prompt versions, and runtime
   errors. It never stores ORM objects, requests, provider clients, tools, or UI state.
2. `AgentError` represents runtime, tool, and workflow failures. `ValidationIssue` remains the
   separate domain type for content and artifact validation.
3. `RunLifecycleStatus` is the canonical lifecycle enum:
   `PENDING`, `RUNNING`, `WAITING_REVIEW`, `COMPLETED`, and `FAILED`.
4. `RunStatus` is the exact external projection. It contains `run_id`, `project_id`, `phase`, `task`,
   `status`, `progress`, `review_required`, `result_artifact_id`, and `error`. No empty
   `RunEnvelope` wrapper is introduced.
5. The runtime layer reuses `packages.domain.Phase`, `Task`, and `ValidationIssue`; parallel copies
   are forbidden.
6. Review is derived only from `bool(state.pending_review_ids)`. `AgentState` does not persist a
   second `review_required` source of truth.
7. `next_phase()` is pure and deterministic. It implements the optional REVIEW branch and the
   explicit VERIFY to REPAIR/EXPORT signal. It performs no LLM calls, tool execution, or LangGraph
   orchestration.
8. Lifecycle completion is explicit. `phase == EXPORT` alone does not imply `COMPLETED`.
   `FAILED` requires at least one `AgentError`; `WAITING_REVIEW` requires pending review items; a
   completed run cannot retain pending review items.
9. `result_artifact_id` projects the most advanced primary artifact in screenplay, structure, source
   order. A duplicate `current_artifact_id` is not persisted.
10. The future run endpoints are frozen as:
    - `POST /api/projects/{project_id}/runs/analyze` returns `RunStatus`.
    - `GET /api/runs/{run_id}` returns `RunStatus`.
    `StoryStructure` remains an independent artifact obtained through the structure or artifact API.
11. C owns the adapter between `AgentState`/`RunStatus` and SQLAlchemy/FastAPI. C may serialize enum
    values and the full checkpoint to its existing skeleton, then propose schema changes separately.
12. `progress` is a UI hint constrained to `[0, 1]`; it never controls routing.

## Consequences

- C must align `agent_runs` and the two run endpoints to the canonical types; A2 does not modify C
  code or force a database migration.
- D must consume C-generated OpenAPI types after that alignment and must not maintain handwritten
  canonical Domain or run-state models.
- B can attach prompt versions and validation output to a stable runtime context while keeping final
  canonical IDs under the deterministic application layer.
- A2 deliberately excludes LangGraph nodes, tool execution, deterministic validators, correction
  propagation, and vertical-slice integration. Those remain A3, A4, and A5 work.
- Persisted lowercase skeleton status values need an explicit C compatibility adapter or a reviewed
  migration to the uppercase canonical enum values.


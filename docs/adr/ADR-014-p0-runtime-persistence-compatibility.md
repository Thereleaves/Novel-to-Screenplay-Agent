# ADR-014: P0 Runtime Persistence Compatibility

- Status: Accepted and implemented on PR #7 branch; merge pending
- Date: 2026-09-09
- Owners: A (emergency integration decision), C (ongoing persistence/API ownership)

## Context

The original P0 SQLite schema stores run phase metadata in `agent_runs.stage`. PR #7 initially
replaced that physical column with `phase` and added `task`, while database initialization still
uses SQLAlchemy `create_all()`. `create_all()` does not alter an existing table, so opening a database
created by current main and persisting a run failed with `no such column: agent_runs.phase`.

P0 explicitly defers a general migration framework. The canonical A2 runtime contract already
separates `AgentState.phase` and `AgentState.task`; physical compatibility does not require changing
that contract.

## Decision

1. P0 retains the physical `agent_runs.stage` column and stores `AgentState.phase.value` in it.
2. No physical `phase` or `task` column is required in P0.
3. The complete canonical state, including `Task`, is stored with
   `AgentState.model_dump_json()` in `checkpoint` and loaded with
   `AgentState.model_validate_json()`.
4. `status` stores `AgentState.lifecycle_status.value`; `error` stores the latest `AgentError` JSON or
   an empty string. These are denormalized metadata, not separate canonical contracts.
5. Existing schema compatibility is required. Legacy rows without a valid canonical checkpoint are
   not hydrated by fabricating missing state.
6. P0 introduces no Alembic or generic migration framework.

## Consequences

### Positive

- Databases created by current main remain usable without `ALTER TABLE`.
- The canonical Phase/Task runtime contract remains unchanged.
- P0 persistence stays small and deterministic.

### Trade-offs

- The physical schema retains the legacy name `stage`.
- Query-by-task is not optimized because Task exists only in checkpoint JSON.
- Future normalization to physical `phase`/`task` columns requires an explicit migration.

## Revisit triggers

- P1 begins.
- Production history must be retained across schema versions.
- Multi-process or operational queries require indexed Task metadata.
- The project adopts a formal database migration tool.

## Status

Implemented and regression-tested on `feat/c-runtime-align`; PR #7 review/merge is pending.

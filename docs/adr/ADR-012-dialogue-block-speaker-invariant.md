# ADR-012: Dialogue Block Speaker Invariant

## Context

B's A1.1 contract review returned `BLOCKING_CHANGE_REQUIRED`. The only blocking item was that
a `ScreenplayBlock` with `block_type == DIALOGUE` could omit `speaker_id` or provide only
whitespace. All required fields already existed, so no new field was requested.

## Decision

- When `ScreenplayBlock.block_type == DIALOGUE`, `speaker_id` must be non-empty after trimming.
- `None`, an empty string, and a whitespace-only string are invalid for a DIALOGUE block.
- This condition does not prohibit `speaker_id` on other block types.
- The Domain Contract revision advances from v0.1.1 to v0.1.2.
- Artifact `schema_version` remains `"0.1"` because the first contract has not yet merged and no
  migration compatibility boundary is being introduced.

## Consequences

- B's screenplay-generation output and fixtures must identify a speaker for every DIALOGUE block.
- C's OpenAPI can reuse the same field shape; runtime validation gains the conditional invariant.
- D's generated type shape does not change, but invalid dialogue-block data is rejected.
- A2 AgentState/RunStatus work remains out of scope.

## Status

Implemented and tested; B re-review pending.

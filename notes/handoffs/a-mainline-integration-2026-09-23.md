# A Mainline Integration Handoff — 2026-09-23

> Source of truth: `origin/main@d856e4daf6ad2b348ce729ee06805cbdf0ad9837`
>
> This record supersedes stale branch-era status statements. Only merged commits, checked-in handoffs and
> reproducible gates count as completed work.

## Merged baseline

| PR | Owner | Merged capability | Remaining boundary |
|---|---|---|---|
| #21 | A | VS1A structure/dialogue orchestration | Real FULL and VS1B not passed |
| #22 | B | Prompt-only feasibility decision | `STOP_PROMPT_ONLY`; no v0.3 |
| #23 | C | Bounded/safe Provider completion | No new real smoke in this batch |
| #24 | A | Deterministic Rolebook and validators | Not yet wired into full runtime |
| #25 | D | Reproducible frontend engineering chain | Mock-first; missing P0 endpoints |

## Immediate owner assignments

### A — integration and shared contracts

1. Merge the unified Python/Web/OpenAPI/browser CI gate.
2. Review the VS1B raw-to-canonical boundary; do not add a parallel Domain schema.
3. Freeze deterministic validation and Human Review routing before authorizing a Provider call.
4. Keep `main`, `project_state.md` and the contract tests as the final integration authority.

### B — VS1B semantic/runtime asset

1. Convert the existing `screenplay_generate@v0.1` design into an importable runtime asset with a stable
   `build_messages()` contract and synthetic tests.
2. Define one schema-valid pause result for unresolved speaker review. `blocks=[]` plus free-text reasoning
   alone is not an integration contract.
3. Keep v0.1 input/output compatible with Domain v0.1.3 and provide no v0.3 or new Provider experiment.
4. Return a handoff containing exact changed files, tests and shared-contract impact.

### C — P0 API contract proposal

1. Propose, but do not silently publish, the minimum endpoints needed for structure review, accepted
   corrections, canonical screenplay, rolebooks and export.
2. Reuse Domain/RunStatus contracts and identify any storage migration separately.
3. Preserve Provider fail-closed behavior for length/timeout/invalid structured output.
4. Return OpenAPI impact, persistence impact and offline test evidence to A for contract review.

### D — existing-contract frontend integration

1. Replace mock service calls only for the five endpoints already present in generated OpenAPI types.
2. Use explicit generated-DTO-to-view-model adapters; do not promote `mock/types.ts` to a canonical API.
3. Keep unavailable structure/screenplay/rolebook/export flows visibly marked as mock or blocked.
4. Escape user-controlled HTML before the Word-export path is connected to real input.

## Merge policy

- No branch merges directly because a teammate reports “done”; A reviews the diff and automated gates.
- Shared Domain, OpenAPI, Prompt output or persistence changes require an impact list and owner review.
- Provider diagnostics require a predeclared single purpose and call count; raw source, Prompt, response and
  credentials are never persisted.
- P1 work remains frozen until one real, reviewed Canonical Screenplay scene completes the P0 vertical slice.

## Unique next integration gate

After CI is merged, the only new feature gate is **VS1B contract closure**. No real `adapt_scene` call is
authorized until B's runtime asset/pause contract and A's deterministic normalizer contract pass offline tests.

# D Frontend PR #5 Delta Re-audit

> Audit date: 2026-09-09
> Audit mode: read-only detached worktree
> Decision: `BLOCKING_CHANGES_REQUIRED`

## Branch delta

| Item | Verified value |
|---|---|
| Previous audited SHA | `cc1ee5c32e99af2db68598c474838c9bf09d8f5f` |
| Current frontend SHA | `4829f1f2997ac718d96e5e6818b4dd854b688a0b` |
| Previous SHA is ancestor | yes |
| New D commit | `4829f1f fix(frontend): PR #5 fix — 工程门禁 + 契约收敛 + README 对齐` |
| Current main SHA | `9d82102d7b093a725efe987cf6db82283373528e` |
| Behind / ahead | 2 / 4 |
| Synthetic merge conflict | no |

## Previous blocker closure

| ID | Previous blocker | Current evidence | Status |
|---|---|---|---|
| B1 | unresolved conflict markers | full-tree search clean; `git diff --check` passed | `CLOSED` |
| B2 | no npm lockfile | no lockfile; `npm ci` failed with `EUSAGE` | `OPEN` |
| B3 | production build failed | Vite config typing and TS project-reference errors remain | `OPEN` |
| B4 | lint unavailable | lint exited 0 with 25 warnings and no errors | `CLOSED` |
| B5 | Vitest unavailable/no tests | two suites added, but bad imports caused 2 failures and 0 tests | `OPEN` |
| B6 | Playwright unavailable | package script/config/dependency roots disagree; no smoke test ran | `OPEN` |
| B7 | install not reproducible | ordinary install works only without a committed lockfile | `OPEN` |
| B8 | duplicate/drifting Domain TS contract | types are labelled provisional and some names align; major shape/value drift remains | `PARTIALLY_FIXED` |
| B9 | premature runtime contract | Phase/Task split and provisional label added; lifecycle/task/response shape still drift | `PARTIALLY_FIXED` |

## Quality evidence

```text
npm ci       FAIL — missing package-lock.json/npm-shrinkwrap.json
npm build    FAIL — vite.config test property + referenced noEmit project
npm lint     PASS — 0 errors, 25 warnings
npm test     FAIL — 2 failed suites, 0 tests, invalid ../mock/data imports
npm e2e      FAIL — wrong config/test discovery and module-resolution boundary
diff check   PASS
```

The diagnostic `npm install` resolved 421 packages and reported 31 vulnerabilities (29 moderate,
one high, one critical). This dependency result is not reproducible until D commits a lockfile.

## Contract findings

Positive delta:

- Domain and runtime types are now explicitly named `Mock*` and documented as provisional.
- `canonical_name`, `dialogues`, screenplay block `id`, `schema_version = "0.1"`, Phase/Task
  separation, dialogue speaker, and ADDITION rationale directions were partially corrected.
- README correctly labels real API/OpenAPI as pending and SSE/Idempotency as Stretch.

Remaining Domain blockers:

- SourceSpan and other canonical ID formats do not follow current deterministic helpers.
- screenplay block types, review states, validation severity, Scene beats, Screenplay, Rolebook,
  CorrectionRule, and ValidationIssue still differ materially from Domain v0.1.2.
- arbitrary correction payloads and non-P0 correction types remain.
- `StructureConfirm` still reads `structure.dialogue_lines` after the mock type/data moved to
  `dialogues`.
- `src/types/index.ts` re-exports provisional types under unprefixed contract-like names.

Remaining Agent runtime blockers:

- Phase values align, but multiple Task values do not.
- mock lifecycle uses `AWAITING_REVIEW`/`SUCCEEDED` instead of
  `WAITING_REVIEW`/`COMPLETED`.
- mock run uses `id`, plain-string error, and pending count while canonical `RunStatus` requires
  `run_id`, `review_required`, `result_artifact_id`, and structured `AgentError`.
- the API client still uses a single `stage` in error/SSE payloads.

## Preview and hygiene

- `npm run dev -- --host 127.0.0.1` started successfully at `http://127.0.0.1:5173`.
- `/`, `/projects`, `/import`, `/structure`, `/screenplay`, `/rolebook`, and `/compare` returned
  HTTP 200 SPA shells.
- No browser binary was available, so visual review remains required. HTTP 200 did not execute the
  React page; the stale `dialogue_lines` access is a likely `/structure` runtime failure.
- No secrets, tracked node_modules, dist, real `.env`, or conflict markers were found.
- Playwright creates an unignored `test-results/` directory.

## Required D changes before merge

1. Commit one npm lockfile and pass `npm ci` in a clean checkout.
2. Fix Vite/Vitest configuration and TypeScript references; pass production build.
3. Fix Vitest imports and run real tests.
4. Align Playwright config, dependency root, script, and ignored outputs; pass the smoke suite.
5. Align mocks to Domain v0.1.2 or add an explicit canonical DTO to UI view-model adapter.
6. Align provisional run types with A2 lifecycle, Task, and `RunStatus` shape.
7. Correct test/readiness claims in README and stale frontend planning documents.
8. Sync current `origin/main`, rerun all frontend gates, and update the same PR #5.

## Scope protection

No repository file, branch, commit, main history, frontend source, or A2 implementation was changed
during the audit. The temporary server, dependencies, and detached worktree were removed.

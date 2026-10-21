# D Frontend Recovery Handoff

> Branch: `codex/d-frontend-recovery`
>
> Base: `origin/main@8001ad4ab1eb6b8093da355afe8feeeec496be8f`
>
> Status: `ENGINEERING_CHAIN_RECOVERED / REAL_API_INTEGRATION_BLOCKED_BY_MISSING_ENDPOINTS`

## Scope and migration

`origin/feat/frontend` was 52 commits behind and 7 commits ahead of current main. Its historical final-fix
commit also deleted backend tests while resolving an old merge, so the branch was not merged or cherry-picked.
Only the final `apps/web/` tree was migrated into this clean main-based worktree. Root demo files, historical
reports, stale E2E files, backend test deletions, Domain, Agent, Prompt, Provider and API code were excluded.

## Recovered engineering chain

- one committed `apps/web/package-lock.json`;
- reproducible `npm ci`;
- TypeScript check plus Vite production build;
- Vitest unit/contract suites;
- Playwright configuration and Chromium smoke tests;
- ESLint with zero errors;
- deterministic FastAPI OpenAPI export and TypeScript type generation;
- generated schema and types are stable across repeated generation.
- unused P1-only TipTap dependencies were removed; no source file imported them.
- Vite/Vitest/React Router were upgraded through a clean lockfile regeneration; `npm audit` reports zero
  vulnerabilities.

OpenAPI generation commands:

```bash
cd apps/web
PYTHON=/path/to/project/.venv/bin/python npm run openapi:generate
```

If the project virtual environment is already active, `npm run openapi:generate` is sufficient.

## Verification

| Check | Result |
|---|---|
| clean install | `npm ci` PASS |
| production build | PASS |
| Vitest | 2 files / 27 tests PASS |
| Playwright Chromium smoke | 3 tests PASS |
| ESLint | PASS / 0 errors / 0 warnings |
| Python generator Ruff / compileall | PASS |
| OpenAPI generation | PASS / deterministic |
| npm audit | PASS / 0 vulnerabilities |

The build reports one non-blocking bundle warning: the main minified JavaScript chunk is approximately 1.20 MB.

## Contract status

No shared contract was changed. Generated types reflect the existing FastAPI OpenAPI schema only. Current main
publishes 5 API paths covering health, projects, sources and run start/status. Structure, screenplay, rolebook and
export endpoints are absent, so the UI remains mock-backed and real API integration must not be claimed.

Mock types are explicitly UI-only fixture/view-model types. They are not a second Domain/API contract and are no
longer imported by speculative API methods. Future integration must use generated OpenAPI types plus an explicit
DTO-to-view-model adapter.

## Remaining risks and owner handoff

- The bundle-size warning is later performance work, not a recovery blocker.
- A/C must contract-review and publish the missing P0 API endpoints before D can replace mock services with a
  generated client.
- Browser binaries are environment-local and are not committed; a fresh machine must run
  `npx playwright install chromium` before E2E.

## 2026-10-14 update — D2 run locator / refresh recovery delivered

Base changed: this worktree was created from `origin/main@785034e` (PR #40 merged),
NOT from the older recovery base above. The frontend now runs in real-API mode
(`USE_MOCK_API=false` default in `apps/web/src/api/client.ts`).

Delivered on branch `codex/d-single-scene-acceptance-20261014` (PR pending):

1. **D2 run locator fix**: `apps/web/src/layouts/MainLayout.tsx` persists the current
   run id into the URL (`?run=<runId>`) when it belongs to the current project, and on
   refresh restores the run through the real `GET /api/runs/{id}` path
   (`loadCurrentRun`), validating the returned project. Invalid, cross-project, 404 and
   network failures show a warning and clear the URL; no blind replay of cached results.
   Covered by 4 new component tests (`MainLayout.test.tsx`).
2. **Real-backend acceptance harness**: `playwright.acceptance.config.ts` +
   `tests/e2e-acceptance/single-scene-acceptance.spec.ts` (D01-D06) + `npm run
   e2e:acceptance`. Env-driven, explicit BLOCKED skip semantics; no route mocking.
3. `vitest.config.ts` now excludes `tests/e2e-acceptance/**` (Playwright specs).
   Full suite: 14 files / 190 tests passed, exit 0; lint 0/0; build PASS; audit 0;
   OpenAPI zero-drift; route-mocked e2e 4 passed (3 consecutive stable runs).

D01-D06 are currently **BLOCKED**: the C `tests/acceptance/` backend environment has
not been delivered (absent from origin/main and all remote branches; nothing listening
on 8000). Unblock = C environment-receipt (SHA, start command, seed list, service
address, success/failure scenario selection), then run the command in
`notes/acceptance/single-scene-2026-10-14/D_REPORT.md` section 8.

The older "Contract status" note above (missing structure/screenplay/rolebook/export
endpoints) is superseded as of `785034e`; the run status/resume API paths exist and are
consumed by the real client. Historical context retained above.

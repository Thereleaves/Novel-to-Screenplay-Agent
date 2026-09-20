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
| ESLint | PASS with 0 errors / 25 pre-existing unused-code warnings |
| Python generator Ruff / compileall | PASS |
| OpenAPI generation | PASS / deterministic |

The build reports one non-blocking bundle warning: the main minified JavaScript chunk is approximately 1.21 MB.

## Contract status

No shared contract was changed. Generated types reflect the existing FastAPI OpenAPI schema only. Current main
publishes 5 API paths covering health, projects, sources and run start/status. Structure, screenplay, rolebook and
export endpoints are absent, so the UI remains mock-backed and real API integration must not be claimed.

## Remaining risks and owner handoff

- `npm audit` reports 7 locked dependency findings: 5 moderate, 1 high and 1 critical. Production dependencies
  account for 2 moderate React Router findings; the high/critical findings are in the Vite/Vitest development
  toolchain. Do not run
  `npm audit fix --force`; dependency remediation needs a separate reviewed upgrade task because it may introduce
  breaking changes.
- The 25 ESLint warnings and bundle-size warning are cleanup/performance work, not recovery blockers.
- A/C must contract-review and publish the missing P0 API endpoints before D can replace mock services with a
  generated client.
- Browser binaries are environment-local and are not committed; a fresh machine must run
  `npx playwright install chromium` before E2E.

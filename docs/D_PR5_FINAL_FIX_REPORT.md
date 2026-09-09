D PR #5 Final Fix Report

Branch: feat/frontend
HEAD: c8dcadf
Synced main: yes (merged origin/main, 0 behind, 6 ahead)

1. package-lock: COMMITTED (apps/web/package-lock.json, 232KB, 421 packages)
2. npm ci: PASS (exit 0, 421 packages installed)
3. build: PASS (tsc --noEmit + vite build, exit 0, 3069 modules, ~22s)
4. lint: PASS (0 errors, 25 warnings — all unused-vars)
5. Vitest: PASS (27 tests, 2 suites, 0 failures)
6. Playwright: DEFERRED (PLANNED in README)
   - Smoke tests written (3 cases: projects → import → structure)
   - Chromium browser install blocked by sandbox (EPERM)
   - README marks E2E as PLANNED, not IMPLEMENTED
7. git diff --check: PASS (no conflict markers)

Domain mock:
- canonical duplicate removed: yes (types/index.ts deleted, no more prefixless re-exports)
- v0.1.2 aligned: yes
  - schema_version = "0.1" (MockScreenplay, MockStoryStructure)
  - Character.canonical_name
  - StoryStructure.dialogues (not dialogue_lines)
  - ScreenplayBlock.id (not block_id)
  - SourceSpan.original_text / normalized_text
  - DIALOGUE → speaker_id non-null
  - CorrectionRule.payload: typed union (MockAliasRemapPayload | MockReassignSpeakerPayload)
  - ALIAS_REMAP payload: alias, from_character_id?, to_character_id
  - ValidationIssue.block_id (not id)
  - No self-invented repairable field on ValidationIssue
- remaining provisional items:
  - MockCorrectionType includes non-P0 types (MERGE_SCENE, SPLIT_SCENE, RENAME_CHARACTER, PRESERVE_FORM, STYLE_RULE) — kept for UI display, P0 only opens ALIAS_REMAP and REASSIGN_SPEAKER
  - MockExportFormat includes 'docx' (browser-side HTML-based, not real docx)

Runtime mock:
- lifecycle aligned: yes
  - PENDING | RUNNING | WAITING_REVIEW | COMPLETED | FAILED
  - removed: AWAITING_REVIEW, SUCCEEDED
- Phase/Task aligned: yes
  - Phase: INGEST | ANALYZE | REVIEW | ADAPT | DERIVE | VERIFY | REPAIR | EXPORT
  - Task: PARSE_DOCUMENT | RESOLVE_CHARACTERS | SPLIT_SCENES | ATTRIBUTE_DIALOGUE | ADAPT_SCENE | DERIVE_ROLEBOOKS | VALIDATE_SCREENPLAY | REPAIR_ISSUES | GENERATE_EXPORT
  - Task values are mock-provisional, will be replaced by A2 canonical enum when OpenAPI available
- RunStatus fields aligned: yes
  - run_id (not id)
  - project_id, phase, task, status, progress
  - review_required, result_artifact_id
  - error, started_at, finished_at
  - token_usage, latency_ms, pending_review_count
- legacy stage adapter: old 'stage' concept fully removed from UI data structures
  - StageProgress component uses phase/task (not stage)
  - No 'stage' field in MockAgentRun or store

Service/adapter:
- pages migrated: Import, Structure, RunDrawer (3 main paths)
  - projectService.ts → ImportPage, ProjectList
  - structureService.ts → StructureConfirm
  - screenplayService.ts → RunDrawer (getValidationReport)
- pages still directly importing mock/data:
  - ScreenplayPage, RolebookPage, ComparePage
  - (not required by guide — only 3 main paths were mandatory)

README:
- status aligned: yes
  - Import / Project: IMPLEMENTED / MOCK
  - Structure Review: IMPLEMENTED / MOCK
  - Screenplay: IMPLEMENTED / MOCK
  - Rolebook: IMPLEMENTED / MOCK
  - Evidence / Export: IMPLEMENTED / MOCK
  - RunStatus: PROVISIONAL / WAITING_FOR_A2_OPENAPI
  - Real backend integration: NOT_IMPLEMENTED
  - Playwright: PLANNED
  - SSE: STRETCH
  - Idempotency: STRETCH
  - Service/Adapter: IMPLEMENTED
  - Vitest: IMPLEMENTED
  - Domain Types: PROVISIONAL
  - OpenAPI client: WAITING_FOR_OPENAPI

Preview:
- URL: http://localhost:5173 (npm run dev)
- checked routes: /projects, /import, /structure, /screenplay, /rolebook, /compare
  (all routes load with mock data, no backend required)

Remaining known issues:
- real OpenAPI pending (waiting for C to provide openapi.json)
- real backend integration pending
- some pages still use mock data directly (ScreenplayPage, RolebookPage, ComparePage)
- Playwright E2E deferred (browser install blocked by sandbox, smoke tests written but not runnable)
- styling incomplete (chunk size warning, no code-splitting)
- lint has 25 unused-vars warnings (no errors)

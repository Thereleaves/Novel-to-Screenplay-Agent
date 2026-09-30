/**
 * Barrel file — re-exports all API types from a single entry point.
 *
 * Auto-generated types come from `generated-schema.d.ts` (produced by
 * openapi-typescript).  Manual contracts (types not in the OpenAPI schema)
 * come from `manual-contracts.ts`.
 *
 * Consumers should import from this file:
 *   import type { ProjectResponse, RunStatusResponse, SourceUploadResponse } from '@/api/types'
 *
 * Regeneration scripts (see package.json):
 *   - `npm run openapi:generate`      — from the real backend (requires C endpoints live)
 *   - `npm run openapi:generate:contract` — from apps/web/openapi-contract.json
 *     (contract snapshot of the Runtime five endpoints; re-run `openapi:generate`
 *     once C's feat/c-runtime-persistence lands and diff against it)
 */

// Re-export the full generated schema interfaces for advanced use cases
export type { components, paths, operations } from './generated-schema'

/* ─── Convenience aliases for auto-generated schema types ───────────────── */

import type { components } from './generated-schema'

export type ProjectResponse = components['schemas']['ProjectResponse']
export type CreateProjectRequest = components['schemas']['CreateProjectRequest']
/** Alias kept for backward compat — the schema type is `RunStatus` */
export type RunStatusResponse = components['schemas']['RunStatus']
export type Phase = components['schemas']['Phase']
export type Task = components['schemas']['Task']
export type RunLifecycleStatus = components['schemas']['RunLifecycleStatus']
export type AgentError = components['schemas']['AgentError']
/** Canonical DTO name (same shape as AgentError) */
export type AgentErrorDTO = components['schemas']['AgentError']

/* ─── Runtime five-endpoint contract types (generated, D side) ──────────── */

/** GET /api/runs/{run_id}/structure — 200 */
export type StructureSnapshotResponse = components['schemas']['StructureSnapshotResponse']
/** GET /api/projects/{project_id}/sources/{source_id}/spans — 200 */
export type SourceSpansResponse = components['schemas']['SourceSpansResponse']
/** POST /api/runs/{run_id}/reviews/{review_id}/accept — 200 */
export type ReviewAcceptResponse = components['schemas']['ReviewAcceptResponse']
/** POST /api/runs/{run_id}/resume — 202 (scheduling accepted) */
export type ResumeResponse = components['schemas']['ResumeResponse']
/** GET /api/runs/{run_id}/results — 200 (unmaterialized artifacts are explicit) */
export type RunResultsResponse = components['schemas']['RunResultsResponse']

/* ─── Shared domain models referenced by the Runtime contract ───────────── */

/** StoryStructure — canonical (characters/scenes/dialogues + schema_version) */
export type StoryStructure = components['schemas']['StoryStructure']
/** SourceSpan — canonical six-field evidence model */
export type SourceSpan = components['schemas']['SourceSpan']
/** Character — canonical */
export type Character = components['schemas']['Character']
/** Scene — canonical */
export type Scene = components['schemas']['Scene']
/** DialogueLine — canonical */
export type DialogueLine = components['schemas']['DialogueLine']
/** ReviewStatus — canonical dialogue review state enum */
export type ReviewStatus = components['schemas']['ReviewStatus']
/** CanonicalScreenplay — canonical screenplay artifact content */
export type CanonicalScreenplay = components['schemas']['CanonicalScreenplay']
/** ScreenplayScene — canonical screenplay scene */
export type ScreenplayScene = components['schemas']['ScreenplayScene']
/** ScreenplayBlock — canonical screenplay block */
export type ScreenplayBlock = components['schemas']['ScreenplayBlock']
/** Rolebook — canonical rolebook artifact content */
export type Rolebook = components['schemas']['Rolebook']
/** ValidationReport — canonical validation artifact content */
export type ValidationReport = components['schemas']['ValidationReport']
/** ScreenplayEnvelope — materialized screenplay result */
export type ScreenplayEnvelope = components['schemas']['ScreenplayEnvelope']
/** RolebookEnvelope — materialized rolebook result */
export type RolebookEnvelope = components['schemas']['RolebookEnvelope']
/** ValidationEnvelope — materialized validation result */
export type ValidationEnvelope = components['schemas']['ValidationEnvelope']

/* ─── Manual contracts (not in OpenAPI schema yet) ──────────────────────── */

export type {
  ProjectStatus,
  SourceChapter,
  SourceUploadResponse,
  ApiErrorResponse,
  ReviewAction,
  ReviewItemStatus,
  SpeakerType,
  ReviewCandidateCharacterDTO,
  ReviewItemDTO,
  ReviewItemsResponse,
  ReviewAcceptRequest,
} from './manual-contracts'
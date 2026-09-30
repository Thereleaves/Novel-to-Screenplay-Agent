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
 * To regenerate the auto-generated schema (requires backend running):
 *   npm run openapi:generate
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

/* ─── Manual contracts (not in OpenAPI schema) ──────────────────────────── */

export type {
  ProjectStatus,
  SourceChapter,
  SourceUploadResponse,
  ApiErrorResponse,
  ReviewAction,
  ReviewItemStatus,
  SpeakerType,
  SourceSpanDTO,
  ReviewCandidateCharacterDTO,
  ReviewItemDTO,
  StructureSnapshotDTO,
  ReviewAcceptRequest,
  ReviewAcceptResponse,
  ReviewItemsResponse,
} from './manual-contracts'

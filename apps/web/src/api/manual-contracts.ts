/**
 * Manual API contracts — types NOT covered by the auto-generated OpenAPI schema.
 *
 * These types fall into two categories:
 *
 * 1. Response types where the OpenAPI schema returns `unknown`
 *    (e.g. SourceUploadResponse — the backend returns a structured object
 *     but the schema only declares `unknown`).
 *
 * 2. Frontend-only mock contracts for endpoints that are NOT part of the
 *    Runtime five-endpoint contract (see .dumate/inbox/C_D_RUNTIME_OPENAPI_RESPONSE_MODELS.md).
 *    Only the review *items* listing DTO remains here — it is not covered by
 *    the Runtime contract and still awaits a C-side items contract.
 *
 * 3. Request bodies for review accept / resume (the contract issue only
 *    publishes *response* models; requests are derived from the existing
 *    D2 review flow).
 *
 * Anything declared by the generated OpenAPI schema (five Runtime endpoints:
 * structure / spans / review-accept / resume / results, plus the shared
 * StoryStructure / SourceSpan / RunStatus models) MUST be imported from
 * `generated-schema.d.ts` — never duplicated here.  Consumers should use the
 * aliases re-exported from `./types.ts`.
 */

import type { components } from './generated-schema'

/* ─── re-exported enums (from generated schema, for convenience) ────────── */

export type Phase = components['schemas']['Phase']
export type Task = components['schemas']['Task']
export type RunLifecycleStatus = components['schemas']['RunLifecycleStatus']
/** Canonical SourceSpan — generated from the OpenAPI contract (no raw_char_* drift) */
export type SourceSpan = components['schemas']['SourceSpan']
/** Canonical SpeakerType — generated from the OpenAPI contract */
export type SpeakerType = components['schemas']['SpeakerType']

/* ─── ProjectStatus (not in OpenAPI schema — backend returns plain string) ── */

export type ProjectStatus =
  | 'DRAFT'
  | 'SOURCE_UPLOADED'
  | 'ANALYZED'
  | 'REVIEW_REQUIRED'
  | 'SCREENPLAY_READY'
  | 'EXPORTED'

/* ─── Source upload response (OpenAPI shows `unknown` for this response) ── */

export interface SourceChapter {
  index: number
  title: string
  start_char: number
  end_char: number
}

/** POST /api/projects/{project_id}/sources — response (multipart upload) */
export interface SourceUploadResponse {
  document_id: string
  source_hash: string
  span_count: number
  chapter_count: number
  char_count: number
  chapters: SourceChapter[]
}

/* ─── Generic error response ────────────────────────────────────────────── */

export interface ApiErrorResponse {
  detail: string
}

/* ─── Review enums (review-items listing only — awaiting C-side contract) ── */

export type ReviewAction = 'CONFIRM' | 'REASSIGN_SPEAKER'

/**
 * Review queue status for the (not-yet-contracted) review items listing.
 * NOTE: The Runtime accept response uses the generated `RunStatus.review_status`
 * fields; this local enum only describes the pending-queue state of the
 * frontend review panel.  To be replaced once C publishes a review items contract.
 */
export type ReviewItemStatus = 'PENDING' | 'CONFIRMED' | 'DISMISSED'

/* ─── Review DTOs (review items listing — awaiting C-side items contract) ── */

/** Candidate character for speaker reassignment */
export interface ReviewCandidateCharacterDTO {
  id: string
  canonical_name: string
  role_type: string
  confidence: number
}

/** A single pending review item (dialogue line requiring review) */
export interface ReviewItemDTO {
  decision_id: string
  dialogue_line_id: string
  scene_id: string
  text: string
  speaker_id: string
  speaker_name: string
  speaker_type: SpeakerType
  confidence: number
  evidence_level: string
  review_status: ReviewItemStatus
  review_required: boolean
  /** Generated contract shape — spans use the canonical SourceSpan model */
  source_spans: SourceSpan[]
  candidate_characters: ReviewCandidateCharacterDTO[]
}

/** GET review items — response (local shape, awaiting C-side items contract) */
export interface ReviewItemsResponse {
  run_id: string
  structure_artifact_id: string
  pending_count: number
  items: ReviewItemDTO[]
}

/* ─── Runtime request bodies (contract issue publishes responses only) ───── */

/** POST /api/runs/{run_id}/reviews/{review_id}/accept — request body */
export interface ReviewAcceptRequest {
  decision_id: string
  expected_structure_artifact_id: string
  expected_speaker_id: string
  action: ReviewAction
  /** Required when action is REASSIGN_SPEAKER */
  to_character_id?: string
}
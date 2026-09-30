/**
 * Manual API contracts — types NOT covered by the auto-generated OpenAPI schema.
 *
 * These types fall into two categories:
 *
 * 1. Response types where the OpenAPI schema returns `unknown`
 *    (e.g. SourceUploadResponse — the backend returns a structured object
 *     but the schema only declares `unknown`).
 *
 * 2. Frontend-only mock contracts for endpoints not yet implemented on the
 *    backend (all Review-related types). These will be replaced by generated
 *    types once the backend Phase C review endpoints are live.
 *
 * Once the backend exposes proper schemas for these, they should be removed
 * and consumers should switch to the generated types in `generated-schema.d.ts`.
 */

import type { components } from './generated-schema'

/* ─── re-exported enums (from generated schema, for convenience) ────────── */

export type Phase = components['schemas']['Phase']
export type Task = components['schemas']['Task']
export type RunLifecycleStatus = components['schemas']['RunLifecycleStatus']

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

/* ─── Review enums (D2 — frontend-only mock contracts) ──────────────────── */

export type ReviewAction = 'CONFIRM' | 'REASSIGN_SPEAKER'

export type ReviewItemStatus = 'PENDING' | 'CONFIRMED' | 'DISMISSED'

export type SpeakerType = 'CHARACTER' | 'INNER_VOICE' | 'NARRATOR' | 'UNKNOWN'

/* ─── Review DTOs (D2 — pending backend Phase C) ────────────────────────── */

/** SourceSpan as returned by the backend — original text evidence */
export interface SourceSpanDTO {
  id: string
  document_id: string
  chapter_index: number
  paragraph_index: number
  original_text: string
  normalized_text: string
  raw_char_start: number
  raw_char_end: number
  source_version: number
}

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
  source_spans: SourceSpanDTO[]
  candidate_characters: ReviewCandidateCharacterDTO[]
}

/** Structure snapshot containing scenes, characters, dialogues */
export interface StructureSnapshotDTO {
  artifact_id: string
  schema_version: string
  project_id: string
  version: number
  characters: Array<{
    id: string
    canonical_name: string
    role_type: string
    confidence: number
    review_status: ReviewItemStatus
  }>
  scenes: Array<{
    id: string
    location: string
    time_of_day: string
    cast_ids: string[]
    summary: string
    confidence: number
  }>
}

/** POST /api/projects/{project_id}/runs/{run_id}/review/accept — request */
export interface ReviewAcceptRequest {
  decision_id: string
  expected_structure_artifact_id: string
  expected_speaker_id: string
  action: ReviewAction
  /** Required when action is REASSIGN_SPEAKER */
  to_character_id?: string
}

/** POST /api/projects/{project_id}/runs/{run_id}/review/accept — response */
export interface ReviewAcceptResponse {
  success: boolean
  new_structure_artifact_id: string
  new_version: number
  remaining_pending_count: number
  run_status: components['schemas']['RunStatus']
}

/** GET /api/projects/{project_id}/runs/{run_id}/review/items — response */
export interface ReviewItemsResponse {
  run_id: string
  structure_artifact_id: string
  pending_count: number
  items: ReviewItemDTO[]
}

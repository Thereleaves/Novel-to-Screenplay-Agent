/**
 * Auto-generated OpenAPI types.
 *
 * NOTE: This file is currently hand-authored based on the backend's Pydantic
 * v0.1.2 models. It should be replaced with `npx openapi-typescript` output
 * once the full OpenAPI schema is stable.
 *
 * To regenerate when backend is running:
 *   npx openapi-typescript http://localhost:8000/openapi.json -o src/api/generated.ts
 *
 * These types represent the **raw API DTOs** as returned by the backend.
 * They MUST NOT be used directly in page components — use the adapter layer
 * (src/adapters/) to convert them to UI view models.
 */

/* ─── enums ─────────────────────────────────────────────────────────────── */

export type Phase =
  | 'INGEST'
  | 'ANALYZE'
  | 'REVIEW'
  | 'ADAPT'
  | 'DERIVE'
  | 'VERIFY'
  | 'REPAIR'
  | 'EXPORT'

export type Task =
  | 'PARSE_SOURCE'
  | 'INDEX_SOURCE_SPANS'
  | 'RESOLVE_CHARACTERS'
  | 'SPLIT_SCENES'
  | 'ATTRIBUTE_DIALOGUE'
  | 'ADAPT_SCENE'
  | 'DERIVE_ROLEBOOK'
  | 'VALIDATE_REFERENCES'
  | 'VALIDATE_EVIDENCE'
  | 'VALIDATE_ROLEBOOK'
  | 'REPAIR_SCENE'
  | 'EXPORT_MARKDOWN'
  | 'EXPORT_DOCX'

export type RunLifecycleStatus =
  | 'PENDING'
  | 'RUNNING'
  | 'WAITING_REVIEW'
  | 'COMPLETED'
  | 'FAILED'

export type ProjectStatus =
  | 'DRAFT'
  | 'SOURCE_UPLOADED'
  | 'ANALYZED'
  | 'REVIEW_REQUIRED'
  | 'SCREENPLAY_READY'
  | 'EXPORTED'

/* ─── Review enums (D2) ────────────────────────────────────────────────── */

export type ReviewAction = 'CONFIRM' | 'REASSIGN_SPEAKER'

export type ReviewItemStatus = 'PENDING' | 'CONFIRMED' | 'DISMISSED'

export type SpeakerType = 'CHARACTER' | 'INNER_VOICE' | 'NARRATOR' | 'UNKNOWN'

/* ─── request / response DTOs (Phase 1 endpoints) ──────────────────────── */

/** POST /api/projects — request body */
export interface CreateProjectRequest {
  name: string
  target_format?: string
}

/** GET /api/projects & POST /api/projects — response */
export interface ProjectResponse {
  id: string
  name: string
  target_format: string
  status: ProjectStatus
  current_version: number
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

export interface SourceChapter {
  index: number
  title: string
  start_char: number
  end_char: number
}

/** AgentError as part of RunStatus */
export interface AgentError {
  code: string
  message: string
  phase: Phase
  task?: Task
  retryable: boolean
  detail?: unknown
}

/** POST /api/projects/{project_id}/runs/analyze & GET /api/runs/{run_id} */
export interface RunStatusResponse {
  run_id: string
  project_id: string
  phase: Phase
  task?: Task
  status: RunLifecycleStatus
  progress: number
  review_required: boolean
  result_artifact_id?: string
  error?: AgentError
}

/** Generic error response from backend */
export interface ApiErrorResponse {
  detail: string
}

/* ─── Review DTOs (D2 — pending backend Phase C) ──────────────────────── */
/**
 * NOTE: These types are hand-authored based on the D2 review contract.
 * They will be replaced by openapi-typescript output once the backend
 * review endpoints are implemented.
 */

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
  run_status: RunStatusResponse
}

/** GET /api/projects/{project_id}/runs/{run_id}/review/items — response */
export interface ReviewItemsResponse {
  run_id: string
  structure_artifact_id: string
  pending_count: number
  items: ReviewItemDTO[]
}

/* ─── paths / operations (for openapi-typescript `paths` shape) ────────── */
/**
 * Placeholder `paths` shape matching what openapi-typescript generates.
 * Will be replaced by the real generated output.
 */
export interface paths {
  '/api/projects': {
    get: {
      responses: { 200: ProjectResponse[] }
    }
    post: {
      requestBody: { content: { 'application/json': CreateProjectRequest } }
      responses: { 201: ProjectResponse; 400: ApiErrorResponse }
    }
  }
  '/api/projects/{project_id}/sources': {
    post: {
      parameters: { path: { project_id: string } }
      requestBody: {
        content: { 'multipart/form-data': { file?: File; text?: string; filename?: string } }
      }
      responses: {
        201: SourceUploadResponse
        400: ApiErrorResponse
        404: ApiErrorResponse
        409: ApiErrorResponse
        413: ApiErrorResponse
      }
    }
  }
  '/api/projects/{project_id}/runs/analyze': {
    post: {
      parameters: { path: { project_id: string } }
      responses: {
        201: RunStatusResponse
        404: ApiErrorResponse
        409: ApiErrorResponse
      }
    }
  }
  '/api/runs/{run_id}': {
    get: {
      parameters: { path: { run_id: string } }
      responses: { 200: RunStatusResponse; 404: ApiErrorResponse }
    }
  }
  '/api/projects/{project_id}/runs/{run_id}/review/items': {
    get: {
      parameters: { path: { project_id: string; run_id: string } }
      responses: {
        200: ReviewItemsResponse
        404: ApiErrorResponse
        409: ApiErrorResponse
      }
    }
  }
  '/api/projects/{project_id}/runs/{run_id}/review/accept': {
    post: {
      parameters: { path: { project_id: string; run_id: string } }
      requestBody: { content: { 'application/json': ReviewAcceptRequest } }
      responses: {
        200: ReviewAcceptResponse
        400: ApiErrorResponse
        404: ApiErrorResponse
        409: ApiErrorResponse
      }
    }
  }
}

/** Component-level types (mirror `components.schemas` in OpenAPI) */
export interface components {
  schemas: {
    ProjectResponse: ProjectResponse
    CreateProjectRequest: CreateProjectRequest
    SourceUploadResponse: SourceUploadResponse
    RunStatusResponse: RunStatusResponse
    AgentError: AgentError
    ApiErrorResponse: ApiErrorResponse
    SourceSpanDTO: SourceSpanDTO
    ReviewItemDTO: ReviewItemDTO
    ReviewCandidateCharacterDTO: ReviewCandidateCharacterDTO
    ReviewAcceptRequest: ReviewAcceptRequest
    ReviewAcceptResponse: ReviewAcceptResponse
    ReviewItemsResponse: ReviewItemsResponse
    StructureSnapshotDTO: StructureSnapshotDTO
  }
}

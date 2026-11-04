/**
 * API Client — Phase 1 (Foundation → Real API bridge)
 *
 * Layers:
 *   Pages → Services → API Client → (fetch / mock adapter) → Backend
 *
 * Rules:
 * - Phase-1 endpoints (projects / source / run) use **generated types**
 *   from `src/api/types.ts` and return raw DTOs.
 * - Services MUST convert DTOs to view models via `src/adapters/`.
 * - Pages MUST NOT import from this file or from `types.ts`.
 * - Runtime structure / spans / accept / resume / results use the actual
 *   FastAPI OpenAPI types and fetch when USE_MOCK_API is false.
 * - Legacy mock-only convenience methods are retained for demo callers;
 *   production pages consume the canonical runtime paths through services.
 */

import type {
  CreateProjectRequest,
  ProjectResponse,
  SourceUploadResponse,
  RunStatusResponse,
  ReviewItemsResponse,
  ReviewAcceptRequest,
  ReviewAcceptResponse,
  ReviewItemDTO,
  SourceSpan,
  StructureSnapshotResponse,
  SourceSpansResponse,
  RunResultsResponse,
  ResumeResponse,
  ReviewStatus,
  Scene,
  ScreenplayBlock,
} from './types'
import type { components } from './generated-schema'
import {
  mockProjects,
  mockAgentRun,
  mockNovelText,
} from '@/mock/data'
import type {
  MockProject,
  MockStoryStructure,
  MockScreenplay,
  MockRolebook,
  MockAgentRun,
  MockCharacter,
  MockValidationReport,
  MockExportRequest,
  MockExportResult,
} from '@/mock/types'
import {
  mockStoryStructure,
  mockSourceSpans,
  mockCharacters,
  mockScenes,
  mockScreenplay,
  mockScreenplayScenes,
  mockRolebooks,
  mockValidationReport,
  mockDialogueLines,
} from '@/mock/data'

/* ─── configuration ─────────────────────────────────────────────────────── */

/**
 * When `true`, Phase-1 endpoints return mock-server fixtures instead of
 * hitting the real backend.  Set to `false` once the backend is running.
 *
 * Runtime paths use real fetch when false. Legacy mock-only convenience
 * endpoints explicitly reject real mode rather than silently mixing data.
 *
 * D1 default: `false` — use real backend.  Toggle to `true` for offline
 * development.  The UI displays a clear "Mock Mode" banner when active.
 */
export const USE_MOCK_API = false

const API_BASE = '/api'

/* ─── error type ────────────────────────────────────────────────────────── */

export class ApiError extends Error {
  readonly status: number
  readonly errorCode?: string
  readonly retryable: boolean
  /** Raw detail from FastAPI error response — may be string, array, or object */
  readonly detail: unknown

  constructor(
    message: string,
    status: number,
    detail: unknown = undefined,
    errorCode?: string,
    retryable = false,
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
    this.errorCode = errorCode
    this.retryable = retryable
  }

  /**
   * Returns true if this error indicates a feature that is not yet
   * connected to the backend (mock-only endpoint called in real mode).
   * Used by pages to show a "暂未接通" placeholder instead of a generic error.
   */
  get isFeatureNotAvailable(): boolean {
    return this.status === 501 && this.errorCode === 'NOT_IMPLEMENTED'
  }
}

/* ─── helpers ───────────────────────────────────────────────────────────── */

/**
 * Extract a human-readable message from a FastAPI error response body.
 *
 * FastAPI returns errors with a `detail` field that can be:
 * - string:  simple message like "Project not found"
 * - array:   validation errors (list of {loc, msg, type} objects)
 * - object:  structured error with code/message
 *
 * 409 Conflict responses typically carry a string detail.
 */
function extractFastApiMessage(body: unknown, status: number): string {
  if (body == null || typeof body !== 'object') {
    return `HTTP ${status}`
  }

  const b = body as Record<string, unknown>
  const detail = b.detail

  // Case 1: detail is a string (most common for 404, 409, 500)
  if (typeof detail === 'string') {
    return detail
  }

  // Case 2: detail is an array of validation errors (422)
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0]
    if (first && typeof first === 'object') {
      const f = first as Record<string, unknown>
      const loc = Array.isArray(f.loc) ? (f.loc as string[]).join(' → ') : ''
      const msg = typeof f.msg === 'string' ? f.msg : '验证错误'
      return loc ? `${loc}: ${msg}` : msg
    }
    return `验证失败 (${detail.length} 项错误)`
  }

  // Case 3: detail is a structured error object
  if (detail && typeof detail === 'object') {
    const d = detail as Record<string, unknown>
    if (typeof d.message === 'string') return d.message
    if (typeof d.msg === 'string') return d.msg
  }

  // Fallback
  return `HTTP ${status}`
}

function genIdempotencyKey(): string {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return crypto.randomUUID()
  }
  return `key_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`
}

async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers: Record<string, string> = {
    ...((options.headers as Record<string, string>) ?? {}),
  }

  // Only set JSON Content-Type when body is JSON (not FormData)
  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers['Content-Type']
  ) {
    headers['Content-Type'] = 'application/json'
  }

  if (options.method === 'POST') {
    headers['Idempotency-Key'] = genIdempotencyKey()
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers })

  if (!res.ok) {
    let body: unknown = {}
    try {
      body = await res.json()
    } catch {
      // Non-JSON response body — fall through to default message
    }
    const message = extractFastApiMessage(body, res.status)
    const bodyObj = body && typeof body === 'object' ? (body as Record<string, unknown>) : {}
    throw new ApiError(
      message,
      res.status,
      bodyObj.detail,
      ((bodyObj.detail && typeof bodyObj.detail === 'object' && !Array.isArray(bodyObj.detail))
        ? (bodyObj.detail as Record<string, unknown>).code : bodyObj.error_code) as string | undefined,
      res.status >= 500 || bodyObj.retryable === true,
    )
  }

  // Handle 204 No Content etc.
  const text = await res.text()
  if (!text) return undefined as T
  return JSON.parse(text) as T
}

function delay<T>(data: T, ms = 200): Promise<T> {
  return new Promise((resolve) => setTimeout(() => resolve(data), ms))
}

export function getStructureReview(runId: string) {
  return apiRequest<components['schemas']['StructureReviewResponse']>(
    `/runs/${encodeURIComponent(runId)}/structure-review`)
}

export function acceptStructureReview(runId: string, body: components['schemas']['StructureDecision']) {
  return apiRequest<components['schemas']['StructureReviewResponse']>(
    `/runs/${encodeURIComponent(runId)}/structure-review/accept`,
    { method: 'POST', body: JSON.stringify(body) })
}

export function continueStructureReview(runId: string, body: components['schemas']['ContinueStructureRequest']) {
  return apiRequest<components['schemas']['ResumeAcceptedResponse']>(
    `/runs/${encodeURIComponent(runId)}/structure-review/continue`,
    { method: 'POST', body: JSON.stringify(body) })
}

/* =========================================================================
 * PHASE 1 ENDPOINTS — real backend + mock fixture
 *
 * These endpoints use types from `types.ts` (the OpenAPI contract).
 * When USE_MOCK_API is true, they return mock fixtures shaped exactly
 * like the real DTOs.
 * ======================================================================= */

/* ─── Projects ──────────────────────────────────────────────────────────── */

/** GET /api/projects */
export async function listProjects(): Promise<ProjectResponse[]> {
  if (USE_MOCK_API) {
    // Mock fixture — same shape as ProjectResponse
    const dtos: ProjectResponse[] = mockProjects.map((p) => ({
      id: p.id,
      name: p.name,
      target_format: p.target_format,
      status: p.status as ProjectResponse['status'],
      current_version: p.current_version,
    }))
    return delay(dtos)
  }
  return apiRequest<ProjectResponse[]>('/projects')
}

/** POST /api/projects */
export async function createProject(
  body: CreateProjectRequest,
): Promise<ProjectResponse> {
  if (USE_MOCK_API) {
    const dto: ProjectResponse = {
      id: `proj_${Date.now().toString(36)}`,
      name: body.name,
      target_format: body.target_format ?? 'short_drama',
      status: 'DRAFT',
      current_version: 1,
    }
    return delay(dto, 300)
  }
  return apiRequest<ProjectResponse>('/projects', {
    method: 'POST',
    body: JSON.stringify(body),
  })
}

/* ─── Source upload ─────────────────────────────────────────────────────── */

/**
 * POST /api/projects/{project_id}/sources
 *
 * Accepts either a File or plain text.  Uses FormData for multipart upload.
 */
export async function uploadSource(params: {
  projectId: string
  file?: File
  text?: string
  filename?: string
}): Promise<SourceUploadResponse> {
  const { projectId, file, text, filename } = params

  if (USE_MOCK_API) {
    // Mock fixture — approximate SourceUploadResponse shape
    const content = file ? `[file: ${file.name}]` : text ?? ''
    const charCount = content.length
    const dto: SourceUploadResponse = {
      document_id: `src:${projectId}:001`,
      source_hash: `sha256_${Date.now().toString(36)}`,
      span_count: Math.max(1, Math.floor(charCount / 80)),
      chapter_count: 1,
      char_count: charCount,
      chapters: [
        {
          index: 0,
          title: filename ?? 'pasted.txt',
          start_char: 0,
          end_char: charCount,
        },
      ],
    }
    return delay(dto, 400)
  }

  const formData = new FormData()
  if (file) {
    formData.append('file', file)
  } else if (text?.trim()) {
    formData.append('text', text)
  }
  if (filename) {
    formData.append('filename', filename)
  }

  return apiRequest<SourceUploadResponse>(
    `/projects/${encodeURIComponent(projectId)}/sources`,
    {
      method: 'POST',
      body: formData,
    },
  )
}

/* ─── Agent Run (analyze) ──────────────────────────────────────────────── */

/**
 * MOCK-ONLY - In-memory mock run state registry.
 *
 * This registry ONLY runs when USE_MOCK_API = true. It simulates
 * server-side progress: each call to getRun() advances the run's
 * progress a bit and eventually returns COMPLETED after ~15 s.
 *
 * When USE_MOCK_API = false (real backend), this registry is NEVER used.
 * The real getRun() calls GET /api/runs/{run_id} and returns whatever the
 * backend reports. The backend is responsible for advancing the run to
 * completion - the frontend must show the real status (e.g. RUNNING) and
 * must NOT fake completion.
 */
const mockRunRegistry = new Map<
  string,
  {
    run_id: string
    project_id: string
    phase: RunStatusResponse['phase']
    task: RunStatusResponse['task']
    status: RunStatusResponse['status']
    progress: number
    review_required: boolean
    result_artifact_id?: string
    started_at: number
  }
>()

/** POST /api/projects/{project_id}/runs/analyze */
export async function startAnalyzeRun(projectId: string): Promise<RunStatusResponse> {
  if (USE_MOCK_API) {
    const runId = `run:${projectId}:${Date.now().toString(36).slice(0, 8)}`
    const runState = {
      run_id: runId,
      project_id: projectId,
      phase: 'INGEST' as const,
      task: 'PARSE_SOURCE' as const,
      status: 'RUNNING' as const,
      progress: 0.0,
      review_required: false,
      started_at: Date.now(),
    }
    mockRunRegistry.set(runId, runState)
    const dto: RunStatusResponse = { ...runState }
    return delay(dto, 500)
  }
  return apiRequest<RunStatusResponse>(
    `/projects/${encodeURIComponent(projectId)}/runs/analyze`,
    { method: 'POST' },
  )
}

/** GET /api/runs/{run_id} */
export async function getRun(runId: string): Promise<RunStatusResponse> {
  if (USE_MOCK_API) {
    // Get or create mock run state
    let run = mockRunRegistry.get(runId)
    if (!run) {
      // Fallback — create a run in a well-known state
      run = {
        run_id: runId,
        project_id: mockAgentRun.project_id,
        phase: mockAgentRun.phase as RunStatusResponse['phase'],
        task: mockAgentRun.task as RunStatusResponse['task'],
        status: mockAgentRun.status as RunStatusResponse['status'],
        progress: mockAgentRun.progress,
        review_required: mockAgentRun.review_required,
        result_artifact_id: mockAgentRun.result_artifact_id ?? undefined,
        started_at: Date.now(),
      }
      mockRunRegistry.set(runId, run)
    }

    // MOCK-ONLY: Simulate server-side progress advance (never used in real backend mode)
    const elapsed = Date.now() - run.started_at
    const totalDuration = 15000 // 15 seconds total simulated run time
    const newProgress = Math.min(1.0, elapsed / totalDuration)

    // Phase transitions based on progress
    let phase: RunStatusResponse['phase'] = 'INGEST'
    let task: RunStatusResponse['task'] = 'PARSE_SOURCE'
    let status: RunStatusResponse['status'] = 'RUNNING'
    let reviewRequired = false
    let resultArtifactId: string | undefined = undefined

    if (newProgress < 0.2) {
      phase = 'INGEST'
      task = 'PARSE_SOURCE'
    } else if (newProgress < 0.4) {
      phase = 'INGEST'
      task = 'INDEX_SOURCE_SPANS'
    } else if (newProgress < 0.6) {
      phase = 'ANALYZE'
      task = 'RESOLVE_CHARACTERS'
    } else if (newProgress < 0.8) {
      phase = 'ANALYZE'
      task = 'SPLIT_SCENES'
    } else if (newProgress < 1.0) {
      phase = 'ANALYZE'
      task = 'ATTRIBUTE_DIALOGUE'
    } else {
      phase = 'ANALYZE'
      task = undefined
      status = 'COMPLETED'
      reviewRequired = false
      resultArtifactId = `struct:${run.project_id}:v001`
    }

    // Update registry
    run.progress = newProgress
    run.phase = phase
    run.task = task
    run.status = status
    run.review_required = reviewRequired
    if (resultArtifactId) {
      run.result_artifact_id = resultArtifactId
    }

    const dto: RunStatusResponse = {
      run_id: run.run_id,
      project_id: run.project_id,
      phase: run.phase,
      task: run.task,
      status: run.status,
      progress: run.progress,
      review_required: run.review_required,
      result_artifact_id: run.result_artifact_id,
    }
    return delay(dto, 100)
  }
  // REAL BACKEND: returns the actual run status from the server.
  // The backend is responsible for advancing the run - we do NOT fake completion.
  return apiRequest<RunStatusResponse>(`/runs/${encodeURIComponent(runId)}`)
}

/* =========================================================================
 * RUNTIME FIVE-ENDPOINT CONTRACT (D side — generated types)
 *
 * Contract source: .dumate/inbox/C_D_RUNTIME_OPENAPI_RESPONSE_MODELS.md
 * All responses use the **generated** types from `@/api/types` — no hand
 * written second contract.  Until C's feat/c-runtime-persistence branch
 * lands, the mock branches return contract-shaped fixtures; once the real
 * backend exposes these routes, the same frontend code path consumes them.
 * ======================================================================= */

/** Build a mock RunStatusResponse from the demo run state. */
function buildMockRunStatus(runId: string, overrides: Partial<RunStatusResponse> = {}): RunStatusResponse {
  return {
    run_id: runId,
    project_id: mockAgentRun.project_id,
    phase: mockAgentRun.phase as RunStatusResponse['phase'],
    status: mockAgentRun.status as RunStatusResponse['status'],
    progress: mockAgentRun.progress,
    review_required: mockAgentRun.review_required,
    result_artifact_id: mockAgentRun.result_artifact_id ?? undefined,
    ...overrides,
  }
}

/** Build a mock dialog review_status (contract ReviewStatus enum) from mock data. */
function mockReviewStatus(status: string): ReviewStatus {
  // Map UI queue status back to the canonical contract enum for the demo fixture.
  if (status === 'PENDING') return 'PENDING'
  if (status === 'CONFIRMED') return 'APPROVED'
  return 'NOT_REQUIRED'
}

/**
 * GET /api/runs/{run_id}/structure — 200
 */
export async function getRunStructure(runId: string): Promise<StructureSnapshotResponse> {
  if (USE_MOCK_API) {
    const projectId = mockStoryStructure.project_id
    const artifactId = mockAgentRun.result_artifact_id ?? `struct:${projectId}:v001`
    const dto: StructureSnapshotResponse = {
      artifact_id: artifactId,
      version: mockStoryStructure.version,
      schema_version: mockStoryStructure.schema_version,
      structure: {
        schema_version: mockStoryStructure.schema_version,
        characters: mockCharacters.map((c) => ({
          id: c.id,
          canonical_name: c.canonical_name,
          aliases: c.aliases,
          role_type: c.role_type,
          traits: c.traits,
        })),
        scenes: mockScenes.map((s) => ({
          id: s.id,
          chapter_id: s.chapter_id,
          source_span_ids: s.source_span_ids,
          location: s.location,
          time_of_day: s.time_of_day as Scene['time_of_day'],
          cast_ids: s.cast_ids,
          summary: s.summary,
          beats: s.beats.map((b) => b.text),
          boundary_reason: s.boundary_reason,
          confidence: s.confidence,
        })),
        dialogues: mockDialogueLines.map((d) => ({
          id: d.id,
          scene_id: d.scene_id,
          speaker_id: d.speaker_id,
          speaker_type: d.speaker_type,
          text: d.text,
          emotion: d.emotion,
          cue_before: d.cue_before,
          source_span_ids: d.source_span_ids,
          evidence_level: d.evidence_level,
          confidence: d.confidence,
          review_status: mockReviewStatus(d.review_status),
        })),
      },
      run_status: buildMockRunStatus(runId, {
        project_id: projectId,
        phase: 'ANALYZE',
        status: 'COMPLETED',
        progress: 1.0,
        review_required: false,
        result_artifact_id: artifactId,
      }),
    }
    return delay(dto, 300)
  }
  return apiRequest<StructureSnapshotResponse>(
    `/runs/${encodeURIComponent(runId)}/structure`,
  )
}

/**
 * GET /api/projects/{project_id}/sources/{source_id}/spans — 200
 */
export async function getSourceSpans(
  projectId: string,
  sourceId: string,
): Promise<SourceSpansResponse> {
  if (USE_MOCK_API) {
    const dto: SourceSpansResponse = {
      source_id: sourceId,
      project_id: projectId,
      spans: mockSourceSpans.map((ms) => ({
        id: ms.id,
        document_id: ms.document_id,
        chapter_index: ms.chapter_index,
        paragraph_index: ms.paragraph_index,
        original_text: ms.original_text,
        normalized_text: ms.normalized_text,
      })),
    }
    return delay(dto, 200)
  }
  return apiRequest<SourceSpansResponse>(
    `/projects/${encodeURIComponent(projectId)}/sources/${encodeURIComponent(sourceId)}/spans`,
  )
}

/**
 * POST /api/runs/{run_id}/reviews/{review_id}/accept — 200
 *
 * Contract response: decision_id / structure_artifact_id / run_status /
 * stale_artifact_ids / replayed.  The mock branch preserves the D2 demo
 * behavior (409 conflict / UNKNOWN speaker / reassign) but returns the
 * contract shape.
 */
export async function acceptReviewDecision(
  runId: string,
  reviewId: string,
  body: ReviewAcceptRequest,
): Promise<ReviewAcceptResponse> {
  if (USE_MOCK_API) {
    const state = ensureMockReviewState(mockAgentRun.project_id, runId)

    // Simulate 409 version conflict if expected artifact doesn't match
    if (body.expected_structure_artifact_id !== state.structureArtifactId) {
      throw new ApiError(
        '版本冲突：结构快照已更新，请刷新页面后重试',
        409,
        '结构快照版本不匹配，可能已有其他用户提交了修改',
        'VERSION_CONFLICT',
        false,
      )
    }

    const itemIndex = state.items.findIndex((i) => i.dialogue_line_id === reviewId)
    if (itemIndex === -1) {
      throw new ApiError('评审项不存在', 404, 'decision_id not found')
    }

    const item = state.items[itemIndex]

    // Verify expected speaker matches current state
    if (body.expected_speaker_id !== item.speaker_id) {
      throw new ApiError(
        '说话人已变更，请刷新页面',
        409,
        'expected_speaker_id 与当前状态不匹配',
        'SPEAKER_MISMATCH',
        false,
      )
    }

    if (body.action === 'CONFIRM') {
      // UNKNOWN speaker cannot be directly confirmed
      if (item.speaker_type === 'UNKNOWN') {
        throw new ApiError(
          '未知说话人不能直接确认',
          400,
          'UNKNOWN speaker must be reassigned before confirming',
          'UNKNOWN_SPEAKER_CONFIRM',
          false,
        )
      }
      item.review_status = 'CONFIRMED'
      item.review_required = false
    } else if (body.action === 'REASSIGN_SPEAKER') {
      if (!body.to_character_id) {
        throw new ApiError(
          '改派操作需要指定目标角色',
          400,
          'to_character_id is required for REASSIGN_SPEAKER',
        )
      }
      const candidate = item.candidate_characters.find(
        (c) => c.id === body.to_character_id,
      )
      if (!candidate) {
        throw new ApiError(
          '目标角色不在候选列表中',
          400,
          'to_character_id not in candidate_characters',
        )
      }
      item.speaker_id = candidate.id
      item.speaker_name = candidate.canonical_name
      item.speaker_type = 'CHARACTER'
      item.review_status = 'CONFIRMED'
      item.review_required = false
    }

    // Bump version
    state.version += 1
    state.structureArtifactId = `struct:${state.projectId}:v${String(state.version).padStart(3, '0')}`

    const remainingPending = state.items.filter(
      (i) => i.review_status === 'PENDING' || i.review_required,
    ).length

    // Build run status response
    const runStatus: RunStatusResponse = {
      run_id: runId,
      project_id: state.projectId,
      phase: remainingPending === 0 ? 'ADAPT' : 'REVIEW',
      status: remainingPending === 0 ? 'PENDING' : 'WAITING_REVIEW',
      progress: 1.0 - remainingPending / Math.max(state.items.length, 1),
      review_required: remainingPending > 0,
      result_artifact_id: state.structureArtifactId,
    }

    const response: ReviewAcceptResponse = {
      decision_id: body.decision_id,
      structure_artifact_id: state.structureArtifactId,
      run_status: runStatus,
      stale_artifact_ids: [],
      replayed: false,
    }

    return delay(response, 400)
  }
  return apiRequest<ReviewAcceptResponse>(
    `/runs/${encodeURIComponent(runId)}/reviews/${encodeURIComponent(reviewId)}/accept`,
    { method: 'POST', body: JSON.stringify(body) },
  )
}

/**
 * POST /api/runs/{run_id}/resume — 202 (scheduling accepted)
 *
 * The backend contract keeps HTTP 202; the frontend renders the returned
 * run_status without claiming the task is already (re)completed.
 */
export async function resumeRun(runId: string): Promise<ResumeResponse> {
  if (USE_MOCK_API) {
    const run = mockRunRegistry.get(runId)
    const projectId = run?.project_id ?? mockAgentRun.project_id
    const dto: ResumeResponse = {
      accepted: true,
      run_status: buildMockRunStatus(runId, {
        project_id: projectId,
        phase: 'ANALYZE',
        status: 'RUNNING',
        progress: mockAgentRun.progress,
        review_required: false,
        result_artifact_id: undefined,
      }),
    }
    return delay(dto, 300)
  }
  return apiRequest<ResumeResponse>(
    `/runs/${encodeURIComponent(runId)}/resume`,
    { method: 'POST' },
  )
}

/**
 * GET /api/runs/{run_id}/results — 200
 *
 * Unmaterialized artifacts are explicit: screenplay/validation null,
 * rolebooks empty list.  The UI renders "not ready" instead of claiming
 * the task completed.
 */
export async function getRunResults(runId: string): Promise<RunResultsResponse> {
  if (USE_MOCK_API) {
    const projectId = mockScreenplay.project_id ?? mockAgentRun.project_id
    const dto: RunResultsResponse = {
      run_status: buildMockRunStatus(runId, {
        project_id: projectId,
        phase: 'VERIFY',
        status: 'COMPLETED',
        progress: 1.0,
        review_required: false,
        result_artifact_id: `struct:${projectId}:v001`,
      }),
      screenplay: {
        artifact_id: `screenplay:${projectId}:v001`,
        type: 'screenplay',
        version: 1,
        schema_version: '0.1',
        content: {
          id: `screenplay:${projectId}:v1`,
          project_id: projectId,
          schema_version: '0.1',
          scenes: mockScreenplayScenes.map((s) => ({
            id: s.id,
            source_scene_id: s.source_scene_id,
            cast_ids: s.cast_ids,
            blocks: s.blocks.map((b): ScreenplayBlock => ({
              id: b.id,
              scene_id: b.scene_id,
              block_type:
                b.block_type === 'heading' ? 'SCENE_HEADING'
                : b.block_type === 'action' ? 'ACTION'
                : b.block_type === 'dialogue' ? 'DIALOGUE'
                : 'PARENTHETICAL',
              line_id: b.line_id,
              speaker_id: b.speaker_id,
              text: b.text,
              source_span_ids: b.source_span_ids,
              transformation_type: b.transformation_type,
              confidence: b.confidence,
              rationale: b.rationale,
            })),
          })),
        },
      },
      rolebooks: Object.values(mockRolebooks).map((rb) => ({
        artifact_id: `rolebook:${rb.character_id}:v${rb.version}`,
        type: 'rolebook',
        version: rb.version,
        schema_version: '0.1',
        content: {
          id: `rolebook:${rb.character_id}:${rb.version}`,
          project_id: projectId,
          character_id: rb.character_id,
          schema_version: '0.1',
          scenes: rb.scene_entries.map((entry) => ({
            core: {
              character_id: rb.character_id,
              scene_id: entry.scene_id,
              scene_order: Math.max(0, entry.scene_number - 1),
              line_ids: rb.lines.filter((l) => l.scene_id === entry.scene_id).map((l) => l.line_id),
              lines: rb.lines.filter((l) => l.scene_id === entry.scene_id).map((l) => ({
                line_id: l.line_id,
                text: l.text,
                cue_anchor: l.cue_before ? { text: l.cue_before } : null,
              })),
            },
            enrichment: {
              scene_summary: entry.location,
              objective: entry.goal,
            },
          })),
        },
      })),
      validation: {
        artifact_id: `validation:${projectId}:v001`,
        type: 'validation',
        version: 1,
        schema_version: '0.1',
        content: {
          issues: mockValidationReport.issues.map((i) => ({
            issue_code: i.code,
            severity: (i.severity.toUpperCase() as 'ERROR' | 'WARNING' | 'INFO'),
            message: i.message,
            affected_ids: [],
            repairable: !!i.suggestion,
          })),
          passed: mockValidationReport.issues.length === 0,
          schema_version: '0.1',
        },
      },
    }
    return delay(dto, 300)
  }
  return apiRequest<RunResultsResponse>(
    `/runs/${encodeURIComponent(runId)}/results`,
  )
}

/* =========================================================================
 * MOCK-ONLY / DEMO ENDPOINTS - waiting for Phase 2 backend
 *
 * These endpoints do NOT have real backend implementations yet.
 *
 * ⚠️  CRITICAL BEHAVIOR:
 * - When USE_MOCK_API === true (mock/demo mode): return mock data as before
 * - When USE_MOCK_API === false (real backend mode): throw ApiError with
 *   "该功能暂未接通后端" so the UI can show a clear "not available" state
 *   instead of silently displaying mock data mixed with real project data.
 * ======================================================================= */

/**
 * Throws an ApiError when not in mock mode.
 * Called at the top of every mock-only endpoint to enforce the
 * "no mock data in real backend mode" rule.
 */
function requireMockMode(featureName: string): void {
  if (!USE_MOCK_API) {
    throw new ApiError(
      `该功能暂未接通后端，敬请期待（${featureName}）`,
      501,
      'feature_not_available',
      'NOT_IMPLEMENTED',
      false,
    )
  }
}

// ---- Demo / Misc ----

export async function getDemoNovelText(): Promise<string> {
  return delay(mockNovelText)
}

// ---- Structure (Phase 2) ----

/** MOCK-ONLY / DEMO DATA - returns mock story structure, not real backend data. */
export async function getStoryStructure(projectId: string): Promise<MockStoryStructure> {
  requireMockMode('story structure')
  if (mockStoryStructure.project_id !== projectId) {
    return delay({ ...mockStoryStructure, project_id: projectId })
  }
  return delay({ ...mockStoryStructure })
}

/** MOCK-ONLY / DEMO DATA - returns mock characters, not real backend data. */
export async function getCharacters(_projectId: string): Promise<MockCharacter[]> {
  requireMockMode('characters')
  return delay([...mockCharacters])
}

// ---- Screenplay (Phase 2) ----

/** MOCK-ONLY / DEMO DATA - returns mock screenplay, not real backend data. */
export async function getScreenplay(projectId: string): Promise<MockScreenplay> {
  requireMockMode('screenplay')
  if (mockScreenplay.project_id !== projectId) {
    return delay({ ...mockScreenplay, project_id: projectId })
  }
  return delay({ ...mockScreenplay })
}

// ---- Rolebooks (Phase 2) ----

/** MOCK-ONLY / DEMO DATA - returns mock rolebook list, not real backend data. */
export async function listRolebooks(_projectId: string): Promise<MockRolebook[]> {
  requireMockMode('rolebooks')
  return delay(Object.values(mockRolebooks))
}

/** MOCK-ONLY / DEMO DATA - returns mock rolebook, not real backend data. */
export async function getRolebook(
  projectId: string,
  characterId: string,
): Promise<MockRolebook | null> {
  requireMockMode('rolebook')
  const rb = mockRolebooks[characterId] ?? null
  return delay(rb)
}

// ---- Validation (Phase 2) ----

/** MOCK-ONLY / DEMO DATA - returns mock validation report, not real backend data. */
export async function getValidationReport(
  _projectId: string,
): Promise<MockValidationReport> {
  requireMockMode('validation report')
  return delay({
    ...mockValidationReport,
    issues: [...mockValidationReport.issues],
  })
}

// ---- Review (D2 — MOCK-ONLY, waiting for backend Phase C) ----
/**
 * ⚠️  MOCK-ONLY  ⚠️
 * These review endpoints are not yet implemented on the backend.
 * They use in-memory mock data simulating the review contract.
 * Replace with real apiRequest() calls once backend review endpoints are live.
 */

/** In-memory mock review state (simulates server-side review data) */
const mockReviewState = new Map<
  string,
  {
    runId: string
    projectId: string
    structureArtifactId: string
    items: ReviewItemDTO[]
    version: number
  }
>()

function ensureMockReviewState(projectId: string, runId: string) {
  const key = `${projectId}:${runId}`
  let state = mockReviewState.get(key)
  if (!state) {
    // Build mock review items from mock dialogues that are PENDING or low confidence
    const pendingDialogues = mockDialogueLines.filter(
      (d) => d.review_status === 'PENDING' || d.confidence < 0.7,
    )

    const items: ReviewItemDTO[] = pendingDialogues.map((d, idx) => {
      const sourceSpans: SourceSpan[] = d.source_span_ids
        .map((sid) => {
          const ms = mockSourceSpans.find((s) => s.id === sid)
          if (!ms) return null
          return {
            id: ms.id,
            document_id: ms.document_id,
            chapter_index: ms.chapter_index,
            paragraph_index: ms.paragraph_index,
            original_text: ms.original_text,
            normalized_text: ms.normalized_text,
          } as SourceSpan
        })
        .filter(Boolean) as SourceSpan[]

      // If no source spans (like line_006 ADDITION), add a placeholder
      if (sourceSpans.length === 0) {
        sourceSpans.push({
          id: `src:placeholder:${d.id}`,
          document_id: 'doc_01',
          chapter_index: 1,
          paragraph_index: 44,
          original_text: '巷口传来手电光柱，追兵已到。林澈一把将苏晚推到墙后阴影中，自己迎了出去。',
          normalized_text: '巷口传来手电光柱，追兵已到。林澈一把将苏晚推到墙后阴影中，自己迎了出去。',
        })
      }

      const candidates = mockCharacters
        .filter((c) => c.id !== d.speaker_id)
        .map((c) => ({
          id: c.id,
          canonical_name: c.canonical_name,
          role_type: c.role_type,
          confidence: c.confidence,
        }))

      return {
        decision_id: `dec_${d.id}_${idx}`,
        dialogue_line_id: d.id,
        scene_id: d.scene_id,
        text: d.text,
        speaker_id: d.speaker_id,
        speaker_name:
          mockCharacters.find((c) => c.id === d.speaker_id)?.canonical_name ??
          d.speaker_id,
        speaker_type: d.speaker_type,
        confidence: d.confidence,
        evidence_level: d.evidence_level,
        review_status: d.review_status as ReviewItemDTO['review_status'],
        review_required: true,
        source_spans: sourceSpans,
        candidate_characters: candidates,
      }
    })

    // Also add an UNKNOWN speaker item to test the disabled CONFIRM case
    items.push({
      decision_id: 'dec_unknown_001',
      dialogue_line_id: 'line_unknown_001',
      scene_id: 'scene_003',
      text: '（阴影中传来一个低沉的声音）林澈，你逃不掉的。',
      speaker_id: 'UNKNOWN',
      speaker_name: '未知说话人',
      speaker_type: 'UNKNOWN',
      confidence: 0.3,
      evidence_level: 'E5',
      review_status: 'PENDING',
      review_required: true,
      source_spans: [
        {
          id: 'src:doc_01:001:0044',
          document_id: 'doc_01',
          chapter_index: 1,
          paragraph_index: 44,
          original_text:
            '巷口传来手电光柱，追兵已到。林澈一把将苏晚推到墙后阴影中，自己迎了出去。',
          normalized_text:
            '巷口传来手电光柱，追兵已到。林澈一把将苏晚推到墙后阴影中，自己迎了出去。',
        },
      ],
      candidate_characters: mockCharacters.map((c) => ({
        id: c.id,
        canonical_name: c.canonical_name,
        role_type: c.role_type,
        confidence: c.confidence,
      })),
    })

    state = {
      runId,
      projectId,
      structureArtifactId: `struct:${projectId}:v001`,
      items,
      version: 1,
    }
    mockReviewState.set(key, state)
  }
  return state
}

/**
 * GET /api/projects/{project_id}/runs/{run_id}/review/items
 *
 * MOCK-ONLY / DEMO DATA - returns mock review items, not real backend data.
 */
export async function getReviewItems(
  projectId: string,
  runId: string,
): Promise<ReviewItemsResponse> {
  requireMockMode('review items')
  const state = ensureMockReviewState(projectId, runId)
  const pendingItems = state.items.filter(
    (i) => i.review_status === 'PENDING' || i.review_required,
  )
  const response: ReviewItemsResponse = {
    run_id: state.runId,
    structure_artifact_id: state.structureArtifactId,
    pending_count: pendingItems.length,
    items: pendingItems,
  }
  return delay(response, 300)
}

/**
 * ---- Legacy run endpoints (replaced by startAnalyzeRun / getRun) ----

/** @deprecated Use startAnalyzeRun instead — returns MockAgentRun shape. */
export async function triggerRun(projectId: string): Promise<MockAgentRun> {
  return delay(
    { ...mockAgentRun, project_id: projectId, run_id: `run_${Date.now()}` },
    500,
  )
}

/** @deprecated Use getRun instead — returns MockAgentRun shape. */
export async function getAgentRun(
  _projectId: string,
  _runId: string,
): Promise<MockAgentRun> {
  return delay({ ...mockAgentRun })
}

/** @deprecated Use listProjects (returns ProjectResponse[]) instead. */
export async function getProject(projectId: string): Promise<MockProject | null> {
  const p = mockProjects.find((x) => x.id === projectId) ?? null
  return delay(p)
}

// ---- Exports (Phase 2) ----

export async function requestExport(req: MockExportRequest): Promise<MockExportResult> {
  requireMockMode('export')
  const result: MockExportResult = {
    export_id: `export_${Date.now()}`,
    project_id: req.project_id,
    format: req.format,
    scope: req.scope,
    filename: `export_${Date.now()}.${req.format}`,
    download_url: `#export_${Date.now()}`,
    created_at: new Date().toISOString(),
    size_bytes: 0,
  }
  return delay(result, 400)
}

export async function getExport(_exportId: string): Promise<MockExportResult> {
  requireMockMode('export')
  throw new ApiError('Not found', 404)
}

export async function listExports(_projectId: string): Promise<MockExportResult[]> {
  requireMockMode('export list')
  return delay([])
}

/* ─── SSE (stretch — PLANNED) ───────────────────────────────────────────── */
// subscribeRunEvents 留作未来接入，当前 mock 模式下未使用。

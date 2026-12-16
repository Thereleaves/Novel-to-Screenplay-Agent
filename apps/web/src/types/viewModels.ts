/**
 * UI View Models
 *
 * These are the types consumed by React pages and components.
 * They are produced by the adapter layer from raw API DTOs (`src/api/types.ts`)
 * or from mock fixtures.
 *
 * Pages MUST NOT import from `src/api/types.ts` or `src/mock/types.ts`
 * directly — they should only use these view model types.
 *
 * The Runtime five-endpoint contracts (structure / spans / review-accept /
 * resume / results) flow through `src/adapters/` and land here as UI shapes;
 * no page touches the raw generated DTO.
 */

/* ─── Project ──────────────────────────────────────────────────────────── */

export interface ProjectVM {
  id: string
  name: string
  targetFormat: string
  status: ProjectStatusVM
  currentVersion: number
  draftSummary?: { sourceHash: string; lines: number; scored: number; legacy: boolean; scoring: boolean }
  latestRunId?: string
  createdAt?: string
  updatedAt?: string
}

export type ProjectStatusVM =
  | 'draft'
  | 'source_uploaded'
  | 'analyzed'
  | 'review_required'
  | 'screenplay_ready'
  | 'exported'
  | 'running'
  | 'pending'
  | 'failed'

/* ─── Source upload ─────────────────────────────────────────────────────── */

export interface SourceUploadResultVM {
  sourceId: string
  documentId: string
  sourceHash: string
  spanCount: number
  chapterCount: number
  charCount: number
  chapters: SourceChapterVM[]
}

export interface SourceChapterVM {
  index: number
  title: string
  startChar: number
  endChar: number
}

/* ─── Agent Run ─────────────────────────────────────────────────────────── */

export interface RunStatusVM {
  runId: string
  projectId: string
  phase: PhaseVM
  task?: TaskVM
  status: RunLifecycleStatusVM
  progress: number // 0.0 – 1.0
  reviewRequired: boolean
  resultArtifactId?: string
  error?: RunErrorVM
}

export type PhaseVM =
  | 'INGEST'
  | 'ANALYZE'
  | 'REVIEW'
  | 'ADAPT'
  | 'DERIVE'
  | 'VERIFY'
  | 'REPAIR'
  | 'EXPORT'

export type TaskVM =
  | 'EXTRACT_STRUCTURE'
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

export type RunLifecycleStatusVM =
  | 'PENDING'
  | 'RUNNING'
  | 'WAITING_REVIEW'
  | 'COMPLETED'
  | 'FAILED'

export interface RunErrorVM {
  code: string
  message: string
  phase: PhaseVM
  task?: TaskVM
  retryable: boolean
  detail?: unknown
}

/* ─── Error / API failure ──────────────────────────────────────────────── */

export interface ApiErrorVM {
  status: number
  message: string
  retryable: boolean
}

/* ─── Review (D2) ──────────────────────────────────────────────────────── */

export type ReviewActionVM = 'CONFIRM' | 'REASSIGN_SPEAKER'

export type ReviewItemStatusVM = 'PENDING' | 'CONFIRMED' | 'DISMISSED'

export type SpeakerTypeVM = 'CHARACTER' | 'INNER_VOICE' | 'NARRATOR' | 'UNKNOWN'

/** Original text evidence — mapped from the canonical `SourceSpan` contract */
export interface SourceSpanVM {
  id: string
  documentId: string
  chapterIndex: number
  paragraphIndex: number
  originalText: string
  normalizedText: string
  /** Display text (defaults to normalizedText) */
  text: string
}

/** Candidate character for speaker reassignment */
export interface ReviewCandidateVM {
  id: string
  canonicalName: string
  roleType: string
  confidence: number | null
}

/** A single pending review item */
export interface ReviewItemVM {
  decisionId: string
  dialogueLineId: string
  sceneId: string
  text: string
  speakerId: string | null
  speakerName: string
  speakerType: SpeakerTypeVM
  confidence: number
  evidenceLevel: string
  reviewStatus: ReviewItemStatusVM
  reviewRequired: boolean
  sourceSpans: SourceSpanVM[]
  candidateCharacters: ReviewCandidateVM[]
  /** True if the current speaker is UNKNOWN — CONFIRM button must be disabled */
  isUnknownSpeaker: boolean
}

/** Result of accepting a review decision — Runtime contract shape */
export interface ReviewAcceptResultVM {
  decisionId: string
  structureArtifactId: string
  runStatus: RunStatusVM
  /** Artifacts invalidated by this replay — non-empty means the UI must refresh */
  staleArtifactIds: string[]
  /** True when the decision idempotently replayed an already-applied decision */
  replayed: boolean
}

/** Paginated / list response for review items */
export interface ReviewItemsVM {
  runId: string
  structureArtifactId: string
  pendingCount: number
  items: ReviewItemVM[]
}

/* ─── Runtime: story structure snapshot (GET /runs/{id}/structure) ──────── */

export interface StructureVM {
  sourceId?: string
  runStatus?: RunStatusVM
  /** Artifact id of the snapshot (from the contract envelope) */
  artifactId: string
  version: number
  schemaVersion: string
  projectId: string
  characters: CharacterVM[]
  scenes: SceneVM[]
  dialogues: DialogueLineVM[]
}

export interface CharacterVM {
  id: string
  /** 正式规范名（对齐 Domain contract） */
  canonical_name: string
  /** 展示用名称（等价于 canonical_name） */
  name: string
  aliases: string[]
  role_type: 'protagonist' | 'supporting' | 'extra'
  traits: string[]
  knowledge: string[]
  confidence: number | null
  review_status: ReviewItemStatusVM
}

export interface BeatVM {
  id: string
  text: string
}

export interface SceneVM {
  id: string
  chapter_id: string
  source_span_ids: string[]
  location: string
  time_of_day: string
  cast_ids: string[]
  summary: string
  beats: BeatVM[]
  boundary_reason: string
  confidence: number
}

export interface DialogueLineVM {
  id: string
  scene_id: string
  speaker_id: string
  speaker_type: SpeakerTypeVM
  text: string
  emotion: string
  cue_before: string
  source_span_ids: string[]
  evidence_level: string
  confidence: number
  review_status: ReviewItemStatusVM
}

/* ─── Runtime: source spans (GET .../sources/{source_id}/spans) ─────────── */

export interface SourceSpansVM {
  sourceId: string
  projectId: string
  spans: SourceSpanVM[]
}

/* ─── Runtime: run results (GET /runs/{id}/results) ─────────────────────── */

export interface ScreenplayVM {
  schema_version: '0.1'
  project_id: string
  version: number
  scenes: ScreenplaySceneVM[]
}

export interface ScreenplaySceneVM {
  id: string
  source_scene_id: string
  cast_ids: string[]
  blocks: ScreenplayBlockVM[]
}

export type ScreenplayBlockTypeVM =
  | 'heading'
  | 'action'
  | 'dialogue'
  | 'voice_over'
  | 'parenthetical'
  | 'transition'

export interface ScreenplayBlockVM {
  id: string
  scene_id: string
  block_type: ScreenplayBlockTypeVM
  line_id: string | null
  speaker_id: string | null
  text: string
  source_span_ids: string[]
  transformation_type: string
  confidence: number | null
  rationale: string | null
}

export interface RolebookSceneEntryVM {
  scene_id: string
  scene_number: number
  goal: string
  location: string
}

export interface RolebookLineVM {
  line_id: string
  scene_id: string
  text: string
  emotion: string
  cue_before: string
}

export interface RolebookVM {
  character_id: string
  character_name: string
  scene_entries: RolebookSceneEntryVM[]
  line_ids: string[]
  lines: RolebookLineVM[]
  version: number
}

export interface ValidationIssueVM {
  code: string
  severity: 'error' | 'warning' | 'info'
  message: string
  scene_id: string | null
  block_id: string | null
  suggestion: string | null
}

export interface ValidationReportVM {
  /** Preserve the backend verdict; absence must not be inferred as a pass. */
  passed?: boolean
  project_id: string
  version: number
  issues: ValidationIssueVM[]
}

/** Unified result of GET /runs/{id}/results — null/empty means "not ready" */
export interface RunResultsVM {
  runStatus: RunStatusVM | null
  screenplay: ScreenplayVM | null
  rolebooks: RolebookVM[]
  validationReport: ValidationReportVM | null
}

/* ─── Runtime: resume (POST /runs/{id}/resume — 202) ────────────────────── */

export interface ResumeResultVM {
  accepted: boolean
  runStatus: RunStatusVM
}

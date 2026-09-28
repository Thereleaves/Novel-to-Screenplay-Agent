/**
 * UI View Models
 *
 * These are the types consumed by React pages and components.
 * They are produced by the adapter layer from raw API DTOs (`src/api/generated.ts`)
 * or from mock fixtures.
 *
 * Pages MUST NOT import from `src/api/generated.ts` or `src/mock/types.ts`
 * directly — they should only use these view model types.
 */

/* ─── Project ──────────────────────────────────────────────────────────── */

export interface ProjectVM {
  id: string
  name: string
  targetFormat: string
  status: ProjectStatusVM
  currentVersion: number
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

/* ─── Source upload ─────────────────────────────────────────────────────── */

export interface SourceUploadResultVM {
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

/** Original text evidence — maps from SourceSpanDTO */
export interface SourceSpanVM {
  id: string
  documentId: string
  chapterIndex: number
  paragraphIndex: number
  originalText: string
  normalizedText: string
  rawCharStart: number
  rawCharEnd: number
  sourceVersion: number
}

/** Candidate character for speaker reassignment */
export interface ReviewCandidateVM {
  id: string
  canonicalName: string
  roleType: string
  confidence: number
}

/** A single pending review item */
export interface ReviewItemVM {
  decisionId: string
  dialogueLineId: string
  sceneId: string
  text: string
  speakerId: string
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

/** Result of accepting a review decision */
export interface ReviewAcceptResultVM {
  success: boolean
  newStructureArtifactId: string
  newVersion: number
  remainingPendingCount: number
  runStatus: RunStatusVM
}

/** Paginated / list response for review items */
export interface ReviewItemsVM {
  runId: string
  structureArtifactId: string
  pendingCount: number
  items: ReviewItemVM[]
}

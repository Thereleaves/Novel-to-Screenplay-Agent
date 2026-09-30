/**
 * API DTO → UI View Model adapters.
 *
 * Rules:
 * - Page components MUST NOT use raw API DTOs. They only use View Models.
 * - All naming conversions (snake_case → camelCase) happen here.
 * - Adapters are pure functions — no side effects, no async.
 * - Missing / null fields get sensible defaults on the VM side.
 */

import type {
  ProjectResponse,
  SourceUploadResponse,
  SourceChapter,
  RunStatusResponse,
  AgentError,
  SourceSpanDTO,
  ReviewItemDTO,
  ReviewCandidateCharacterDTO,
  ReviewItemsResponse,
  ReviewAcceptResponse,
} from '../api/types'
import type {
  ProjectVM,
  ProjectStatusVM,
  SourceUploadResultVM,
  SourceChapterVM,
  RunStatusVM,
  RunErrorVM,
  SourceSpanVM,
  ReviewItemVM,
  ReviewCandidateVM,
  ReviewItemsVM,
  ReviewAcceptResultVM,
} from '../types/viewModels'

/* ─── helpers ───────────────────────────────────────────────────────────── */

function mapProjectStatus(status: string): ProjectStatusVM {
  // Backend uses upper-case with underscores — UI uses lower snake_case
  // (kept consistent with existing MockProjectStatus semantics)
  const map: Record<string, ProjectStatusVM> = {
    DRAFT: 'draft',
    SOURCE_UPLOADED: 'source_uploaded',
    ANALYZED: 'analyzed',
    REVIEW_REQUIRED: 'review_required',
    SCREENPLAY_READY: 'screenplay_ready',
    EXPORTED: 'exported',
  }
  return map[status] ?? 'draft'
}

/* ─── Project ───────────────────────────────────────────────────────────── */

export function toProjectVM(dto: ProjectResponse): ProjectVM {
  return {
    id: dto.id,
    name: dto.name,
    targetFormat: dto.target_format,
    status: mapProjectStatus(dto.status),
    currentVersion: dto.current_version,
  }
}

export function toProjectVMList(dtos: ProjectResponse[]): ProjectVM[] {
  return dtos.map(toProjectVM)
}

/* ─── Source upload ─────────────────────────────────────────────────────── */

export function toSourceChapterVM(dto: SourceChapter): SourceChapterVM {
  return {
    index: dto.index,
    title: dto.title,
    startChar: dto.start_char,
    endChar: dto.end_char,
  }
}

export function toSourceUploadResultVM(dto: SourceUploadResponse): SourceUploadResultVM {
  return {
    documentId: dto.document_id,
    sourceHash: dto.source_hash,
    spanCount: dto.span_count,
    chapterCount: dto.chapter_count,
    charCount: dto.char_count,
    chapters: dto.chapters.map(toSourceChapterVM),
  }
}

/* ─── Run status ────────────────────────────────────────────────────────── */

function toRunErrorVM(dto: AgentError): RunErrorVM {
  return {
    code: dto.code,
    message: dto.message,
    phase: dto.phase,
    task: dto.task ?? undefined,
    retryable: dto.retryable,
    detail: dto.detail,
  }
}

export function toRunStatusVM(dto: RunStatusResponse): RunStatusVM {
  return {
    runId: dto.run_id,
    projectId: dto.project_id,
    phase: dto.phase,
    task: dto.task ?? undefined,
    status: dto.status,
    progress: dto.progress,
    reviewRequired: dto.review_required,
    resultArtifactId: dto.result_artifact_id ?? undefined,
    error: dto.error ? toRunErrorVM(dto.error) : undefined,
  }
}

/* ─── Source Span (D2 Review) ──────────────────────────────────────────── */

export function toSourceSpanVM(dto: SourceSpanDTO): SourceSpanVM {
  return {
    id: dto.id,
    documentId: dto.document_id,
    chapterIndex: dto.chapter_index,
    paragraphIndex: dto.paragraph_index,
    originalText: dto.original_text,
    normalizedText: dto.normalized_text,
    rawCharStart: dto.raw_char_start,
    rawCharEnd: dto.raw_char_end,
    sourceVersion: dto.source_version,
  }
}

export function toSourceSpanVMList(dtos: SourceSpanDTO[]): SourceSpanVM[] {
  return dtos.map(toSourceSpanVM)
}

/* ─── Review Candidate (D2 Review) ─────────────────────────────────────── */

export function toReviewCandidateVM(dto: ReviewCandidateCharacterDTO): ReviewCandidateVM {
  return {
    id: dto.id,
    canonicalName: dto.canonical_name,
    roleType: dto.role_type,
    confidence: dto.confidence,
  }
}

export function toReviewCandidateVMList(dtos: ReviewCandidateCharacterDTO[]): ReviewCandidateVM[] {
  return dtos.map(toReviewCandidateVM)
}

/* ─── Review Item (D2 Review) ──────────────────────────────────────────── */

export function toReviewItemVM(dto: ReviewItemDTO): ReviewItemVM {
  return {
    decisionId: dto.decision_id,
    dialogueLineId: dto.dialogue_line_id,
    sceneId: dto.scene_id,
    text: dto.text,
    speakerId: dto.speaker_id,
    speakerName: dto.speaker_name,
    speakerType: dto.speaker_type,
    confidence: dto.confidence,
    evidenceLevel: dto.evidence_level,
    reviewStatus: dto.review_status,
    reviewRequired: dto.review_required,
    sourceSpans: toSourceSpanVMList(dto.source_spans),
    candidateCharacters: toReviewCandidateVMList(dto.candidate_characters),
    isUnknownSpeaker: dto.speaker_type === 'UNKNOWN',
  }
}

export function toReviewItemVMList(dtos: ReviewItemDTO[]): ReviewItemVM[] {
  return dtos.map(toReviewItemVM)
}

/* ─── Review Items Response (D2 Review) ────────────────────────────────── */

export function toReviewItemsVM(dto: ReviewItemsResponse): ReviewItemsVM {
  return {
    runId: dto.run_id,
    structureArtifactId: dto.structure_artifact_id,
    pendingCount: dto.pending_count,
    items: toReviewItemVMList(dto.items),
  }
}

/* ─── Review Accept Response (D2 Review) ───────────────────────────────── */

export function toReviewAcceptResultVM(dto: ReviewAcceptResponse): ReviewAcceptResultVM {
  return {
    success: dto.success,
    newStructureArtifactId: dto.new_structure_artifact_id,
    newVersion: dto.new_version,
    remainingPendingCount: dto.remaining_pending_count,
    runStatus: toRunStatusVM(dto.run_status),
  }
}

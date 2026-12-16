/**
 * API DTO → UI View Model adapters.
 *
 * Rules:
 * - Page components MUST NOT use raw API DTOs. They only use View Models.
 * - All naming conversions (snake_case → camelCase) happen here.
 * - Adapters are pure functions — no side effects, no async.
 * - Missing / null fields get sensible defaults on the VM side.
 *
 * Runtime five-endpoint contracts (structure / spans / review-accept /
 * resume / results) are converted here from the **generated** DTO types
 * (see @/api/types).  Mock fixtures flow through the same conversion path —
 * client mock branches return the contract DTO shape.
 */

import type {
  ProjectResponse,
  SourceUploadResponse,
  SourceChapter,
  RunStatusResponse,
  AgentError,
  SourceSpan,
  ReviewItemDTO,
  ReviewCandidateCharacterDTO,
  ReviewItemsResponse,
  ReviewAcceptResponse,
  StructureSnapshotResponse,
  SourceSpansResponse,
  RunResultsResponse,
  ResumeResponse,
  Character,
  Scene,
  DialogueLine,
  ScreenplayScene,
  ScreenplayEnvelope,
  RolebookEnvelope,
  ValidationEnvelope,
  ReviewStatus,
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
  StructureVM,
  CharacterVM,
  SceneVM,
  DialogueLineVM,
  SourceSpansVM,
  ScreenplayVM,
  ScreenplaySceneVM,
  ScreenplayBlockTypeVM,
  RolebookVM,
  RolebookSceneEntryVM,
  RolebookLineVM,
  ValidationReportVM,
  ValidationIssueVM,
  RunResultsVM,
  ResumeResultVM,
  ReviewItemStatusVM,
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
    RUNNING: 'running',
    PENDING: 'pending',
    FAILED: 'failed',
  }
  return map[status] ?? 'draft'
}

/**
 * Map generated ReviewStatus to the UI review queue status.
 * NOT_REQUIRED / APPROVED / CORRECTED all mean the item is settled;
 * only PENDING is actionable.  (Backend has no CONFIRMED/DISMISSED states.)
 */
function mapReviewStatus(status: ReviewStatus): ReviewItemStatusVM {
  switch (status) {
    case 'PENDING':
      return 'PENDING'
    case 'NOT_REQUIRED':
    case 'APPROVED':
    case 'CORRECTED':
      return 'CONFIRMED'
  }
}

/* ─── Project ───────────────────────────────────────────────────────────── */

export function toProjectVM(dto: ProjectResponse): ProjectVM {
  return {
    id: dto.id,
    name: dto.name,
    targetFormat: dto.target_format,
    status: mapProjectStatus(dto.status),
    currentVersion: dto.current_version,
    latestRunId: dto.latest_run_id ?? undefined,
    ...(dto.draft_summary && { draftSummary: {
      sourceHash: dto.draft_summary.source_sha256, lines: dto.draft_summary.lines,
      scored: dto.draft_summary.scored, legacy: dto.draft_summary.legacy, scoring: dto.draft_summary.scoring,
    } }),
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
    sourceId: dto.source_id ?? dto.document_id,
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

/* ─── Source Span (canonical contract — six fields, no raw_char_*) ──────── */

export function toSourceSpanVM(dto: SourceSpan): SourceSpanVM {
  return {
    id: dto.id,
    documentId: dto.document_id,
    chapterIndex: dto.chapter_index,
    paragraphIndex: dto.paragraph_index,
    originalText: dto.original_text,
    normalizedText: dto.normalized_text,
    text: dto.normalized_text,
  }
}

export function toSourceSpanVMList(dtos: SourceSpan[]): SourceSpanVM[] {
  return dtos.map(toSourceSpanVM)
}

/* ─── Runtime: GET .../sources/{source_id}/spans ────────────────────────── */

export function toSourceSpansVM(dto: SourceSpansResponse): SourceSpansVM {
  return {
    sourceId: dto.source_id,
    projectId: dto.project_id,
    spans: toSourceSpanVMList(dto.spans ?? []),
  }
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

/* ─── Runtime: POST /runs/{run_id}/reviews/{review_id}/accept ───────────── */

export function toReviewAcceptResultVM(dto: ReviewAcceptResponse): ReviewAcceptResultVM {
  return {
    decisionId: dto.decision_id,
    structureArtifactId: dto.structure_artifact_id,
    runStatus: toRunStatusVM(dto.run_status),
    staleArtifactIds: dto.stale_artifact_ids ?? [],
    replayed: dto.replayed,
  }
}

/* ─── Runtime: GET /runs/{run_id}/structure ─────────────────────────────── */

function toCharacterVM(dto: Character): CharacterVM {
  const canonical = dto.canonical_name
  return {
    id: dto.id,
    canonical_name: canonical,
    name: canonical,
    aliases: dto.aliases ?? [],
    role_type: (dto.role_type as CharacterVM['role_type']) ?? 'supporting',
    traits: dto.traits ?? [],
    // Backend Contract has no knowledge/confidence/review_status per character.
    // Default to an empty knowledge boundary and unknown confidence — the UI must
    // NOT fabricate pending-review items for data the backend doesn't express.
    knowledge: [],
    confidence: null,
    review_status: 'CONFIRMED',
  }
}

function toCharacterVMList(dtos: Character[] | undefined): CharacterVM[] {
  return (dtos ?? []).map(toCharacterVM)
}

function toSceneVM(dto: Scene, _index: number): SceneVM {
  return {
    id: dto.id,
    chapter_id: dto.chapter_id,
    source_span_ids: dto.source_span_ids ?? [],
    location: dto.location ?? '',
    time_of_day: dto.time_of_day ?? '',
    cast_ids: dto.cast_ids ?? [],
    summary: dto.summary,
    // Contract scenes carry beats as plain strings; UI needs stable ids.
    beats: (dto.beats ?? []).map((text, i) => ({ id: `${dto.id}_b${i}`, text })),
    boundary_reason: dto.boundary_reason ?? '',
    confidence: dto.confidence,
  }
}

function toSceneVMList(dtos: Scene[] | undefined): SceneVM[] {
  return (dtos ?? []).map(toSceneVM)
}

function toDialogueLineVM(dto: DialogueLine): DialogueLineVM {
  return {
    id: dto.id,
    scene_id: dto.scene_id,
    speaker_id: dto.speaker_id ?? '',
    speaker_type: dto.speaker_type,
    text: dto.text,
    emotion: dto.emotion ?? '',
    cue_before: dto.cue_before ?? '',
    source_span_ids: dto.source_span_ids ?? [],
    evidence_level: dto.evidence_level,
    confidence: dto.confidence,
    review_status: mapReviewStatus(dto.review_status),
  }
}

function toDialogueLineVMList(dtos: DialogueLine[] | undefined): DialogueLineVM[] {
  return (dtos ?? []).map(toDialogueLineVM)
}

export function toStructureVM(dto: StructureSnapshotResponse): StructureVM {
  return {
    ...(dto.source_id ? { sourceId: dto.source_id } : {}),
    runStatus: toRunStatusVM(dto.run_status),
    artifactId: dto.artifact_id,
    version: dto.version,
    schemaVersion: dto.schema_version,
    projectId: dto.run_status?.project_id ?? '',
    characters: toCharacterVMList(dto.structure?.characters),
    scenes: toSceneVMList(dto.structure?.scenes),
    dialogues: toDialogueLineVMList(dto.structure?.dialogues),
  }
}

/* ─── Runtime: GET /runs/{run_id}/results ───────────────────────────────── */

const screenBlockTypeMap: Record<string, ScreenplayBlockTypeVM> = {
  SCENE_HEADING: 'heading',
  ACTION: 'action',
  DIALOGUE: 'dialogue',
  PARENTHETICAL: 'parenthetical',
  TRANSITION: 'transition',
}

function toScreenplaySceneVM(scene: ScreenplayScene): ScreenplaySceneVM {
  return {
    id: scene.id,
    source_scene_id: scene.source_scene_id,
    cast_ids: scene.cast_ids ?? [],
    blocks: (scene.blocks ?? []).map((b) => ({
      id: b.id,
      scene_id: b.scene_id,
      block_type: screenBlockTypeMap[b.block_type] ?? 'action',
      line_id: b.line_id ?? null,
      speaker_id: b.speaker_id ?? null,
      text: b.text,
      source_span_ids: b.source_span_ids ?? [],
      transformation_type: b.transformation_type,
      confidence: b.confidence ?? null,
      rationale: b.rationale ?? null,
    })),
  }
}

export function toScreenplayVM(envelope: ScreenplayEnvelope): ScreenplayVM {
  const content = envelope.content
  return {
    schema_version: '0.1',
    project_id: content.project_id,
    version: envelope.version,
    scenes: (content.scenes ?? []).map(toScreenplaySceneVM),
  }
}

function toRolebookVM(envelope: RolebookEnvelope): RolebookVM {
  const content = envelope.content
  const scenes = content.scenes ?? []
  const sceneEntries: RolebookSceneEntryVM[] = scenes.map((s) => ({
    scene_id: s.core.scene_id,
    scene_number: s.core.scene_order + 1,
    goal: s.enrichment?.objective ?? '',
    location: s.enrichment?.scene_summary ?? '',
  }))
  const lines: RolebookLineVM[] = scenes.flatMap((s) =>
    (s.core.lines ?? []).map((l) => ({
      line_id: l.line_id,
      scene_id: s.core.scene_id,
      text: l.text,
      emotion: s.enrichment?.emotion ?? '',
      cue_before: l.cue_anchor?.text ?? '',
    })),
  )
  const lineIds: string[] = scenes.flatMap((s) => s.core.line_ids ?? [])
  return {
    character_id: content.character_id,
    // Real character display name is resolved from characters by the page;
    // fall back to the id here so the export panel never renders empty.
    character_name: content.character_id,
    scene_entries: sceneEntries,
    line_ids: lineIds,
    lines,
    version: envelope.version,
  }
}

function toValidationReportVM(envelope: ValidationEnvelope): ValidationReportVM {
  const content = envelope.content
  const issues: ValidationIssueVM[] = (content.issues ?? []).map((i) => ({
    code: i.issue_code,
    severity: (i.severity.toLowerCase() as ValidationIssueVM['severity']) ?? 'info',
    message: i.message,
    scene_id: null,
    block_id: null,
    // Backend has no free-text suggestion; surface repairability when present.
    suggestion: i.repairable ? '可自动修复' : null,
  }))
  return {
    passed: content.passed,
    // Backend ValidationReport has no project_id — keep the VM field for
    // UI-shape compatibility (pages only display issues).
    project_id: '',
    version: envelope.version,
    issues,
  }
}

export function toRunResultsVM(dto: RunResultsResponse): RunResultsVM {
  return {
    runStatus: dto.run_status ? toRunStatusVM(dto.run_status) : null,
    screenplay: dto.screenplay ? toScreenplayVM(asEnvelope<ScreenplayEnvelope>(dto.screenplay, 'screenplay', 'scenes')) : null,
    rolebooks: (dto.rolebooks ?? []).map((item) => toRolebookVM(asEnvelope<RolebookEnvelope>(item, 'rolebook', 'character_id'))),
    validationReport: dto.validation ? toValidationReportVM(asEnvelope<ValidationEnvelope>(dto.validation, 'validation', 'issues')) : null,
  }
}

function asEnvelope<T>(envelope: RunResultsResponse['rolebooks'][number], type: string, key: string): T {
  if (envelope.type !== type || !(key in envelope.content)) {
    throw new Error(`Invalid ${type} artifact envelope`)
  }
  return envelope as T
}

/* ─── Runtime: POST /runs/{run_id}/resume (202) ─────────────────────────── */

export function toResumeResultVM(dto: ResumeResponse): ResumeResultVM {
  return {
    accepted: dto.accepted,
    runStatus: toRunStatusVM(dto.run_status),
  }
}

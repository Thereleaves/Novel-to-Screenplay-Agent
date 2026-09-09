/**
 * Mock / Provisional Types
 *
 * ⚠️  IMPORTANT ⚠️
 *
 * 这些类型是前端 mock-first 开发阶段的临时定义，
 * NOT canonical Domain Contract。
 *
 * 正式类型将从后端 OpenAPI 生成（FastAPI → openapi.json → TypeScript）。
 * 当前字段尽量与 Domain Contract v0.1.2 对齐，
 * 但可能存在漂移，接入真实 API 时需以生成类型为准。
 *
 * 状态：PROVISIONAL / MOCK
 * 目标替换来源：C 提供的 OpenAPI generated client
 */

// ============= Enums =============

export type MockPhase =
  | 'INGEST'
  | 'ANALYZE'
  | 'REVIEW'
  | 'ADAPT'
  | 'DERIVE'
  | 'VERIFY'
  | 'REPAIR'
  | 'EXPORT'

export type MockTask =
  | 'PARSE_DOCUMENT'
  | 'RESOLVE_CHARACTERS'
  | 'SPLIT_SCENES'
  | 'ATTRIBUTE_DIALOGUE'
  | 'ADAPT_SCENE'
  | 'DERIVE_ROLEBOOKS'
  | 'VALIDATE_SCREENPLAY'
  | 'REPAIR_ISSUES'
  | 'GENERATE_EXPORT'

export type MockRunStatus = 'PENDING' | 'RUNNING' | 'WAITING_REVIEW' | 'COMPLETED' | 'FAILED'

export type MockConfidenceLevel = 'high' | 'medium' | 'low'

export type MockEvidenceLevel = 'E1' | 'E2' | 'E3' | 'E4' | 'E5'

export type MockSpeakerType = 'CHARACTER' | 'INNER_VOICE' | 'NARRATOR'

export type MockTransformationType = 'QUOTE' | 'PARAPHRASE' | 'VISUALIZE' | 'COMPRESS' | 'ADDITION'

export type MockBlockType = 'heading' | 'action' | 'dialogue' | 'voice_over'

export type MockReviewStatus = 'PENDING' | 'CONFIRMED' | 'DISMISSED'

export type MockProjectStatus = 'DRAFT' | 'ANALYZED' | 'SCREENPLAY_READY' | 'EXPORTED'

/**
 * P0 支持的修正类型（mock）
 * 正式类型以 Domain Contract 为准
 */
export type MockCorrectionType =
  | 'ALIAS_REMAP'
  | 'REASSIGN_SPEAKER'
  | 'MERGE_SCENE'
  | 'SPLIT_SCENE'
  | 'RENAME_CHARACTER'
  | 'PRESERVE_FORM'
  | 'STYLE_RULE'

export type MockIssueSeverity = 'error' | 'warning' | 'info'

export type MockExportFormat = 'docx' | 'markdown' | 'json'
export type MockExportScope = 'screenplay' | 'rolebook' | 'full'

// ============= Domain-like Objects (MOCK / PROVISIONAL) =============
// 字段尽量与 Domain v0.1.2 对齐：
// - schema_version = "0.1"
// - Character.canonical_name
// - StoryStructure.dialogues
// - ScreenplayBlock.id
// - SourceSpan.original_text / normalized_text

export interface MockProject {
  id: string
  name: string
  target_format: string
  status: MockProjectStatus
  current_version: number
  created_at: string
  updated_at: string
}

export interface MockSourceSpan {
  id: string
  document_id: string
  chapter_index: number
  paragraph_index: number
  /** 原始文本（未标准化） */
  original_text: string
  /** 标准化后文本（统一换行/空白） */
  normalized_text: string
  /** 便于展示的文本（默认使用 normalized_text） */
  text: string
  raw_char_start: number
  raw_char_end: number
  source_version: number
}

export interface MockCharacter {
  id: string
  /** 正式规范名（对齐 Domain v0.1.2） */
  canonical_name: string
  /** 展示用名称（等价于 canonical_name，便于组件使用） */
  name: string
  aliases: string[]
  role_type: 'protagonist' | 'supporting' | 'extra'
  traits: string[]
  knowledge: string[]
  confidence: number
  review_status: MockReviewStatus
}

export interface MockBeat {
  id: string
  text: string
}

export interface MockScene {
  id: string
  chapter_id: string
  source_span_ids: string[]
  location: string
  time_of_day: string
  cast_ids: string[]
  summary: string
  beats: MockBeat[]
  boundary_reason: string
  confidence: number
}

export interface MockDialogueLine {
  id: string
  scene_id: string
  /** CHARACTER 类型的台词 speaker_id 非空（对齐 Domain v0.1.2） */
  speaker_id: string
  speaker_type: MockSpeakerType
  text: string
  emotion: string
  cue_before: string
  source_span_ids: string[]
  evidence_level: MockEvidenceLevel
  confidence: number
  review_status: MockReviewStatus
}

export interface MockScreenplayBlock {
  /** 对齐 Domain v0.1.2: 使用 id 而非 block_id */
  id: string
  scene_id: string
  block_type: MockBlockType
  line_id: string | null
  /** DIALOGUE 类型的 speaker_id 非空 */
  speaker_id: string | null
  text: string
  source_span_ids: string[]
  transformation_type: MockTransformationType
  confidence: number
  /** ADDITION 块必须有 rationale（对齐 Evidence 规则） */
  rationale: string | null
}

export interface MockScreenplayScene {
  id: string
  source_scene_id: string
  cast_ids: string[]
  blocks: MockScreenplayBlock[]
}

export interface MockScreenplay {
  /** 对齐 Domain v0.1.2 */
  schema_version: '0.1'
  project_id: string
  version: number
  scenes: MockScreenplayScene[]
}

export interface MockRolebookSceneEntry {
  scene_id: string
  scene_number: number
  goal: string
  location: string
}

export interface MockRolebookLine {
  line_id: string
  scene_id: string
  text: string
  emotion: string
  cue_before: string
}

export interface MockRolebook {
  character_id: string
  character_name: string
  scene_entries: MockRolebookSceneEntry[]
  line_ids: string[]
  lines: MockRolebookLine[]
  version: number
}

export interface MockAliasRemapPayload {
  alias: string
  from_character_id?: string
  to_character_id: string
}

export interface MockReassignSpeakerPayload {
  dialogue_line_id: string
  from_character_id?: string
  to_character_id: string
}

export interface MockCorrectionRule {
  id: string
  project_id: string
  type: MockCorrectionType
  scope: string
  payload: MockAliasRemapPayload | MockReassignSpeakerPayload
  affected_ids: string[]
  created_by: string
  version: number
}

export interface MockValidationIssue {
  code: string
  severity: MockIssueSeverity
  message: string
  scene_id: string | null
  block_id: string | null
  suggestion: string | null
}

export interface MockValidationReport {
  project_id: string
  version: number
  issues: MockValidationIssue[]
}

/**
 * Mock Run 状态
 *
 * ⚠️ PROVISIONAL — 不代表正式 A2 Agent Contract
 * 正式设计要求 Phase + Task 分离，此处仅用于 mock UI 展示
 * 等 A2 完成、C OpenAPI 更新后，用 generated type 替换
 */
export interface MockRunEvent {
  run_id: string
  phase: MockPhase
  task?: MockTask
  progress: number
  message: string
  pending_review_count: number
  error?: string
}

export interface MockAgentRun {
  run_id: string
  project_id: string
  phase: MockPhase
  task?: MockTask
  status: MockRunStatus
  progress: number
  message: string
  pending_review_count: number
  review_required: boolean
  result_artifact_id: string | null
  error: string | null
  started_at: string
  finished_at: string | null
  token_usage: { input: number; output: number } | null
  latency_ms: number | null
}

// ============= Story Structure (aggregate) =============

export interface MockStoryStructure {
  /** 对齐 Domain v0.1.2 */
  schema_version: '0.1'
  project_id: string
  version: number
  characters: MockCharacter[]
  scenes: MockScene[]
  /** 对齐 Domain v0.1.2: dialogues 而非 dialogue_lines */
  dialogues: MockDialogueLine[]
  source_spans: MockSourceSpan[]
}

// ============= Export (mock) =============

export interface MockExportRequest {
  project_id: string
  format: MockExportFormat
  scope: MockExportScope
  character_id?: string
  include_evidence?: boolean
  include_metadata?: boolean
}

export interface MockExportResult {
  export_id: string
  project_id: string
  format: MockExportFormat
  scope: MockExportScope
  filename: string
  download_url: string
  created_at: string
  size_bytes: number
}

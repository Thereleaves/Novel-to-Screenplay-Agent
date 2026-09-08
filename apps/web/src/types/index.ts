// ============= Enums =============

export type Stage =
  | 'INGEST'
  | 'ANALYZE'
  | 'REVIEW'
  | 'ADAPT'
  | 'DERIVE'
  | 'VERIFY'
  | 'REPAIR'
  | 'EXPORT'

export type RunStatus = 'PENDING' | 'RUNNING' | 'AWAITING_REVIEW' | 'SUCCEEDED' | 'FAILED'

export type ConfidenceLevel = 'high' | 'medium' | 'low'

export type EvidenceLevel = 'E1' | 'E2' | 'E3' | 'E4' | 'E5'

export type SpeakerType = 'CHARACTER' | 'INNER_VOICE' | 'NARRATOR'

export type TransformationType = 'QUOTE' | 'PARAPHRASE' | 'VISUALIZE' | 'COMPRESS' | 'ADDITION'

export type BlockType = 'heading' | 'action' | 'dialogue' | 'voice_over'

export type ReviewStatus = 'PENDING' | 'CONFIRMED' | 'DISMISSED'

export type ProjectStatus = 'DRAFT' | 'ANALYZED' | 'SCREENPLAY_READY' | 'EXPORTED'

export type CorrectionType =
  | 'MERGE_CHARACTER'
  | 'REASSIGN_SPEAKER'
  | 'MERGE_SCENE'
  | 'SPLIT_SCENE'
  | 'RENAME_CHARACTER'
  | 'UPDATE_ALIAS'
  | 'PRESERVE_FORM'
  | 'STYLE_RULE'

export type IssueSeverity = 'error' | 'warning' | 'info'

export type ExportFormat = 'docx' | 'markdown' | 'json'

export type ExportScope = 'screenplay' | 'rolebook' | 'full'

export interface ExportRequest {
  project_id: string
  format: ExportFormat
  scope: ExportScope
  character_id?: string
  include_evidence?: boolean
  include_metadata?: boolean
}

export interface ExportResult {
  export_id: string
  project_id: string
  format: ExportFormat
  scope: ExportScope
  filename: string
  download_url: string
  created_at: string
  size_bytes: number
}

// ============= Domain Objects =============

export interface Project {
  id: string
  name: string
  target_format: string
  status: ProjectStatus
  current_version: number
  created_at: string
  updated_at: string
}

export interface SourceSpan {
  id: string
  document_id: string
  chapter_index: number
  paragraph_index: number
  text: string
  char_start: number
  char_end: number
  source_version: number
}

export interface Character {
  id: string
  name: string
  aliases: string[]
  role_type: 'protagonist' | 'supporting' | 'extra'
  traits: string[]
  knowledge: string[]
  confidence: number
  review_status: ReviewStatus
}

export interface Beat {
  id: string
  text: string
}

export interface Scene {
  id: string
  chapter_id: string
  source_span_ids: string[]
  location: string
  time_of_day: string
  cast_ids: string[]
  summary: string
  beats: Beat[]
  boundary_reason: string
  confidence: number
}

export interface DialogueLine {
  id: string
  scene_id: string
  speaker_id: string
  speaker_type: SpeakerType
  text: string
  emotion: string
  cue_before: string
  source_span_ids: string[]
  evidence_level: EvidenceLevel
  confidence: number
  review_status: ReviewStatus
}

export interface ScreenplayBlock {
  block_id: string
  scene_id: string
  block_type: BlockType
  line_id: string | null
  speaker_id: string | null
  text: string
  source_span_ids: string[]
  transformation_type: TransformationType
  confidence: number
  rationale: string | null
}

export interface ScreenplayScene {
  id: string
  source_scene_id: string
  cast_ids: string[]
  blocks: ScreenplayBlock[]
}

export interface Screenplay {
  schema_version: string
  project_id: string
  version: number
  scenes: ScreenplayScene[]
}

export interface RolebookSceneEntry {
  scene_id: string
  scene_number: number
  goal: string
  location: string
}

export interface RolebookLine {
  line_id: string
  scene_id: string
  text: string
  emotion: string
  cue_before: string
}

export interface Rolebook {
  character_id: string
  character_name: string
  scene_entries: RolebookSceneEntry[]
  line_ids: string[]
  lines: RolebookLine[]
  version: number
}

export interface CorrectionRule {
  id: string
  project_id: string
  type: CorrectionType
  scope: string
  payload: Record<string, unknown>
  affected_ids: string[]
  created_by: string
  version: number
}

export interface ValidationIssue {
  code: string
  severity: IssueSeverity
  message: string
  scene_id: string | null
  block_id: string | null
  suggestion: string | null
}

export interface ValidationReport {
  project_id: string
  version: number
  issues: ValidationIssue[]
}

export interface RunEvent {
  run_id: string
  stage: Stage
  progress: number
  message: string
  pending_review_count: number
  error?: string
}

export interface AgentRun {
  id: string
  project_id: string
  stage: Stage
  status: RunStatus
  progress: number
  message: string
  pending_review_count: number
  error: string | null
  started_at: string
  finished_at: string | null
  token_usage: { input: number; output: number } | null
  latency_ms: number | null
}

// ============= Story Structure (aggregate) =============

export interface StoryStructure {
  schema_version: string
  project_id: string
  version: number
  characters: Character[]
  scenes: Scene[]
  dialogue_lines: DialogueLine[]
  source_spans: SourceSpan[]
}

/** Separate experimental transport. Never use production mocks or persist tokens. */
import { validateSourceChecks, type ChapterSourceChecks } from '@/utils/chapterSourceChecks'
export interface ChapterConnection {
  native?: boolean
  token?: string
  project: string
  run: string
  source: string
}
export interface ChapterDiagnostic {
  project_id: string
  run_id: string
  source_sha256: string
  revision: number
  checkpoint_status: string
  accepted_chapters: number
  execution_state: 'CLAIMED' | 'IDLE'
  worker_liveness: 'UNKNOWN'
  automatic_retry_allowed: false
  active_request: { request_id: string; command_sha256: string } | null
}

export interface ChapterCharacter { id: string; canonical_name: string; aliases?: string[]; traits?: string[] }
export interface ChapterLine {
  id: string; text: string; speaker_id: string | null; speaker_type: string; review_status: string
  // Older readbacks may lack this; literal comparison must then show UNKNOWN.
  scene_id?: string; source_span_ids?: string[]
}
export interface ChapterScene {
  beats?: string[]; cast_ids?: string[]; summary?: string
  id: string; chapter_id: string; source_span_ids: string[]; location: string | null
  time_of_day: 'DAWN' | 'DAY' | 'DUSK' | 'NIGHT' | 'UNKNOWN' | null
}
export interface ChapterStory { characters: ChapterCharacter[]; dialogues: ChapterLine[]; scenes?: ChapterScene[] }
export interface ChapterUnits {
  version: 'paragraph-boundaries-v1'; max_unit_chars: number
  accepted_units: number; current_unit_index: number | null
  units: { chapter_id: string; chapter_index: number; part_index: number; part_count: number
    source_span_ids: string[]; normalized_chars: number }[]
}
export interface ChapterSnapshot {
  structure_source_checks?: ChapterSourceChecks
  scene_beat_reviews?: { before_structure_sha256: string; after_structure_sha256: string
    decision: { scene_id: string; beat_index: number; before: string; span_id: string; quote: string; reason: string } }[]
  entity_identity_reviews?: { unit_index: number; receipt: { version: number; semantic_verification: string
    decision: { review_id: string; local_character_id: string; target_character_id: string | null
      reason: string; citations: { span_id: string; quote: string }[] } } }[]
  scene_metadata_reviews?: { unit_index: number; before_value: string | string[] | null; decision: {
    scene_id: string; field: 'location' | 'time_of_day'; value: string | null; reason: string
    citations: { span_id: string; quote: string }[]; continuation_scene_id: string | null
  } | {
    scene_id: string; field: 'cast_ids'; value: string[]; expected_cast_ids: string[]
    citations: { span_id: string; quote: string }[]; reason: string; reviewer: 'AGENT' | 'HUMAN'
  } }[]
  analysis_units?: ChapterUnits
  generation_outcome?: 'READY_CANDIDATE' | 'FAILED' | 'BLOCKED_REVIEW' | null
  project_id: string; run_id: string; source_sha256: string; status: string
  chapter_count: number; accepted_chapters: number; error: string | null; publication_allowed: false
  accepted_structure: ChapterStory
  candidate: null | {
    pending_review_ids: string[]
    structure_review_snapshot: object | null
    structure_core: { structure?: ChapterStory; pending_review_ids: string[]; unresolved: { kind: string; mention: string; span_ids?: string[]; candidates?: string[]; reason?: string }[] }
    story_structure: ChapterStory | null
  }
}
export interface ChapterState {
  required_generation_reviews?: Record<string, unknown>
  local_review?: { line_sha256: Record<string, string>; profile_sha256: string; profile_locked: boolean }
  performance_review?: {
    project_id: string; run_id: string; source_sha256: string; revision: number
    reviewer: 'AGENT' | 'HUMAN'; reason: string
    roles: { character_id: string; original_name: string; label: string; reason: string }[]
    actions: { block_id: string; before: string; scene_id: string; text: string | null
      note: string; citations: { span_id: string; quote: string }[] }[]
  }
  reading_review?: {
    project_id: string; run_id: string; source_sha256: string; revision: number
    reviewer: 'AGENT' | 'HUMAN'; reason: string
    splits: { block_id: string; before: string; span_id: string; quote: string
      parts: { kind: '背景说明' | '本场动作'; text: string }[] }[]
    inner_owners: { line_id: string; before: string; character_id: string; span_id: string; quote: string }[]
  }
  continuation_source?: {
    kind: 'REVIEWED_CONTINUATION_FILE'; read_only: true; model_calls: 0
    checkpoint_persisted: false; human_signoff: false; semantic_approval: false
    run_id: string; response_count: number
    report_sha256: string; result_sha256: string; inputs_sha256: string
    reviews: { status: string; published: false; human_signoff: false; semantic_approval: false
      literal_audit: { status: string }; decisions: { source_span_id: string; omitted: string; decision: string }[] }[]
  }
  generation_source?: {
    kind: 'ONLINE_GENERATION_FILE'; read_only: true; model_calls: 0
    checkpoint_persisted: false; human_signoff: false; generation_outcome: 'READY_CANDIDATE'
    generation_run_id: string; parent_run_id: string; original_http_requests: number
    report_sha256: string; result_sha256: string; inputs_sha256: string; response_count: number
  }
  replay_source?: {
    kind: 'OFFLINE_REAL_RESPONSE_REPLAY'; read_only: true; model_calls: 0
    checkpoint_persisted: false; human_signoff: false; original_online_outcome: 'FAILED'
    original_run_id: string; report_sha256: string; result_sha256: string; inputs_sha256: string
    response_count: number
  }
  proposal_decisions_enabled?: boolean
  reviewed_version?: { version_id: string; decision_id: string; context_sha256: string
    parent_revision: number; reviewer: string; reason: string; human_identity_verified: false }
  generation_progress?: { profile_known: boolean; cached_scene_count: number; total_scene_count: number
    publication_allowed: false; automatic_retry_allowed: false }
  generation_result?: { outcome: string; failed_scene_id?: string | null; error_code?: string | null; candidate: Record<string, unknown> | null } | null
  revision: number; snapshot: ChapterSnapshot
  source_spans?: { id: string; original_text: string; normalized_text?: string
    document_id?: string; chapter_index?: number; paragraph_index?: number }[]
}
export type ChapterAction = 'analyze' | 'continue' | 'review_structure' | 'review_dialogue' | 'review_dialogue_form' | 'review_dialogue_source_text' | 'review_missing_excerpt' | 'review_character_profiles' | 'review_scene_metadata' | 'review_entity_identity' | 'review_scene_beat' | 'review_scene_partition' | 'enable_source_checks' | 'review_source_checks' | 'accept' | 'generate'
export interface ChapterCommand {
  request_id: string; source_sha256: string; expected_revision: number
  action: ChapterAction; arguments: Record<string, unknown>
}
export interface ChapterReply extends ChapterState { status: 'SUCCEEDED' | 'FAILED' | 'CANCELLED' | 'INTERRUPTED' }

function validStory(value: ChapterStory | null): boolean {
  return !!value && Array.isArray(value.characters) && value.characters.every(c => c
    && typeof c.id === 'string' && typeof c.canonical_name === 'string'
    && (c.traits === undefined || (Array.isArray(c.traits) && c.traits.every(t => typeof t === 'string')))
    && (c.aliases === undefined || (Array.isArray(c.aliases) && c.aliases.every(a => typeof a === 'string'))))
    && Array.isArray(value.dialogues) && value.dialogues.every(line => line
      && typeof line.id === 'string' && typeof line.text === 'string'
      && (line.source_span_ids === undefined || (Array.isArray(line.source_span_ids) && line.source_span_ids.every(id => typeof id === 'string')))
      && (line.speaker_id === null || typeof line.speaker_id === 'string')
      && ['CHARACTER', 'NARRATOR', 'INNER_VOICE', 'UNKNOWN'].includes(line.speaker_type)
      && typeof line.review_status === 'string')
    && (value.scenes === undefined || (Array.isArray(value.scenes) && value.scenes.every(s => s
      && typeof s.id === 'string' && typeof s.chapter_id === 'string'
      && (s.cast_ids === undefined || (Array.isArray(s.cast_ids) && s.cast_ids.every(id => typeof id === 'string')))
      && (s.beats === undefined || (Array.isArray(s.beats) && s.beats.every(b => typeof b === 'string')))
      && (s.location === null || typeof s.location === 'string')
      && (s.time_of_day === null || ['DAWN', 'DAY', 'DUSK', 'NIGHT', 'UNKNOWN'].includes(s.time_of_day))
      && Array.isArray(s.source_span_ids) && s.source_span_ids.length > 0
      && s.source_span_ids.every(id => typeof id === 'string'))))
}

function validateAnalysisUnits(snapshot: ChapterSnapshot) {
  const plan = snapshot.analysis_units
  if (plan === undefined) return
  const reject = () => { throw new Error('章内分段计划无法验证，请重新读取；禁止按此计划推进。') }
  if (!plan || plan.version !== 'paragraph-boundaries-v1' || !Number.isInteger(plan.max_unit_chars)
    || plan.max_unit_chars < 1 || !Array.isArray(plan.units) || !plan.units.length
    || !Number.isInteger(plan.accepted_units) || plan.accepted_units < 0 || plan.accepted_units > plan.units.length
    || plan.current_unit_index !== (plan.accepted_units < plan.units.length ? plan.accepted_units : null)) reject()
  const ids = new Set<string>()
  let chapters = 0, acceptedChapters = 0
  for (let i = 0; i < plan.units.length; i++) {
    const unit = plan.units[i], previous = plan.units[i - 1]
    if (!unit || !Number.isInteger(unit.chapter_index) || unit.chapter_index < 0
      || !Number.isInteger(unit.part_index) || unit.part_index < 0
      || !Number.isInteger(unit.part_count) || unit.part_count < 1 || unit.part_index >= unit.part_count
      || !Number.isInteger(unit.normalized_chars) || unit.normalized_chars < 0 || unit.normalized_chars > plan.max_unit_chars
      || !Array.isArray(unit.source_span_ids) || !unit.source_span_ids.length
      || !unit.source_span_ids.every(id => typeof id === 'string' && !!id)) reject()
    if (!previous || previous.chapter_index !== unit.chapter_index) {
      if (unit.part_index !== 0 || (previous && (previous.chapter_index >= unit.chapter_index
        || previous.part_index !== previous.part_count - 1))) reject()
      chapters++
    } else if (unit.part_index !== previous.part_index + 1 || unit.part_count !== previous.part_count) reject()
    const base = `chapter:${snapshot.project_id}:${String(unit.chapter_index + 1).padStart(4, '0')}`
    if (unit.chapter_id !== (unit.part_count === 1 ? base : `${base}:part:${String(unit.part_index + 1).padStart(4, '0')}`)) reject()
    for (const id of unit.source_span_ids) { if (ids.has(id)) reject(); ids.add(id) }
    if (i < plan.accepted_units && unit.part_index === unit.part_count - 1) acceptedChapters++
  }
  const last = plan.units[plan.units.length - 1]
  if (last.part_index !== last.part_count - 1 || chapters !== snapshot.chapter_count
    || acceptedChapters !== snapshot.accepted_chapters) reject()
}

function validateChapterState(value: ChapterState, connection: ChapterConnection): ChapterState {
  const snapshot = value?.snapshot
  const candidate = snapshot?.candidate
  if (!snapshot || !Number.isInteger(value.revision) || value.revision < 1
    || snapshot.project_id !== connection.project || snapshot.run_id !== connection.run
    || snapshot.source_sha256 !== connection.source || snapshot.publication_allowed !== false
    || !['PENDING', 'RUNNING', 'FAILED', 'WAITING_REVIEW', 'COMPLETE_ANALYSIS'].includes(snapshot.status)
    || !Number.isInteger(snapshot.chapter_count) || snapshot.chapter_count < 1
    || !Number.isInteger(snapshot.accepted_chapters) || snapshot.accepted_chapters < 0
    || snapshot.accepted_chapters > snapshot.chapter_count
    || !(snapshot.error === null || typeof snapshot.error === 'string')
    || !validStory(snapshot.accepted_structure)
    || !(candidate === null || (candidate && Array.isArray(candidate.pending_review_ids)
      && candidate.pending_review_ids.every(id => typeof id === 'string')
      && Array.isArray(candidate.structure_core?.pending_review_ids)
      && candidate.structure_core.pending_review_ids.every(id => typeof id === 'string')
      && Array.isArray(candidate.structure_core.unresolved)
      && (candidate.structure_core.structure === undefined || validStory(candidate.structure_core.structure))
      && candidate.structure_core.unresolved.every(item => item && typeof item.kind === 'string' && typeof item.mention === 'string')
      && (candidate.structure_review_snapshot === null || typeof candidate.structure_review_snapshot === 'object')
      && (candidate.story_structure === null || validStory(candidate.story_structure))))) {
    throw new Error('章节响应无法验证，请重新读取；禁止根据此响应推进。')
  }
  const local = value.local_review
  const hash = (v: unknown) => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v)
  if (local !== undefined && (!local || !hash(local.profile_sha256) || typeof local.profile_locked !== 'boolean'
    || !local.line_sha256 || typeof local.line_sha256 !== 'object' || Array.isArray(local.line_sha256)
    || !Object.values(local.line_sha256).every(hash))) throw new Error('原文纠错绑定无效，请重新读取。')
  validateAnalysisUnits(snapshot)
  validateSourceChecks(snapshot.structure_source_checks, snapshot.analysis_units?.accepted_units ?? snapshot.accepted_chapters)
  const beats = snapshot.scene_beat_reviews
  if (beats !== undefined && (!Array.isArray(beats) || !beats.length || !beats.every((r, i) => r
    && /^[a-f0-9]{64}$/.test(r.before_structure_sha256) && /^[a-f0-9]{64}$/.test(r.after_structure_sha256)
    && (i === 0 || r.before_structure_sha256 === beats[i - 1].after_structure_sha256)
    && r.decision && Number.isInteger(r.decision.beat_index) && r.decision.beat_index >= 0
    && ['scene_id', 'before', 'span_id', 'quote', 'reason'].every(k =>
      typeof r.decision[k as keyof typeof r.decision] === 'string'
      && String(r.decision[k as keyof typeof r.decision]).trim())
    && snapshot.accepted_structure.scenes?.some(s => s.id === r.decision.scene_id
      && s.source_span_ids.includes(r.decision.span_id) && r.decision.beat_index < (s.beats?.length ?? 0))))) {
    throw new Error('场景要点复核记录无法验证，请重新读取；禁止推进。')
  }
  const identities = snapshot.entity_identity_reviews
  const currentUnit = snapshot.analysis_units?.accepted_units ?? snapshot.accepted_chapters
  if (identities !== undefined && (!Array.isArray(identities) || !identities.every((r, i) => r
    && Number.isInteger(r.unit_index) && r.unit_index >= 0 && r.unit_index <= currentUnit
    && (i === 0 || r.unit_index > identities[i - 1].unit_index)
    && r.receipt?.semantic_verification === 'EXPLICIT_REVIEWER_JUDGMENT'
    && r.receipt.decision && ['review_id', 'local_character_id', 'reason'].every(k =>
      typeof r.receipt.decision[k as keyof typeof r.receipt.decision] === 'string'
      && String(r.receipt.decision[k as keyof typeof r.receipt.decision]).trim())
    && ((r.receipt.version === 1 && snapshot.accepted_structure.characters.some(c => c.id === r.receipt.decision.target_character_id))
      || (r.receipt.version === 2 && r.receipt.decision.target_character_id === null))
    && Array.isArray(r.receipt.decision.citations) && r.receipt.decision.citations.length > 0
    && r.receipt.decision.citations.length <= 8 && r.receipt.decision.citations.every(c => c
      && typeof c.span_id === 'string' && !!c.span_id && typeof c.quote === 'string' && !!c.quote.trim())))) {
    throw new Error('人物身份复核记录无法验证，请重新读取；禁止推进。')
  }
  const reviews = snapshot.scene_metadata_reviews
  const ids = (v: unknown): v is string[] => Array.isArray(v) && v.length <= 200
    && v.every(x => typeof x === 'string' && !!x.trim() && x.length <= 200) && new Set(v).size === v.length
  if (reviews !== undefined && (!Array.isArray(reviews) || !reviews.every((r, index) => r
    && Number.isInteger(r.unit_index) && r.unit_index >= 0 && (index === 0 || r.unit_index >= reviews[index - 1].unit_index)
    && r.decision && typeof r.decision.scene_id === 'string'
    && (r.decision.field === 'cast_ids'
      ? ids(r.before_value) && ids(r.decision.value) && ids(r.decision.expected_cast_ids)
        && JSON.stringify(r.before_value) === JSON.stringify(r.decision.expected_cast_ids)
        && ['AGENT', 'HUMAN'].includes(r.decision.reviewer)
        && Array.isArray(r.decision.citations) && r.decision.citations.length > 0 && r.decision.citations.length <= 8
      : ['location', 'time_of_day'].includes(r.decision.field)
        && (r.before_value === null || typeof r.before_value === 'string')
        && (r.decision.value === null || typeof r.decision.value === 'string')
        && (r.decision.continuation_scene_id === null || typeof r.decision.continuation_scene_id === 'string'))
    && typeof r.decision.reason === 'string' && !!r.decision.reason.trim()
    && Array.isArray(r.decision.citations) && r.decision.citations.every(c => c
      && typeof c.span_id === 'string' && typeof c.quote === 'string')))) {
    throw new Error('场景信息复核记录无法验证，请重新读取；禁止推进。')
  }
  return value
}

// The native full-text bridge authenticates upstream on the server.
function chapterHeaders(connection: ChapterConnection): Record<string, string> {
  if (connection.native) return {}
  if (!connection.token || !/^[\x20-\x7e]{32,}$/.test(connection.token)) {
    throw new Error('请填写有效访问令牌。')
  }
  return { 'X-Chapter-Token': connection.token }
}

async function chapterRequest(connection: ChapterConnection, suffix: string, init: RequestInit, signal?: AbortSignal) {
  if (!connection.project.trim() || !connection.run.trim() || !/^[a-f0-9]{64}$/.test(connection.source)) {
    throw new Error('请先完成连接信息与原文摘要。')
  }
  const path = `${connection.native ? '/api/fulltext' : '/experimental/chapters'}/${encodeURIComponent(connection.project)}/${encodeURIComponent(connection.run)}`
  const response = await fetch(path + suffix, { ...init, signal, credentials: 'omit', cache: 'no-store',
    redirect: 'error', headers: { ...chapterHeaders(connection), 'Content-Type': 'application/json' } })
  if (response.status === 401 && !connection.native) throw new Error('访问令牌无效。')
  if (!response.ok) throw new Error(response.status === 409
    ? '版本、占用或请求冲突：请重新读取，禁止自动重试。'
    : response.status === 503 ? '实验模型或存储不可用；请核对配置，未自动重试。'
    : '实验操作未获确认；请重新读取核对状态。')
  try { return await response.json() } catch { throw new Error('响应无法读取；请核对状态，不要假定操作失败或成功。') }
}

export async function readChapterState(connection: ChapterConnection, signal?: AbortSignal): Promise<ChapterState> {
  const result = validateChapterState(await chapterRequest(connection, `?source_sha256=${connection.source}`, {}, signal), connection)
  if (!Array.isArray(result.source_spans) || result.source_spans.length === 0
    || !result.source_spans.every(span => span && typeof span.id === 'string' && typeof span.original_text === 'string')) {
    throw new Error('缺少可核对的原文，未开放复核操作。')
  }
  if (result.snapshot.analysis_units && JSON.stringify(result.snapshot.analysis_units.units.flatMap(u => u.source_span_ids))
    !== JSON.stringify(result.source_spans.map(s => s.id))) {
    throw new Error('章内分段计划未按顺序完整覆盖原文；禁止推进。')
  }
  const generation = result.generation_result
  const progress = result.generation_progress
  if (progress !== undefined && (!progress || typeof progress.profile_known !== 'boolean'
    || !Number.isInteger(progress.cached_scene_count) || !Number.isInteger(progress.total_scene_count)
    || progress.cached_scene_count < 0 || progress.total_scene_count < progress.cached_scene_count
    || progress.publication_allowed !== false || progress.automatic_retry_allowed !== false
    || (!progress.profile_known && progress.cached_scene_count !== 0))) {
    throw new Error('场景保存进度无法验证，请重新读取；禁止按此进度续跑。')
  }
  if (result.snapshot.generation_outcome && (!generation || generation.outcome !== result.snapshot.generation_outcome
    || (generation.outcome === 'READY_CANDIDATE' ? !generation.candidate || typeof generation.candidate !== 'object'
      : generation.candidate !== null))) {
    throw new Error('生成结果与保存状态不一致，请重新读取。')
  }
  return result
}

export async function readChapterQuality(connection: ChapterConnection, signal?: AbortSignal): Promise<unknown> {
  return chapterRequest(connection, `/quality?source_sha256=${connection.source}`, {}, signal)
}

export async function readChapterProposal(connection: ChapterConnection, signal?: AbortSignal): Promise<unknown> {
  return chapterRequest(connection, `/proposal?source_sha256=${connection.source}`, {}, signal)
}

export async function readProposalReview(connection: ChapterConnection, signal?: AbortSignal): Promise<unknown> {
  return chapterRequest(connection, `/proposal/review-context?source_sha256=${connection.source}`, {}, signal)
}

export async function submitProposalDecision(connection: ChapterConnection, body: Record<string, unknown>,
  signal?: AbortSignal): Promise<unknown> {
  return chapterRequest(connection, '/proposal/decisions', { method: 'POST', body: JSON.stringify(body) }, signal)
}

export async function sendChapterCommand(connection: ChapterConnection, command: ChapterCommand,
  signal?: AbortSignal): Promise<ChapterReply> {
  if (command.source_sha256 !== connection.source) throw new Error('命令原文绑定不一致。')
  const reply = await chapterRequest(connection, '/commands', { method: 'POST', body: JSON.stringify(command) }, signal)
  validateChapterState(reply, connection)
  if (!['SUCCEEDED', 'FAILED', 'CANCELLED', 'INTERRUPTED'].includes(reply.status)
    || reply.revision !== command.expected_revision + 1) {
    throw new Error('命令回执无法验证，请重新读取。')
  }
  return reply
}

export async function importChapterText(connection: ChapterConnection, text: string, requestId: string,
  signal?: AbortSignal, splitLongChapters = false, maxChars = 6000): Promise<{ source: string; chapters: number; revision: number; units?: number }> {
  if (!connection.project.trim() || !connection.run.trim() || !text.trim() || text.length > 200000) {
    throw new Error('请填写项目、运行和不超过20万字符的原文。')
  }
  const path = `/experimental/chapters/${encodeURIComponent(connection.project)}/${encodeURIComponent(connection.run)}/source-text`
  const response = await fetch(path, { method: 'PUT',
    headers: { ...chapterHeaders(connection), 'Content-Type': 'application/json' },
    body: JSON.stringify({ request_id: requestId, text, ...(splitLongChapters ? { split_long_chapters: true, ...(maxChars === 6000 ? {} : { max_chapter_chars: maxChars }) } : {}) }), signal,
    credentials: 'omit', cache: 'no-store', redirect: 'error',
  })
  if (!response.ok) {
    if (response.status === 401) throw new Error('访问令牌无效。')
    if (response.status === 422) {
      let code: unknown
      try { code = (await response.json())?.detail } catch { /* Never display arbitrary response text. */ }
      if (code === 'CHAPTER_ATOMIC_GROUP_TOO_LARGE') throw new Error('单段或跨段引语超过处理预算；请人工整理合理段落/引语边界后用新运行导入，未截断或调用模型。')
      if (code === 'CHAPTER_QUOTE_BOUNDARY_AMBIGUOUS') throw new Error('长章引号未闭合或配对不明，无法安全分段；请检查原文，未截断或调用模型。')
      if (code === 'CHAPTER_TOO_LARGE_FOR_EXPERIMENT') throw new Error('章节超过处理预算；可显式启用“按段落拆分长章”后重新导入，未截断或调用模型。')
    }
    throw new Error(response.status === 409 ? '运行已存在或请求冲突，未覆盖原文；请读取已有状态。'
      : response.status === 422 ? '原文无法导入：请检查空文本、章节长度及段落数量；不会自动截断。'
      : '原文保存未获确认；请核对连接后重试，不会自动调用模型。')
  }
  let data
  try { data = await response.json() } catch { throw new Error('原文保存响应无法读取，请勿认为已成功。') }
  const snapshot = data?.snapshot
  if (!snapshot || snapshot.project_id !== connection.project || snapshot.run_id !== connection.run
    || !/^[a-f0-9]{64}$/.test(snapshot.source_sha256) || !Number.isInteger(snapshot.chapter_count)
    || snapshot.chapter_count < 1 || data.revision !== 1 || snapshot.accepted_chapters !== 0
    || snapshot.publication_allowed !== false) {
    throw new Error('导入响应绑定不一致，请读取运行核对；未自动继续。')
  }
  validateAnalysisUnits(snapshot)
  if (splitLongChapters !== !!snapshot.analysis_units || (splitLongChapters && snapshot.analysis_units?.max_unit_chars !== maxChars)) throw new Error('导入分段选项与保存计划不一致，请核对运行。')
  return { source: snapshot.source_sha256, chapters: snapshot.chapter_count, revision: data.revision,
    ...(snapshot.analysis_units ? { units: snapshot.analysis_units.units.length } : {}) }
}

export async function readChapterDiagnostic(connection: ChapterConnection, signal?: AbortSignal): Promise<ChapterDiagnostic> {
  if (!connection.project.trim() || !connection.run.trim() || !/^[a-f0-9]{64}$/.test(connection.source)) {
    throw new Error('请填写项目、运行、64位原文摘要。')
  }
  const path = `${connection.native ? '/api/fulltext' : '/experimental/chapters'}/${encodeURIComponent(connection.project)}/${encodeURIComponent(connection.run)}/diagnostic`
  const response = await fetch(`${path}?source_sha256=${connection.source}`, {
    headers: chapterHeaders(connection), signal,
    credentials: 'omit', cache: 'no-store', redirect: 'error',
  })
  if (!response.ok) {
    const messages: Record<number, string> = {
      401: '访问令牌无效。', 404: '实验接口未启用或运行不存在。',
      409: '原文绑定或版本冲突，请核对连接信息。', 422: '实验状态或参数无法验证。',
      503: '实验存储暂不可用。',
    }
    throw new Error(messages[response.status] ?? '实验请求失败；未自动重试。')
  }
  let data: ChapterDiagnostic
  try {
    data = await response.json() as ChapterDiagnostic
  } catch {
    throw new Error('实验响应无法读取；未自动重试。')
  }
  if (!data || data.project_id !== connection.project || data.run_id !== connection.run
    || data.source_sha256 !== connection.source || !Number.isInteger(data.revision) || data.revision < 1
    || !Number.isInteger(data.accepted_chapters) || data.accepted_chapters < 0
    || !['PENDING', 'RUNNING', 'FAILED', 'COMPLETE_ANALYSIS', 'WAITING_REVIEW'].includes(data.checkpoint_status)
    || !['CLAIMED', 'IDLE'].includes(data.execution_state) || data.worker_liveness !== 'UNKNOWN'
    || data.automatic_retry_allowed !== false
    || (data.execution_state === 'CLAIMED' ? typeof data.active_request?.request_id !== 'string' : data.active_request !== null)) {
    throw new Error('实验响应不符合契约，未显示不可信状态。')
  }
  return data
}

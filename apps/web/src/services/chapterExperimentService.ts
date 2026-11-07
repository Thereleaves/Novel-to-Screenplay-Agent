/** Separate experimental transport. Never use production mocks or persist tokens. */
export interface ChapterConnection {
  project: string
  run: string
  source: string
  token: string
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

export interface ChapterCharacter { id: string; canonical_name: string }
export interface ChapterLine {
  id: string; text: string; speaker_id: string | null; speaker_type: string; review_status: string
  // Older readbacks may lack this; literal comparison must then show UNKNOWN.
  scene_id?: string
}
export interface ChapterStory { characters: ChapterCharacter[]; dialogues: ChapterLine[] }
export interface ChapterSnapshot {
  generation_outcome?: 'READY_CANDIDATE' | 'FAILED' | 'BLOCKED_REVIEW' | null
  project_id: string; run_id: string; source_sha256: string; status: string
  chapter_count: number; accepted_chapters: number; error: string | null; publication_allowed: false
  accepted_structure: ChapterStory
  candidate: null | {
    pending_review_ids: string[]
    structure_review_snapshot: object | null
    structure_core: { pending_review_ids: string[]; unresolved: { kind: string; mention: string }[] }
    story_structure: ChapterStory | null
  }
}
export interface ChapterState {
  generation_result?: { outcome: string; candidate: Record<string, unknown> | null } | null
  revision: number; snapshot: ChapterSnapshot
  source_spans?: { id: string; original_text: string }[]
}
export type ChapterAction = 'analyze' | 'continue' | 'review_structure' | 'review_dialogue' | 'accept' | 'generate'
export interface ChapterCommand {
  request_id: string; source_sha256: string; expected_revision: number
  action: ChapterAction; arguments: Record<string, unknown>
}
export interface ChapterReply extends ChapterState { status: 'SUCCEEDED' | 'FAILED' | 'CANCELLED' | 'INTERRUPTED' }

function validStory(value: ChapterStory | null): boolean {
  return !!value && Array.isArray(value.characters) && value.characters.every(c => c
    && typeof c.id === 'string' && typeof c.canonical_name === 'string')
    && Array.isArray(value.dialogues) && value.dialogues.every(line => line
      && typeof line.id === 'string' && typeof line.text === 'string'
      && (line.speaker_id === null || typeof line.speaker_id === 'string')
      && ['CHARACTER', 'NARRATOR', 'INNER_VOICE', 'UNKNOWN'].includes(line.speaker_type)
      && typeof line.review_status === 'string')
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
      && candidate.structure_core.unresolved.every(item => item && typeof item.kind === 'string' && typeof item.mention === 'string')
      && (candidate.structure_review_snapshot === null || typeof candidate.structure_review_snapshot === 'object')
      && (candidate.story_structure === null || validStory(candidate.story_structure))))) {
    throw new Error('章节响应无法验证，请重新读取；禁止根据此响应推进。')
  }
  return value
}

async function chapterRequest(connection: ChapterConnection, suffix: string, init: RequestInit, signal?: AbortSignal) {
  if (!connection.project.trim() || !connection.run.trim() || !/^[a-f0-9]{64}$/.test(connection.source)
    || connection.token.length < 32 || !/^[\x20-\x7e]+$/.test(connection.token)) {
    throw new Error('请先完成连接信息与原文摘要。')
  }
  const path = `/experimental/chapters/${encodeURIComponent(connection.project)}/${encodeURIComponent(connection.run)}`
  const response = await fetch(path + suffix, { ...init, signal, credentials: 'omit', cache: 'no-store',
    redirect: 'error', headers: { 'X-Chapter-Token': connection.token, 'Content-Type': 'application/json' } })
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
  const generation = result.generation_result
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
  signal?: AbortSignal): Promise<{ source: string; chapters: number; revision: number }> {
  if (!connection.project.trim() || !connection.run.trim() || connection.token.length < 32
    || !/^[\x20-\x7e]+$/.test(connection.token) || !text.trim() || text.length > 200000) {
    throw new Error('请填写项目、运行、有效令牌和不超过20万字符的原文。')
  }
  const path = `/experimental/chapters/${encodeURIComponent(connection.project)}/${encodeURIComponent(connection.run)}/source-text`
  const response = await fetch(path, { method: 'PUT',
    headers: { 'X-Chapter-Token': connection.token, 'Content-Type': 'application/json' },
    body: JSON.stringify({ request_id: requestId, text }), signal,
    credentials: 'omit', cache: 'no-store', redirect: 'error',
  })
  if (!response.ok) {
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
  return { source: snapshot.source_sha256, chapters: snapshot.chapter_count, revision: data.revision }
}

export async function readChapterDiagnostic(connection: ChapterConnection, signal?: AbortSignal): Promise<ChapterDiagnostic> {
  if (!connection.project.trim() || !connection.run.trim() || !/^[a-f0-9]{64}$/.test(connection.source)
    || connection.token.length < 32 || !/^[\x20-\x7e]+$/.test(connection.token)) {
    throw new Error('请填写项目、运行、64位原文摘要及有效访问令牌。')
  }
  const path = `/experimental/chapters/${encodeURIComponent(connection.project)}/${encodeURIComponent(connection.run)}/diagnostic`
  const response = await fetch(`${path}?source_sha256=${connection.source}`, {
    headers: { 'X-Chapter-Token': connection.token }, signal,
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

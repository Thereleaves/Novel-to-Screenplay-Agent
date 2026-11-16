import type { CanonicalScreenplay, Rolebook, ValidationReport } from '@/api/types'
import type { ChapterState } from '@/services/chapterExperimentService'

export interface ChapterCandidate {
  screenplay: CanonicalScreenplay; rolebooks: Rolebook[]; validation: ValidationReport
  source_artifact_id: string; target_format: string
}
export interface CandidateParagraph { text: string; heading?: 'title' | 'section'; appendix?: boolean }
const object = (value: unknown): Record<string, unknown> => {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('候选字段缺失，禁止展示或导出')
  return value as Record<string, unknown>
}
const list = (value: unknown): unknown[] => {
  if (!Array.isArray(value)) throw new Error('候选列表缺失，禁止展示或导出')
  return value
}
const string = (value: unknown): string => {
  if (typeof value !== 'string') throw new Error('候选文本缺失，禁止展示或导出')
  return value
}

/** Presentation boundary only; the server independently revalidates canonical data. */
export function readCandidate(state: ChapterState): ChapterCandidate {
  const snapshot = state.snapshot
  const replay = state.replay_source
  const generated = state.generation_source
  const continued = state.continuation_source
  if (continued !== undefined || snapshot.status === 'SAVED_CONTINUATION') {
    if (!continued || generated !== undefined || replay !== undefined || state.reviewed_version
      || state.proposal_decisions_enabled || state.revision !== 1 || snapshot.status !== 'SAVED_CONTINUATION'
      || continued.kind !== 'REVIEWED_CONTINUATION_FILE' || continued.read_only !== true
      || continued.model_calls !== 0 || continued.checkpoint_persisted !== false
      || continued.human_signoff !== false || continued.semantic_approval !== false
      || continued.run_id !== snapshot.run_id
      || ![continued.report_sha256, continued.result_sha256, continued.inputs_sha256].every(h => typeof h === 'string' && /^[a-f0-9]{64}$/.test(h))
      || !Number.isSafeInteger(continued.response_count) || continued.response_count < 1
      || !Array.isArray(continued.reviews) || continued.reviews.length !== continued.response_count
      || continued.reviews.some(r => !r || r.status !== 'PASS_WITH_EXPLICIT_ATTRIBUTION_REVIEW'
        || r.published !== false || r.human_signoff !== false || r.semantic_approval !== false
        || !r.literal_audit || typeof r.literal_audit.status !== 'string' || !Array.isArray(r.decisions)
        || r.decisions.some(d => typeof d.source_span_id !== 'string' || typeof d.omitted !== 'string'
          || d.decision !== 'PURE_CANONICAL_SPEAKER_ATTRIBUTION_ONLY'))) {
      throw new Error('续跑文件来源不完整，禁止展示或导出')
    }
  }
  if (generated !== undefined || snapshot.status === 'SAVED_GENERATION') {
    if (!generated || replay !== undefined || snapshot.status !== 'SAVED_GENERATION'
      || state.revision !== 1 || state.reviewed_version || state.proposal_decisions_enabled
      || generated.kind !== 'ONLINE_GENERATION_FILE' || generated.read_only !== true || generated.model_calls !== 0
      || generated.checkpoint_persisted !== false || generated.human_signoff !== false
      || generated.generation_outcome !== 'READY_CANDIDATE' || generated.generation_run_id !== snapshot.run_id
      || typeof generated.parent_run_id !== 'string' || !generated.parent_run_id.trim() || generated.parent_run_id === snapshot.run_id
      || ![generated.report_sha256, generated.result_sha256, generated.inputs_sha256].every(h => typeof h === 'string' && /^[a-f0-9]{64}$/.test(h))
      || !Number.isSafeInteger(generated.response_count) || generated.response_count < 1
      || !Number.isSafeInteger(generated.original_http_requests) || generated.original_http_requests < generated.response_count) {
      throw new Error('在线生成文件来源不完整，禁止展示或导出')
    }
  }
  if (replay !== undefined || snapshot.status === 'OFFLINE_REPLAY') {
    if (!replay || snapshot.status !== 'OFFLINE_REPLAY' || state.revision !== 1 || state.reviewed_version
      || replay.kind !== 'OFFLINE_REAL_RESPONSE_REPLAY' || replay.read_only !== true || replay.model_calls !== 0
      || replay.checkpoint_persisted !== false || replay.human_signoff !== false || replay.original_online_outcome !== 'FAILED'
      || typeof replay.original_run_id !== 'string' || !replay.original_run_id.trim() || replay.original_run_id === snapshot.run_id
      || ![replay.report_sha256, replay.result_sha256, replay.inputs_sha256].every(h => typeof h === 'string' && /^[a-f0-9]{64}$/.test(h))
      || !Number.isInteger(replay.response_count) || replay.response_count < 1) {
      throw new Error('离线重放来源不完整，禁止展示或导出')
    }
  }
  const version = state.reviewed_version
  if (version && (!/^reviewed:[a-f0-9]{64}$/.test(version.version_id)
    || !/^[a-f0-9]{64}$/.test(version.decision_id) || !/^[a-f0-9]{64}$/.test(version.context_sha256)
    || version.parent_revision !== state.revision || version.human_identity_verified !== false
    || typeof version.reviewer !== 'string' || !version.reviewer.trim()
    || typeof version.reason !== 'string' || !version.reason.trim())) throw new Error('复核版本来源不完整，禁止导出')
  if (snapshot.generation_outcome !== 'READY_CANDIDATE' || state.generation_result?.outcome !== 'READY_CANDIDATE'
    || snapshot.error || snapshot.candidate || snapshot.accepted_chapters !== snapshot.chapter_count
    || snapshot.publication_allowed !== false) throw new Error('完整候选尚未就绪')
  const raw = object(state.generation_result.candidate)
  const screenplay = object(raw.screenplay)
  if (screenplay.project_id !== snapshot.project_id || screenplay.id !== `screenplay:${snapshot.project_id}:${snapshot.run_id}`) {
    throw new Error('候选与运行不匹配')
  }
  string(raw.source_artifact_id); string(raw.target_format)
  const sceneIds = new Set<string>()
  const dialogue = new Map<string, { text: string; speaker: string; scene: string }>()
  const speakers = new Set<string>()
  const scenes = list(screenplay.scenes)
  if (!scenes.length) throw new Error('候选没有场景')
  if (continued && continued.response_count !== scenes.length) throw new Error('续跑场景数量不一致')
  if (replay && replay.response_count !== scenes.length) throw new Error('重放场景数量不一致')
  if (generated && generated.response_count !== scenes.length) throw new Error('生成文件场景数量不一致')
  for (const value of scenes) {
    const scene = object(value)
    const id = string(scene.id)
    if (sceneIds.has(id)) throw new Error('候选场景重复')
    sceneIds.add(id)
    string(scene.source_scene_id)
    for (const item of list(scene.blocks)) {
      const block = object(item)
      string(block.id); string(block.text)
      if (block.scene_id !== id || !['SCENE_HEADING', 'ACTION', 'DIALOGUE', 'PARENTHETICAL', 'TRANSITION'].includes(string(block.block_type))) {
        throw new Error('候选文本块无效')
      }
      list(block.source_span_ids).forEach(string)
      if (block.block_type === 'DIALOGUE') {
        const line = string(block.line_id), speaker = string(block.speaker_id)
        if (dialogue.has(line)) throw new Error('候选台词重复')
        dialogue.set(line, { text: string(block.text), speaker, scene: id }); speakers.add(speaker)
      }
    }
  }
  const roles = new Set<string>()
  for (const item of list(raw.rolebooks)) {
    const book = object(item), character = string(book.character_id)
    if (book.project_id !== snapshot.project_id || roles.has(character) || !speakers.has(character)) throw new Error('角色本归属无效')
    roles.add(character)
    const lines = new Set<string>()
    for (const entry of list(book.scenes)) {
      const core = object(object(entry).core)
      const scene = string(core.scene_id)
      if (!sceneIds.has(scene) || core.character_id !== character) throw new Error('角色本场景无效')
      for (const item of list(core.lines)) {
        const line = object(item), id = string(line.line_id), expected = dialogue.get(id)
        if (!expected || expected.speaker !== character || expected.scene !== scene || expected.text !== string(line.text) || lines.has(id)) {
          throw new Error('角色本台词与剧本不一致')
        }
        lines.add(id)
        if (line.cue_anchor != null) string(object(line.cue_anchor).text)
      }
    }
    if ([...dialogue].some(([id, line]) => line.speaker === character && !lines.has(id))) throw new Error('角色本缺少台词')
  }
  if (roles.size !== speakers.size) throw new Error('角色本未完整保存')
  const report = object(raw.validation)
  if (report.passed !== true) throw new Error('候选校验未通过')
  for (const item of list(report.issues)) {
    const issue = object(item)
    if (!['WARNING', 'INFO'].includes(string(issue.severity))) throw new Error('校验报告包含错误或未知级别')
    string(issue.issue_code); string(issue.message); list(issue.affected_ids).forEach(string)
  }
  return raw as unknown as ChapterCandidate
}

export function candidateParagraphs(state: ChapterState, characterId?: string): CandidateParagraph[] {
  const candidate = readCandidate(state)
  const name = (id: string) => state.snapshot.accepted_structure.characters.find(c => c.id === id)?.canonical_name ?? id
  const paragraphs: CandidateParagraph[] = []
  const add = (text: string, heading?: CandidateParagraph['heading'], appendix = false) => paragraphs.push({ text, heading, appendix })
  add(characterId ? `${name(characterId)} 角色本（实验候选）` : '改编剧本（实验候选）', 'title')
  add('未正式发布；自动校验通过不代表完整语义保真。')
  if (state.replay_source) add('来源：真实模型响应的离线重放；不是一次新的在线生成成功，未获真人内容签收。')
  if (state.generation_source) add('来源：真实在线生成的保存文件；复用已接受结构，未获真人内容签收。读取不调用模型。')
  if (state.continuation_source) add('来源：真实生成的续跑保存文件；沿用原运行 ID，非新数据库检查点，未获真人内容签收。读取不调用模型。')
  if (characterId) {
    const book = candidate.rolebooks.find(b => b.character_id === characterId)
    if (!book) throw new Error('未找到所选角色本')
    for (const entry of book.scenes ?? []) {
      const scene = candidate.screenplay.scenes?.find(s => s.id === entry.core.scene_id)
      const index = candidate.screenplay.scenes?.findIndex(s => s.id === entry.core.scene_id) ?? -1
      add(`第 ${index + 1} 场`, 'section')
      const heading = scene?.blocks?.find(b => b.block_type === 'SCENE_HEADING')
      if (heading) add(heading.text)
      if (entry.enrichment?.scene_summary) add(`场景摘要：${entry.enrichment.scene_summary}`)
      if (entry.enrichment?.objective) add(`目标：${entry.enrichment.objective}`)
      if (entry.enrichment?.emotion) add(`情绪：${entry.enrichment.emotion}`)
      for (const line of entry.core.lines ?? []) {
        if (line.cue_anchor) add(`提示：${line.cue_anchor.text}`)
        add(line.text)
      }
    }
  } else {
    for (const [index, scene] of (candidate.screenplay.scenes ?? []).entries()) {
      add(`第 ${index + 1} 场`, 'section')
      for (const block of scene.blocks ?? []) {
        if (block.block_type === 'DIALOGUE' && block.speaker_id) add(name(block.speaker_id))
        add(block.text)
      }
    }
  }
  add('附录：候选来源与校验报告', 'section', true)
  add('本文件是实验候选的本地阅读副本，不是正式发布产物；下载不会更改服务器状态。')
  add(`项目：${state.snapshot.project_id}`); add(`运行：${state.snapshot.run_id}`)
  add(`${state.replay_source || state.generation_source || state.continuation_source ? '只读展示格式版本（非数据库检查点）' : '检查点版本'}：${state.revision}`)
  add(`原文 SHA256：${state.snapshot.source_sha256}`)
  if (state.replay_source) {
    const r = state.replay_source
    add(`原在线运行：${r.original_run_id}；原结果：FAILED（失败记录未改写）`)
    add(`重放响应数：${r.response_count}；新增模型调用：0；未写入正式检查点或发布。`)
    add(`重放验收报告 SHA256：${r.report_sha256}`)
    add(`重放结果文件 SHA256：${r.result_sha256}`)
    add(`重放输入文件 SHA256：${r.inputs_sha256}`)
  }
  if (state.generation_source) {
    const g = state.generation_source
    add(`在线生成运行：${g.generation_run_id}；结果：READY_CANDIDATE（未发布）`)
    add(`结构来源运行：${g.parent_run_id}；本次仅重新生成，不是重新分析原文。`)
    add(`生成响应数：${g.response_count}；原在线HTTP请求：${g.original_http_requests}；本次读取模型调用：0。`)
    add('产物保存于独立文件；没有新建数据库检查点，不代表正式发布或真人签收。')
    add(`生成验收报告 SHA256：${g.report_sha256}`)
    add(`生成结果文件 SHA256：${g.result_sha256}`)
    add(`生成输入文件 SHA256：${g.inputs_sha256}`)
  }
  if (state.continuation_source) {
    const c = state.continuation_source
    add('补充规则复核仅允许纯说话人提示省略；原始逐字审计保留，不代表完整语义保真或人工签收。')
    for (const [i, r] of c.reviews.entries()) {
      add(`第 ${i + 1} 场原始逐字审计：${r.literal_audit.status}；补充规则复核：${r.status}`)
      for (const d of r.decisions) add(`规则复核：${d.source_span_id}；省略：${d.omitted}`)
    }
    add(`续跑验收报告 SHA256：${c.report_sha256}`)
    add(`续跑结果文件 SHA256：${c.result_sha256}`)
    add(`续跑输入文件 SHA256：${c.inputs_sha256}`)
  }
  if (state.reviewed_version) {
    const v = state.reviewed_version
    add(`独立候选版本：${v.version_id}`)
    add(`复核记录：${v.decision_id}；原稿检查点：${v.parent_revision}`)
    add(`提交者声明：${v.reviewer}；说明：${v.reason}`)
    add('人工确认由操作者声明，未做身份认证；不代表完整语义认证。原稿未覆盖，模型评分未自动重跑。')
  }
  add(`源产物：${candidate.source_artifact_id}`); add(`格式：${candidate.target_format}`)
  if (!candidate.validation.issues?.length) add('自动校验未报告问题，仍需人工核对内容。')
  for (const issue of candidate.validation.issues ?? []) {
    add(`${issue.severity === 'WARNING' ? '警告' : '说明'} · ${issue.issue_code}`, 'section')
    add(issue.message)
    add(`涉及标识：${issue.affected_ids?.join('、') || '报告未指定'}`)
  }
  return paragraphs
}

export function candidateJson(state: ChapterState): string {
  const candidate = readCandidate(state)
  return JSON.stringify({ kind: state.continuation_source ? 'REVIEWED_CONTINUATION_FILE_READING_COPY' : state.generation_source ? 'ONLINE_GENERATION_FILE_READING_COPY'
    : state.replay_source ? 'OFFLINE_REPLAY_CANDIDATE_READING_COPY' : 'EXPERIMENTAL_CANDIDATE_READING_COPY', published: false,
    project_id: state.snapshot.project_id, run_id: state.snapshot.run_id,
    source_sha256: state.snapshot.source_sha256,
    ...(state.continuation_source ? { reading_view_version: state.revision, continuation_source: state.continuation_source }
      : state.generation_source ? { reading_view_version: state.revision, generation_source: state.generation_source }
      : state.replay_source ? { reading_view_version: state.revision, replay_source: state.replay_source } : { checkpoint_revision: state.revision }),
    characters: state.snapshot.accepted_structure.characters,
    ...(state.reviewed_version ? { reviewed_version: state.reviewed_version } : {}), candidate }, null, 2)
}

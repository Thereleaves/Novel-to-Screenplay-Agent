import type { CanonicalScreenplay, Rolebook, ValidationReport } from '@/api/types'
import type { ChapterState } from '@/services/chapterExperimentService'
import { validateReadingReview } from './chapterReadingReview'

export interface ChapterCandidate {
  screenplay: CanonicalScreenplay; rolebooks: Rolebook[]; validation: ValidationReport
  source_artifact_id: string; target_format: string
}
export interface CandidateParagraph {
  text: string; heading?: 'title' | 'section'; appendix?: boolean
  kind?: 'speaker' | 'dialogue' | 'narrative' | 'cue' | 'scene' | 'direction'
}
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

type ReadingScene = NonNullable<CanonicalScreenplay['scenes']>[number]

// Only rearrange an exact, complete paragraph. Ambiguous fragments stay untouched.
function alignReadingScene(scene: ReadingScene, sources: Map<string, string>, inner: Set<string>, edits: string[]): ReadingScene {
  const blocks = [...(scene.blocks ?? [])]
  for (let i = 0; i < blocks.length - 1; i++) {
    const a = blocks[i], b = blocks[i + 1], c = blocks[i + 2]
    const id = a.source_span_ids?.[0]
    const single = (block: typeof a) => block.source_span_ids?.length === 1 && block.source_span_ids[0] === id
    if (!id || !single(a) || !single(b) || a.block_type !== 'ACTION' || a.line_id) continue
    const source = sources.get(id)
    if (b.block_type === 'DIALOGUE' && source === `“${b.text}”${a.text}`) {
      blocks[i] = b
      blocks[i + 1] = a
      edits.push(`${id} · 引语在前，动作在后`)
      i++
    } else if (c && single(c) && c.block_type === 'ACTION' && !c.line_id && b.block_type === 'ACTION'
      && b.line_id && inner.has(b.line_id) && a.text.endsWith('“') && c.text.startsWith('”')
      && source === a.text + b.text + c.text && a.text.length > 1 && c.text.length > 1) {
      blocks[i] = { ...a, text: a.text.slice(0, -1) }
      blocks[i + 2] = { ...c, text: c.text.slice(1) }
      edits.push(`${id} · 内心话标签代替分散在相邻两段的外引号`)
      i += 2
    }
  }
  return { ...scene, blocks }
}

export function candidateParagraphs(state: ChapterState, characterId?: string, align = false): CandidateParagraph[] {
  const candidate = readCandidate(state)
  const reading = validateReadingReview(state, candidate)
  const edits: string[] = []
  const sources = new Map(state.source_spans?.map(span => [span.id, span.original_text]))
  const inner = new Set(state.snapshot.accepted_structure.dialogues.filter(d => d.speaker_type === 'INNER_VOICE').map(d => d.id))
  const name = (id: string) => state.snapshot.accepted_structure.characters.find(c => c.id === id)?.canonical_name ?? id
  const paragraphs: CandidateParagraph[] = []
  const add = (text: string, heading?: CandidateParagraph['heading'], appendix = false,
    kind?: CandidateParagraph['kind']) => paragraphs.push({ text, heading, appendix, kind })
  // Fold only a complete attribution immediately before its own source-bound dialogue.
  // Preserve recipient information; never fold actions, tone or historical relay.
  const cueSuffix = (scene: NonNullable<CanonicalScreenplay['scenes']>[number], index: number): string | undefined => {
    const cue = scene.blocks?.[index], next = scene.blocks?.[index + 1]
    const cueSpans = cue?.source_span_ids ?? [], nextSpans = next?.source_span_ids ?? []
    if (!cue || cue.block_type !== 'ACTION' || next?.block_type !== 'DIALOGUE'
      || !cueSpans.length || cueSpans.length !== nextSpans.length
      || cueSpans.some((id, i) => id !== nextSpans[i])) return
    const speaker = state.snapshot.accepted_structure.characters.find(c => c.id === next.speaker_id)
    if (!speaker) return
    for (const alias of [speaker.canonical_name, ...(speaker.aliases ?? [])]) {
      if (!alias || !cue.text.startsWith(alias)) continue
      const rest = cue.text.slice(alias.length)
      if (rest === '说：') return ''
      const recipient = /^对(.+)说：$/.exec(rest)?.[1]
      const known = state.snapshot.accepted_structure.characters.some(c =>
        c.canonical_name === recipient || c.aliases?.includes(recipient ?? ''))
      if (recipient && (known || recipient === '两人')) return `（对${recipient}）`
    }
  }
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
      if (heading) add(heading.text, undefined, false, 'scene')
      if (entry.enrichment?.scene_summary) add(`场景摘要：${entry.enrichment.scene_summary}`)
      if (entry.enrichment?.objective) add(`目标：${entry.enrichment.objective}`)
      if (entry.enrichment?.emotion) add(`情绪：${entry.enrichment.emotion}`)
      for (const line of entry.core.lines ?? []) {
        const blocks = scene?.blocks ?? []
        const position = blocks.findIndex(b => b.block_type === 'DIALOGUE' && b.line_id === line.line_id)
        const previous = position >= 0 ? blocks.slice(0, position).reverse().find(b => b.block_type === 'DIALOGUE') : undefined
        if (previous?.speaker_id && previous.speaker_id !== characterId) {
          add(`上一句对手台词（${name(previous.speaker_id)}）：${previous.text}`, undefined, false, 'cue')
        }
        if (line.cue_anchor) add(`提示：${line.cue_anchor.text}`, undefined, false, 'cue')
        add(line.text, undefined, false, 'dialogue')
      }
    }
  } else {
    for (const [index, original] of (candidate.screenplay.scenes ?? []).entries()) {
      const scene = align && !reading ? alignReadingScene(original, sources, inner, edits) : original
      add(`第 ${index + 1} 场`, 'section')
      for (const [i, block] of (scene.blocks ?? []).entries()) {
        const split = reading?.splits.find(s => s.block_id === block.id)
        if (split) {
          for (const part of split.parts) add(`【${part.kind}】${part.text}`, undefined, false, 'narrative')
          continue
        }
        if (cueSuffix(scene, i) !== undefined) continue
        if (block.block_type === 'DIALOGUE' && block.speaker_id) add(name(block.speaker_id) + (cueSuffix(scene, i - 1) ?? ''), undefined, false, 'speaker')
        const sourceLine = block.line_id ? state.snapshot.accepted_structure.dialogues.find(d => d.id === block.line_id) : undefined
        const innerVoice = block.block_type === 'ACTION' && !block.speaker_id && sourceLine?.speaker_type === 'INNER_VOICE'
        const owner = innerVoice ? reading?.inner_owners.find(o => o.line_id === block.line_id) : undefined
        const narration = align && !reading && block.block_type === 'ACTION' && sourceLine?.speaker_type === 'NARRATOR'
        add(narration ? `【叙述／转引】${block.text}` : innerVoice ? `【${owner ? `${name(owner.character_id)}／内心` : '内心话'}（非现场对白）】${block.text}` : block.text, undefined, false, block.block_type === 'DIALOGUE' ? 'dialogue'
          : block.block_type === 'SCENE_HEADING' ? 'scene' : 'narrative')
      }
    }
  }
  add('附录：候选来源与校验报告', 'section', true)
  add('本文件是实验候选的本地阅读副本，不是正式发布产物；下载不会更改服务器状态。')
  add('阅读版合并可确认的重复说话人提示，保留对话对象。原始候选、角色本提示和台词内容不变。')
  if (align && !characterId && !reading) {
    add(`原文对照排版已启用。标出叙述和转引，依据完整原段调整 ${edits.length} 处。以下编号末位从 0 起计。`)
    for (const edit of edits) add(edit)
  }
  if (characterId) add('上一句对手台词取自同场剧本中紧邻的前一条对白，仅供接话参考，不属于本角色台词；不跨越本角色自己的前一句追溯。')
  if (reading) {
    add(`阅读层复核者：${reading.reviewer}；理由：${reading.reason}；不是自动语义认证。`)
    for (const row of [...reading.splits, ...reading.inner_owners]) add(`阅读复核依据：${row.span_id}「${row.quote}」`)
  }
  if (state.snapshot.accepted_structure.dialogues.some(d => d.speaker_type === 'INNER_VOICE')) {
    add('【内心话】标记来自已保存的归属类型，仅提示阅读层次，不代表已选择画外音或已完成可表演化改写。')
  }
  add('校验摘要', 'section')
  const codes = new Set(candidate.validation.issues?.map(i => i.issue_code))
  if (!codes.size) add('自动校验未报告问题，仍需人工核对内容。')
  if (codes.has('SOURCE_ORDER_PARTIAL')) add('部分引语提示或叙述无法唯一定位，自动程序尚未完成其顺序核验；这不等于已发现顺序错误。')
  if (codes.has('SOURCE_ORDER_SCOPE_LIMITED')) add('顺序检查只覆盖可精确定位的原文片段，不保证完整语义或因果保真，也不代表台词质量已获认可。')
  for (const issue of candidate.validation.issues ?? []) {
    if (!['SOURCE_ORDER_PARTIAL', 'SOURCE_ORDER_SCOPE_LIMITED'].includes(issue.issue_code)) {
      add(`${issue.severity === 'WARNING' ? '警告' : '说明'} · ${issue.issue_code}：${issue.message}`)
    }
  }
  add('技术明细（用于追溯，保留原始报告）', 'section')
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
    add(`原始说明：${issue.message}`)
    add(`涉及标识：${issue.affected_ids?.join('、') || '报告未指定'}`)
  }
  return paragraphs
}

export function candidateJson(state: ChapterState): string {
  const candidate = readCandidate(state)
  const reading_review = validateReadingReview(state, candidate)
  return JSON.stringify({ kind: state.continuation_source ? 'REVIEWED_CONTINUATION_FILE_READING_COPY' : state.generation_source ? 'ONLINE_GENERATION_FILE_READING_COPY'
    : state.replay_source ? 'OFFLINE_REPLAY_CANDIDATE_READING_COPY' : 'EXPERIMENTAL_CANDIDATE_READING_COPY', published: false,
    project_id: state.snapshot.project_id, run_id: state.snapshot.run_id,
    source_sha256: state.snapshot.source_sha256,
    ...(state.continuation_source ? { reading_view_version: state.revision, continuation_source: state.continuation_source }
      : state.generation_source ? { reading_view_version: state.revision, generation_source: state.generation_source }
      : state.replay_source ? { reading_view_version: state.revision, replay_source: state.replay_source } : { checkpoint_revision: state.revision }),
    characters: state.snapshot.accepted_structure.characters,
    ...(reading_review ? { reading_review } : {}),
    ...(state.reviewed_version ? { reviewed_version: state.reviewed_version } : {}), candidate }, null, 2)
}

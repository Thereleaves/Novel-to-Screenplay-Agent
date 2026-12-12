import type { ChapterCharacter, ChapterState } from '@/services/chapterExperimentService'

interface ReviewScene {
  start_span_id: string; end_span_id: string; summary: string; location: string | null
  time_of_day: string; beats: string[]; cast_mentions: string[]; confidence: number
}
interface Source { id: string; normalized_text: string }
interface Context { scenes: ReviewScene[]; sources: Source[]; characters: ChapterCharacter[]; pending: ChapterCharacter[] }
export interface RestatementDraft {
  sceneIndex: number; summary: string; location: string; reason: string; spanIds: string[]; confirmed: boolean
  characters: Record<string, { reason: string; confirmed: boolean }>
}
const record = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v)
const text = (v: unknown): v is string => typeof v === 'string' && !!v.trim()
const strings = (v: unknown): v is string[] => Array.isArray(v) && v.every(text)

/** Narrow UI preflight. Server still owns lineage, confidence, identity and source validation. */
export function restatementContext(state: ChapterState): Context {
  const candidate = state.snapshot.candidate, boundary = candidate?.structure_review_snapshot
  if (!candidate || !record(boundary) || state.snapshot.error || state.snapshot.generation_outcome
    || state.snapshot.structure_source_checks?.current?.reviewed) throw new Error('只允许在来源复核之前、台词归属之前修正结构。')
  if (!Number.isInteger(boundary.version) || (boundary.version as number) < 1
    || !strings(boundary.confirmed_review_ids) || boundary.confirmed_review_ids.length
    || candidate.structure_core.unresolved.length) throw new Error('存在已确认结构项或身份冲突；请勿重置确认，需使用独立复核工具。')
  const raw = boundary.raw, spans = boundary.source_spans
  if (!record(raw) || !Array.isArray(raw.scenes) || !raw.scenes.length || !Array.isArray(spans)
    || !spans.length || !spans.every(s => record(s) && text(s.id) && text(s.normalized_text))) {
    throw new Error('缺少可核对的原始结构和规范化来源。')
  }
  const sources: Source[] = spans.map(s => ({ id: s.id, normalized_text: s.normalized_text }))
  if (new Set(sources.map(s => s.id)).size !== sources.length || sources.some(s => {
    const saved = state.source_spans?.filter(x => x.id === s.id) ?? []
    return saved.length !== 1 || saved[0].normalized_text !== s.normalized_text
  })) throw new Error('结构来源与保存原文不一致。')
  const scenes: ReviewScene[] = raw.scenes.map(s => {
    if (!record(s) || !text(s.start_span_id) || !text(s.end_span_id) || !text(s.summary)
      || !(s.location === null || text(s.location)) || !text(s.time_of_day) || !strings(s.cast_mentions)
      || !Array.isArray(s.beats) || !s.beats.every(text) || typeof s.confidence !== 'number'
      || !Number.isFinite(s.confidence) || s.confidence < 0 || s.confidence > 1) throw new Error('原始场景字段无法验证。')
    const first = sources.findIndex(x => x.id === s.start_span_id), last = sources.findIndex(x => x.id === s.end_span_id)
    if (first < 0 || last < first) throw new Error('原文范围无法验证。')
    return s as unknown as ReviewScene
  })
  const characters = candidate.story_structure?.characters ?? candidate.structure_core.structure?.characters ?? []
  const pendingIds = [...new Set([...candidate.pending_review_ids, ...candidate.structure_core.pending_review_ids])]
  if (pendingIds.some(id => !characters.some(c => c.id === id))) throw new Error('有场景或其他待确认项，当前简化表单不能处理。')
  return { scenes, sources, characters, pending: characters.filter(c => pendingIds.includes(c.id)) }
}

export function sceneSources(context: Context, index: number) {
  const scene = context.scenes[index]
  if (!scene) return []
  const first = context.sources.findIndex(s => s.id === scene.start_span_id)
  const last = context.sources.findIndex(s => s.id === scene.end_span_id)
  return context.sources.slice(first, last + 1)
}

export function buildRestatement(state: ChapterState, draft: RestatementDraft) {
  const context = restatementContext(state), scene = context.scenes[draft.sceneIndex]
  const size = (s: string) => Array.from(s).length
  if (!scene || !Number.isInteger(draft.sceneIndex) || scene.confidence < 0.7 || !draft.confirmed) {
    throw new Error('请选择可重述场景并明确确认影响；低置信度场景需独立复核。')
  }
  if (!draft.summary.trim() || size(draft.summary) > 2000 || size(draft.reason.trim()) < 8 || size(draft.reason) > 1000) {
    throw new Error('请填写概述（1—2000 字）和修订理由（8—1000 字）。')
  }
  const available = sceneSources(context, draft.sceneIndex)
  if (!draft.spanIds.length || draft.spanIds.length > 8 || new Set(draft.spanIds).size !== draft.spanIds.length
    || !draft.spanIds.includes(scene.start_span_id) || draft.spanIds.some(id => !available.some(s => s.id === id))) {
    throw new Error('请选择本场 1—8 个来源段，必须包含首段，不能引用其他场。')
  }
  const citations = available.filter(s => draft.spanIds.includes(s.id)).map(s => ({ span_id: s.id, quote: s.normalized_text }))
  if (citations.some(c => size(c.quote) > 2000)) throw new Error('所选原段超过单条引证上限，请使用独立复核工具指定摘录。')
  const location = draft.location.trim() || null
  if (location && (size(location) > 200 || /[\r\n]/.test(location) || !citations.some(c => c.quote.includes(location)))) {
    throw new Error('地点须逐字出现于所选引证；无法确认时留空，不编造地点。')
  }
  const cast = scene.cast_mentions.map(name => {
    const matches = context.characters.filter(c => c.canonical_name === name || c.aliases?.includes(name))
    if (matches.length !== 1) throw new Error('原出场人物归属不明确，先处理身份冲突。')
    const character = matches[0]
    if (!citations.some(c => [character.canonical_name, ...(character.aliases ?? [])].some(n => c.quote.includes(n)))) {
      throw new Error('所选引证不能支持原出场人物；本表单不自动增删人物。')
    }
    return { name: character.canonical_name, citations, reason: draft.reason.trim(), antecedent_citations: [] }
  }).filter((c, i, values) => values.findIndex(x => x.name === c.name) === i)
  const character_confirmations = context.pending.map(c => {
    const review = draft.characters[c.id]
    if (!review?.confirmed || !review.reason.trim() || size(review.reason) > 1000
      || !citations.some(x => x.quote.includes(c.canonical_name))) {
      throw new Error('低置信度人物需逐项明确确认并填写理由；所选来源必须含其姓名。')
    }
    return { character_id: c.id, citations, reason: review.reason.trim() }
  })
  if (draft.summary.trim() === scene.summary && location === scene.location && scene.time_of_day === 'UNKNOWN'
    && !scene.beats.length) throw new Error('结构内容未改变，请勿提交无效重述。')
  return { revision_kind: 'RESTATE_SINGLE_SCENE', scene_index: draft.sceneIndex, reviewer: 'HUMAN',
    reason: draft.reason.trim(), character_confirmations, parts: [{
      start_span_id: scene.start_span_id, end_span_id: scene.end_span_id,
      summary: draft.summary.trim(), location, cast, citations, boundary_reason: draft.reason.trim(),
    }] }
}

import type { ChapterState } from '@/services/chapterExperimentService'
import { restatementContext, sceneSources } from './chapterRestatement'

export interface PartitionPartDraft {
  summary: string; location: string; reason: string; spanIds: string[]; castIds: string[]
}
export interface PartitionDraft {
  sceneIndex: number; cutBeforeIds: string[]; parts: PartitionPartDraft[]
  reason: string; confirmed: boolean
  characters: Record<string, { reason: string; confirmed: boolean }>
}

export function partitionContext(state: ChapterState, index: number) {
  const context = restatementContext(state), scene = context.scenes[index]
  if (!Number.isInteger(index) || !scene || scene.confidence < .7) throw new Error('请选择高置信度原场景；待确认场景仍需独立复核。')
  const sources = sceneSources(context, index)
  if (sources.length < 2) throw new Error('本场只有一个来源段，不能在段内强行拆场；请使用独立复核工具。')
  const cast = scene.cast_mentions.map(name => {
    const matches = context.characters.filter(c => c.canonical_name === name || c.aliases?.includes(name))
    if (matches.length !== 1) throw new Error('原出场人物归属不明确，先处理身份冲突。')
    return matches[0]
  }).filter((c, i, values) => values.findIndex(x => x.id === c.id) === i)
  return { ...context, sources, cast }
}

/** Ranges are derived from ordered cut points, never user-supplied free-form IDs. */
export function partitionGroups(state: ChapterState, index: number, cuts: string[]) {
  const { sources } = partitionContext(state, index)
  if (cuts.length > 29 || new Set(cuts).size !== cuts.length
    || cuts.some(id => !sources.slice(1).some(s => s.id === id))) throw new Error('切分点必须是本场非首段的不同来源段，最多 29 个。')
  const starts = [0, ...sources.flatMap((s, i) => cuts.includes(s.id) ? [i] : [])]
  return starts.map((start, i) => sources.slice(start, starts[i + 1] ?? sources.length))
}

export function buildPartition(state: ChapterState, draft: PartitionDraft) {
  const context = partitionContext(state, draft.sceneIndex)
  const groups = partitionGroups(state, draft.sceneIndex, draft.cutBeforeIds)
  const size = (s: string) => Array.from(s).length
  const validReason = (s: string) => size(s.trim()) >= 8 && size(s) <= 1000
  if (!draft.confirmed || !validReason(draft.reason)) throw new Error('请填写拆场理由（8—1000 字），并明确确认拆场影响。')
  if (groups.length < 2 || groups.length !== draft.parts.length) throw new Error('请选择切分点并逐场填写新结构，不能提交空拆分。')
  const parts = groups.map((sources, index) => {
    const part = draft.parts[index], prefix = `新场 ${index + 1}：`
    if (!part.summary.trim() || size(part.summary) > 2000 || !validReason(part.reason)) throw new Error(prefix + '请填写概述和分场依据。')
    if (!part.spanIds.length || part.spanIds.length > 8 || new Set(part.spanIds).size !== part.spanIds.length
      || !part.spanIds.includes(sources[0].id) || part.spanIds.some(id => !sources.some(s => s.id === id))) {
      throw new Error(prefix + '引证须为本新场的 1—8 段且包含首段，不能借用其他新场证据。')
    }
    const citations = sources.filter(s => part.spanIds.includes(s.id)).map(s => ({ span_id: s.id, quote: s.normalized_text }))
    if (citations.some(c => size(c.quote) > 2000)) throw new Error(prefix + '原段超过引证上限，需独立工具指定摘录。')
    const location = part.location.trim() || null
    if (location && (size(location) > 200 || /[\r\n]/.test(location) || !citations.some(c => c.quote.includes(location)))) {
      throw new Error(prefix + '地点必须逐字出现于所选引证；未知请留空。')
    }
    if (new Set(part.castIds).size !== part.castIds.length) throw new Error(prefix + '人物不能重复选择。')
    const cast = part.castIds.map(id => {
      const character = context.cast.find(c => c.id === id)
      if (!character) throw new Error(prefix + '本表单只允许重新分配原场人物，不增加角色。')
      if (!citations.some(c => [character.canonical_name, ...(character.aliases ?? [])].some(n => c.quote.includes(n)))) {
        throw new Error(prefix + '出场人物缺少本场引证；跨场先行词证明需独立工具。')
      }
      return { name: character.canonical_name, citations, reason: part.reason.trim(), antecedent_citations: [] }
    })
    return { start_span_id: sources[0].id, end_span_id: sources[sources.length - 1].id,
      summary: part.summary.trim(), location, cast, citations, boundary_reason: part.reason.trim() }
  })
  if (context.cast.some(c => !parts.some(p => p.cast.some(x => x.name === c.canonical_name)))) {
    throw new Error('原场人物必须至少分配到一个新场；删除误识别人物需独立复核，不能借拆场静默删除。')
  }
  const character_confirmations = context.pending.map(c => {
    const acknowledgement = draft.characters[c.id]
    const citations = parts.flatMap(p => p.citations).filter(x => x.quote.includes(c.canonical_name))
    if (!acknowledgement?.confirmed || !validReason(acknowledgement.reason) || !citations.length || citations.length > 8) {
      throw new Error('低置信度人物须逐项确认身份并填写理由，所选本单元证据中须有 1—8 段含其姓名。')
    }
    return { character_id: c.id, citations, reason: acknowledgement.reason.trim() }
  })
  // Existing server verifies quote-group boundaries, complete coverage, lineage and pending reviews.
  return { scene_index: draft.sceneIndex, reviewer: 'HUMAN', reason: draft.reason.trim(), parts, character_confirmations }
}

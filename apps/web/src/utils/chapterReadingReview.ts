import type { ChapterState } from '@/services/chapterExperimentService'
import type { ChapterCandidate } from './chapterCandidate'

/** Source-bound reading decisions. Never changes canonical blocks or inferred identity. */
export function validateReadingReview(state: ChapterState, candidate: ChapterCandidate) {
  const review = state.reading_review
  if (review === undefined) return
  const fail = () => { throw new Error('阅读复核记录与当前原文或候选不匹配，禁止导出') }
  if (!review || review.project_id !== state.snapshot.project_id || review.run_id !== state.snapshot.run_id
    || review.source_sha256 !== state.snapshot.source_sha256 || review.revision !== state.revision
    || !['AGENT', 'HUMAN'].includes(review.reviewer) || typeof review.reason !== 'string' || !review.reason.trim()
    || !Array.isArray(review.splits) || !Array.isArray(review.inner_owners)) return fail()
  const blocks = candidate.screenplay.scenes?.flatMap(s => s.blocks ?? []) ?? []
  const cited = (span: string, quote: string) => typeof quote === 'string' && !!quote.trim()
    && state.source_spans?.some(s => s.id === span && (s.normalized_text ?? s.original_text).includes(quote))
  const seen = new Set<string>()
  for (const split of review.splits) {
    if (!split || seen.has(split.block_id)) return fail()
    seen.add(split.block_id)
    const block = blocks.find(b => b.id === split.block_id)
    if (!block || block.block_type !== 'ACTION' || block.line_id || block.text !== split.before
      || !block.source_span_ids?.includes(split.span_id) || !cited(split.span_id, split.quote)
      || !Array.isArray(split.parts) || split.parts.length < 2
      || !split.parts.every(p => p && ['背景说明', '本场动作'].includes(p.kind)
        && typeof p.text === 'string' && !!p.text.trim())
      || split.parts.map(p => p.text).join('') !== block.text) return fail()
  }
  seen.clear()
  for (const owner of review.inner_owners) {
    if (!owner || seen.has(owner.line_id)) return fail()
    seen.add(owner.line_id)
    const line = state.snapshot.accepted_structure.dialogues.find(d => d.id === owner.line_id)
    const matching = blocks.filter(b => b.line_id === owner.line_id)
    if (!line || line.speaker_type !== 'INNER_VOICE' || line.text !== owner.before
      || matching.length !== 1 || matching[0].block_type !== 'ACTION' || matching[0].text !== owner.before
      || !matching[0].source_span_ids?.includes(owner.span_id) || !cited(owner.span_id, owner.quote)
      || !state.snapshot.accepted_structure.characters.some(c => c.id === owner.character_id)) return fail()
  }
  return review
}

import type { ChapterCandidate } from './chapterCandidate'

export interface ImportedReview { source: string; mode: string; cases: { id: string; matches: string[]; raw: string }[] }
function object(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Invalid report')
  return value as Record<string, unknown>
}
function text(value: unknown): string {
  if (typeof value !== 'string' || !value.trim()) throw new Error('Missing text')
  return value
}

/** A content/identity comparison, NOT a signature check or semantic acceptance. */
export function inspectDialogueReview(value: unknown, candidate: ChapterCandidate, runId: string): ImportedReview {
  const report = object(value)
  const single = report.kind === 'OFFLINE_SINGLE_CANDIDATE_DIAGNOSTIC_REVIEW'
  if ((!single && report.kind !== 'OFFLINE_READ_ONLY_DIALOGUE_REVIEW') || report.read_only !== true
    || report.model_calls !== 0 || report.decision !== 'KEEP_ORIGINAL' || report.applied !== false
    || report.published !== false || report.semantic_fidelity_certified !== false
    || report.quality_improvement_established !== false) throw new Error('Invalid boundary')
  let cases = report.cases
  if (single) {
    const entry = object(report.candidate), identity = object(entry.identity), diagnostic = object(report.diagnostic)
    if (diagnostic.kind !== 'SAVED_CHAPTER_SINGLE_SCENE_DIAGNOSTIC_V1'
      || diagnostic.screenplay_scene_id !== identity.scene_id || diagnostic.source_scene_id !== identity.source_scene_id
      || diagnostic.published !== false || diagnostic.applied !== false || diagnostic.automatic_publication_allowed !== false
      || diagnostic.decision !== 'KEEP_ORIGINAL') throw new Error('Invalid single-candidate report')
    cases = [{ case_id: text(identity.scene_id), candidates: { saved: entry }, source: report.source, diagnostic }]
  }
  if (!Array.isArray(cases) || !cases.length || cases.length > 100) throw new Error('Invalid cases')
  const ids = new Set<string>()
  return { source: text(object(report.provenance).report), mode: single ? '单候选诊断（不是原稿/改稿比较）' : '原稿/改稿诊断', cases: cases.map(value => {
    const row = object(value), id = text(row.case_id), candidates = object(row.candidates)
    if (ids.has(id)) throw new Error('Duplicate case')
    ids.add(id)
    const matches: string[] = []
    for (const phase of (single ? ['saved'] : ['original', 'proposed'])) {
      const entry = object(candidates[phase]), identity = object(entry.identity), payload = object(entry.payload)
      for (const key of ['run_id', 'artifact_id', 'scene_id']) text(identity[key])
      if (!Array.isArray(payload.lines)) throw new Error('Missing lines')
      const lines = payload.lines.map(value => {
        const line = object(value)
        return { line_id: text(line.line_id), speaker: text(line.speaker), text: text(line.text) }
      })
      const scene = candidate.screenplay.scenes?.find(s => s.id === identity.scene_id)
      if (identity.run_id !== runId || identity.artifact_id !== candidate.screenplay.id || !scene) continue
      if (single) {
        const actual = (scene.blocks ?? []).filter(b => b.block_type === 'DIALOGUE')
          .map(b => ({ line_id: b.line_id, speaker_id: b.speaker_id, text: b.text }))
        if (identity.source_scene_id !== scene.source_scene_id || !Array.isArray(entry.original_line_identity)) continue
        const declared = entry.original_line_identity.map(value => {
          const line = object(value)
          return { line_id: text(line.line_id), speaker_id: text(line.speaker_id), text: text(line.text) }
        })
        if (JSON.stringify(actual) !== JSON.stringify(declared)) continue
      }
      const speakers = new Map<string, string>()
      const expected = (scene.blocks ?? []).filter(b => b.block_type === 'DIALOGUE').map((b, i) => {
        const speaker = b.speaker_id ?? ''
        if (!speakers.has(speaker)) speakers.set(speaker, `P${speakers.size + 1}`)
        return { line_id: `L${String(i + 1).padStart(4, '0')}`, speaker: speakers.get(speaker), text: b.text }
      })
      if (expected.length && JSON.stringify(lines) === JSON.stringify(expected)) matches.push(phase === 'saved' ? '已保存候选' : phase === 'original' ? '原稿' : '改稿')
    }
    return { id, matches, raw: JSON.stringify(row, null, 2) }
  }) }
}

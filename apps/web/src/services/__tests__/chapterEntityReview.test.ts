import { afterEach, expect, it, vi } from 'vitest'
import { readChapterState, type ChapterState } from '../chapterExperimentService'

const connection = { project: 'p', run: 'r', source: 'a'.repeat(64), token: 't'.repeat(32) }
function state(): ChapterState {
  return { revision: 2, source_spans: [{ id: 's', original_text: '老陈就是陈岳' }],
    snapshot: { project_id: 'p', run_id: 'r', source_sha256: connection.source,
    status: 'WAITING_REVIEW', chapter_count: 2, accepted_chapters: 1, error: null,
    publication_allowed: false, candidate: null,
    accepted_structure: { characters: [{ id: 'known', canonical_name: '陈岳' }], dialogues: [] },
    entity_identity_reviews: [{ unit_index: 1, receipt: { version: 1,
      semantic_verification: 'EXPLICIT_REVIEWER_JUDGMENT', decision: { review_id: 'structure-issue:p:0',
        local_character_id: 'local', target_character_id: 'known', reason: '明确判断',
        citations: [{ span_id: 's', quote: '老陈就是陈岳' }] } } }] } }
}
afterEach(() => vi.unstubAllGlobals())
it.each(['valid', 'list', 'hash', 'index', 'source', 'chain'])('validates beat-review history: %s', async damage => {
  const value = state()
  value.snapshot.accepted_structure.scenes = [{ id: 'scene', chapter_id: 'chapter',
    source_span_ids: ['s'], location: null, time_of_day: null, beats: ['老陈就是陈岳'] }]
  const record = { before_structure_sha256: 'a'.repeat(64), after_structure_sha256: 'b'.repeat(64),
    decision: { scene_id: 'scene', beat_index: 0, before: '旧要点', span_id: 's', quote: '老陈就是陈岳', reason: '核对' } }
  value.snapshot.scene_beat_reviews = [record]
  if (damage === 'list') Object.assign(value.snapshot, { scene_beat_reviews: {} })
  if (damage === 'hash') record.before_structure_sha256 = 'bad'
  if (damage === 'index') record.decision.beat_index = -1
  if (damage === 'source') record.decision.span_id = 'foreign'
  if (damage === 'chain') value.snapshot.scene_beat_reviews.push(record)
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => value }))
  if (damage === 'valid') expect(await readChapterState(connection)).toEqual(value)
  else await expect(readChapterState(connection)).rejects.toThrow('场景要点复核记录')
})
it.each(['list', 'future', 'duplicate', 'version', 'semantic', 'target', 'blank', 'citations'])('rejects broken identity history: %s', damage => {
  const value = state(), records = value.snapshot.entity_identity_reviews!, r = records[0]
  if (damage === 'list') Object.assign(value.snapshot, { entity_identity_reviews: {} })
  if (damage === 'future') r.unit_index = 2
  if (damage === 'duplicate') records.push(r)
  if (damage === 'version') r.receipt.version = 9
  if (damage === 'semantic') r.receipt.semantic_verification = 'AUTOMATIC'
  if (damage === 'target') r.receipt.decision.target_character_id = 'missing'
  if (damage === 'blank') r.receipt.decision.reason = ' '
  if (damage === 'citations') Object.assign(r.receipt.decision, { citations: [null] })
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => value }))
  return expect(readChapterState(connection)).rejects.toThrow('人物身份复核记录')
})
it('accepts explicit history and historical responses without identity records', async () => {
  const value = state()
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => value }))
  expect(await readChapterState(connection)).toEqual(value)
  delete value.snapshot.entity_identity_reviews
  expect(await readChapterState(connection)).toEqual(value)
})

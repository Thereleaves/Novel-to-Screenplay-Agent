import { afterEach, expect, it, vi } from 'vitest'
import { readChapterState, type ChapterState } from '../chapterExperimentService'

const connection = { project: 'book', run: 'run:book', source: 'a'.repeat(64), token: 't'.repeat(32) }
function state(): ChapterState {
  return { revision: 1, source_spans: [{ id: 'src:book:0:0', original_text: '白天' }], snapshot: {
    project_id: 'book', run_id: 'run:book', source_sha256: connection.source, status: 'PENDING', chapter_count: 1,
    accepted_chapters: 0, error: null, publication_allowed: false, accepted_structure: { characters: [], dialogues: [] },
    candidate: null, scene_metadata_reviews: [{ unit_index: 0, before_value: 'UNKNOWN', decision: {
      scene_id: 'scene:book:0001', field: 'time_of_day', value: 'DAY', reason: '原文为白天',
      continuation_scene_id: null, citations: [{ span_id: 'src:book:0:0', quote: '白天' }],
    } }],
  } }
}
afterEach(() => vi.unstubAllGlobals())
it.each(['valid', 'stale', 'duplicate', 'missing_evidence', 'reviewer'])('validates cast history: %s', async mutation => {
  const value = state()
  value.snapshot.scene_metadata_reviews = [{ unit_index: 0, before_value: ['a', 'b'], decision: {
    scene_id: 'scene:book:0001', field: 'cast_ids', value: ['a'], expected_cast_ids: ['a', 'b'],
    reviewer: 'AGENT', reason: '只保留有现场依据的人物', citations: [{ span_id: 'src:book:0:0', quote: '白天' }],
  } }]
  const record = value.snapshot.scene_metadata_reviews[0]
  if (mutation === 'stale') record.before_value = ['a']
  if (mutation === 'duplicate') record.decision.value = ['a', 'a']
  if (mutation === 'missing_evidence') record.decision.citations = []
  if (mutation === 'reviewer') Object.assign(record.decision, { reviewer: 'AUTO' })
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => value }))
  if (mutation === 'valid') expect(await readChapterState(connection)).toEqual(value)
  else await expect(readChapterState(connection)).rejects.toThrow('场景信息复核记录')
})
it.each(['records', 'negative_index', 'decision', 'citations', 'reason', 'before', 'field'])('rejects malformed metadata history: %s', mutation => {
  const value = state(), record = value.snapshot.scene_metadata_reviews![0]
  if (mutation === 'records') Object.assign(value.snapshot, { scene_metadata_reviews: {} })
  if (mutation === 'negative_index') record.unit_index = -1
  if (mutation === 'decision') Object.assign(record, { decision: null })
  if (mutation === 'citations') Object.assign(record.decision, { citations: [null] })
  if (mutation === 'reason') record.decision.reason = ' '
  if (mutation === 'before') Object.assign(record, { before_value: {} })
  if (mutation === 'field') Object.assign(record.decision, { field: 'cast_ids' })
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => value }))
  return expect(readChapterState(connection)).rejects.toThrow('场景信息复核记录')
})
it('allows historical responses without metadata history and returns valid records without commands', async () => {
  const value = state(), fetcher = vi.fn().mockResolvedValue({ ok: true, json: async () => value })
  vi.stubGlobal('fetch', fetcher)
  expect(await readChapterState(connection)).toEqual(value)
  delete value.snapshot.scene_metadata_reviews
  expect(await readChapterState(connection)).toEqual(value)
  expect(fetcher.mock.calls.every(call => call[1].method === undefined)).toBe(true)
})

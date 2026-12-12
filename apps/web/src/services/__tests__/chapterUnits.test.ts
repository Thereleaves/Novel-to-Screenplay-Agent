import { afterEach, expect, it, vi } from 'vitest'
import { importChapterText, readChapterState, type ChapterState } from '../chapterExperimentService'

const connection = { project: 'book', run: 'run:book', source: 'a'.repeat(64), token: 't'.repeat(32) }
function state(): ChapterState {
  return { revision: 1, source_spans: [0, 1].map(i => ({ id: `src:book:0:${i}`, original_text: '原文' })),
    snapshot: { project_id: 'book', run_id: 'run:book', source_sha256: connection.source,
      publication_allowed: false, status: 'PENDING', chapter_count: 1, accepted_chapters: 0,
      error: null, candidate: null, accepted_structure: { characters: [], dialogues: [] },
      analysis_units: { version: 'paragraph-boundaries-v1', max_unit_chars: 6000, accepted_units: 0, current_unit_index: 0,
        units: [0, 1].map(i => ({ chapter_id: `chapter:book:0001:part:000${i + 1}`, chapter_index: 0,
          part_index: i, part_count: 2, source_span_ids: [`src:book:0:${i}`], normalized_chars: 2 })) } } }
}
afterEach(() => vi.unstubAllGlobals())

it.each(['version', 'count', 'cursor', 'parts', 'order', 'duplicate', 'missing', 'budget', 'id', 'chapter'])('rejects malformed unit %s', async mutation => {
  const response = state(), plan = response.snapshot.analysis_units!
  if (mutation === 'version') Object.assign(plan, { version: 'unknown' })
  if (mutation === 'count') plan.accepted_units = -1
  if (mutation === 'cursor') plan.current_unit_index = 1
  if (mutation === 'parts') plan.units[1].part_count = 3
  if (mutation === 'order') plan.units.reverse()
  if (mutation === 'duplicate') plan.units[1].source_span_ids = plan.units[0].source_span_ids
  if (mutation === 'missing') plan.units[1].source_span_ids = ['foreign']
  if (mutation === 'budget') plan.units[1].normalized_chars = 6001
  if (mutation === 'id') plan.units[1].chapter_id = 'chapter:foreign'
  if (mutation === 'chapter') response.snapshot.accepted_chapters = 1
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => response }))
  await expect(readChapterState(connection)).rejects.toThrow('章内分段计划')
})

it('reads validated unit plan and sends the import opt-in only when requested', async () => {
  const fetcher = vi.fn().mockResolvedValue({ ok: true, json: async () => state() })
  vi.stubGlobal('fetch', fetcher)
  expect(await readChapterState(connection)).toEqual(state())
  expect(await importChapterText(connection, '原文', 'import', undefined, true)).toMatchObject({ chapters: 1, units: 2 })
  expect(JSON.parse(fetcher.mock.calls[1][1].body)).toEqual({ text: '原文', request_id: 'import', split_long_chapters: true })
  await expect(importChapterText(connection, '原文', 'import')).rejects.toThrow('分段选项')
})

it.each([
  ['CHAPTER_TOO_LARGE_FOR_EXPERIMENT', '可显式启用'],
  ['CHAPTER_ATOMIC_GROUP_TOO_LARGE', '单段或跨段引语'],
  ['CHAPTER_QUOTE_BOUNDARY_AMBIGUOUS', '引号未闭合'],
  ['UNTRUSTED_PRIVATE_TEXT', '原文无法导入'],
])('uses allowlisted split error %s without exposing arbitrary server text', async (detail, expected) => {
  const fetcher = vi.fn().mockResolvedValue({ ok: false, status: 422, json: async () => ({ detail }) })
  vi.stubGlobal('fetch', fetcher)
  await expect(importChapterText(connection, '原文', 'import', undefined, true)).rejects.toThrow(expected)
  expect(fetcher).toHaveBeenCalledTimes(1)
})

it('binds a custom unit budget to the returned split plan', async () => {
  const response = state()
  const fetcher = vi.fn().mockResolvedValue({ ok: true, json: async () => response })
  vi.stubGlobal('fetch', fetcher)
  await expect(importChapterText(connection, '原文', 'import', undefined, true, 2400)).rejects.toThrow('分段选项')
  response.snapshot.analysis_units!.max_unit_chars = 2400
  await expect(importChapterText(connection, '原文', 'import', undefined, true, 2400)).resolves.toMatchObject({ units: 2 })
  expect(JSON.parse(fetcher.mock.calls[1][1].body).max_chapter_chars).toBe(2400)
})

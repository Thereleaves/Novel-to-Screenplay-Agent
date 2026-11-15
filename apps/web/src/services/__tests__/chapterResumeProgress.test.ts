import { afterEach, expect, it, vi } from 'vitest'
import { readChapterState } from '../chapterExperimentService'

const connection = { project: 'book', run: 'run:book', source: 'a'.repeat(64), token: 't'.repeat(32) }
const state = { revision: 2, source_spans: [{ id: 'src:1', original_text: '小说原文' }],
  generation_result: { outcome: 'FAILED', candidate: null },
  snapshot: { project_id: 'book', run_id: 'run:book', source_sha256: connection.source,
    publication_allowed: false, status: 'FAILED', chapter_count: 2, accepted_chapters: 2,
    generation_outcome: 'FAILED', error: 'CHAPTER_GENERATION_FAILED', candidate: null,
    accepted_structure: { characters: [], dialogues: [] } } }
const progress = { profile_known: true, cached_scene_count: 1, total_scene_count: 2,
  publication_allowed: false, automatic_retry_allowed: false }
afterEach(() => vi.unstubAllGlobals())

it.each([
  { cached_scene_count: -1 }, { cached_scene_count: 3 }, { cached_scene_count: 0.5 },
  { total_scene_count: '2' }, { profile_known: false }, { profile_known: 'true' },
  { publication_allowed: true }, { automatic_retry_allowed: true },
])('rejects unsafe or malformed scene progress %j', async change => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true,
    json: async () => ({ ...state, generation_progress: { ...progress, ...change } }) }))
  await expect(readChapterState(connection)).rejects.toThrow('场景保存进度无法验证')
})

it('accepts old responses without progress and new count-only progress', async () => {
  for (const response of [state, { ...state, generation_progress: progress }]) {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => response }))
    expect(await readChapterState(connection)).toEqual(response)
  }
})

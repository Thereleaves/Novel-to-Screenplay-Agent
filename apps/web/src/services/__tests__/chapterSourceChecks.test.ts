import { afterEach, expect, it, vi } from 'vitest'
import { readChapterState, type ChapterState } from '../chapterExperimentService'
import { checks } from '@/utils/__tests__/chapterSourceFixtures'

afterEach(() => vi.unstubAllGlobals())
it.each(['valid', 'absent', 'malformed', 'false_clear'])('validates source checks through transport: %s', async mode => {
  const connection = { project: 'book', run: 'run:book', source: 'a'.repeat(64), token: 't'.repeat(32) }
  const value: ChapterState = { revision: 1,
    source_spans: [{ id: 'src:book:0:0', original_text: '苏晚来到书房。' }], snapshot: {
    project_id: connection.project, run_id: connection.run, source_sha256: connection.source,
    status: 'PENDING', chapter_count: 2, accepted_chapters: 0, error: null, publication_allowed: false,
    candidate: null, accepted_structure: { characters: [], dialogues: [] }, structure_source_checks: checks(),
  } }
  if (mode === 'absent') delete value.snapshot.structure_source_checks
  if (mode === 'malformed') Object.assign(value.snapshot, { structure_source_checks: {} })
  if (mode === 'false_clear') value.snapshot.structure_source_checks!.current!.remaining_risk_ids = []
  const fetcher = vi.fn().mockResolvedValue({ ok: true, json: async () => value })
  vi.stubGlobal('fetch', fetcher)
  if (mode === 'valid' || mode === 'absent') expect(await readChapterState(connection)).toEqual(value)
  else await expect(readChapterState(connection)).rejects.toThrow('原文风险检查状态')
  expect(fetcher).toHaveBeenCalledTimes(1)
  expect(fetcher.mock.calls[0][1].method).toBeUndefined()
})

import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import ChapterCandidateView from '../ChapterCandidateView'
import type { ChapterState } from '@/services/chapterExperimentService'
import { chapterCandidateDocx } from '@/utils/chapterCandidateDocx'
import { downloadFile } from '@/utils/exporter'

vi.mock('@/utils/chapterCandidateDocx', () => ({ chapterCandidateDocx: vi.fn(async () => new Blob(['doc'])) }))
vi.mock('@/utils/exporter', () => ({ downloadFile: vi.fn() }))
afterEach(() => { cleanup(); vi.clearAllMocks() })

function fixture(): ChapterState {
  return { revision: 1, snapshot: { project_id: 'p', run_id: 'r', source_sha256: 'a'.repeat(64),
    status: 'COMPLETE_ANALYSIS', error: null, candidate: null, chapter_count: 1, accepted_chapters: 1,
    publication_allowed: false, generation_outcome: 'READY_CANDIDATE',
    accepted_structure: { characters: [{ id: 'c', canonical_name: '我' }], dialogues: [] } },
  generation_result: { outcome: 'READY_CANDIDATE', candidate: {
    source_artifact_id: 'source:p', target_format: 'short_drama',
    screenplay: { id: 'screenplay:p:r', project_id: 'p', scenes: [{ id: 's', source_scene_id: 's', blocks: [
      { id: 'b', scene_id: 's', block_type: 'DIALOGUE', text: '我知道。', line_id: 'l', speaker_id: 'c', source_span_ids: ['span'] },
    ] }] }, rolebooks: [{ id: 'rb', project_id: 'p', character_id: 'c', scenes: [{ core: {
      character_id: 'c', scene_id: 's', scene_order: 0, line_ids: ['l'],
      lines: [{ line_id: 'l', text: '我知道。', cue_anchor: { text: '', line_id: null } }],
    }, enrichment: {} }] }], validation: { passed: true, issues: [] },
  } } }
}
function review() {
  return { project_id: 'p', run_id: 'r', source_sha256: 'a'.repeat(64), revision: 1, reviewer: 'AGENT',
    reason: '明确表演称呼', roles: [{ character_id: 'c', original_name: '我', label: '小伙计', reason: '显示称呼' }], actions: [] }
}
function upload(value: unknown, size = 100) {
  fireEvent.change(screen.getByLabelText('导入表演稿复核 JSON'), {
    target: { files: [{ size, text: async () => JSON.stringify(value) }] },
  })
}

it('defaults to reading and blocks unreviewed performance while retaining original JSON', async () => {
  render(<ChapterCandidateView state={fixture()} />)
  expect(screen.getByLabelText('稿件模式')).toHaveValue('reading')
  fireEvent.change(screen.getByLabelText('稿件模式'), { target: { value: 'performance' } })
  expect(screen.getByRole('alert')).toHaveTextContent('禁止导出')
  expect(screen.getByText('下载候选 Word')).toBeDisabled()
  expect(screen.getByText('下载完整候选 JSON')).toBeEnabled()
  fireEvent.change(screen.getByLabelText('稿件模式'), { target: { value: 'reading' } })
  fireEvent.click(screen.getByText('下载候选 Word'))
  await waitFor(() => expect(chapterCandidateDocx).toHaveBeenCalledWith(expect.anything(), undefined, 'reading'))
})

it('imports only a matching review, previews aliases, exports selected role and never mutates canonical JSON', async () => {
  const state = fixture(), before = JSON.stringify(state)
  render(<ChapterCandidateView state={state} />)
  upload({ performance_review: review(), generation_result: 'untrusted replacement' })
  await waitFor(() => expect(screen.getByLabelText('稿件模式')).toHaveValue('performance'))
  expect(screen.getByText('小伙计')).toBeInTheDocument()
  expect(screen.getByText('我知道。')).toBeInTheDocument()
  fireEvent.change(screen.getByLabelText('阅读范围'), { target: { value: 'c' } })
  fireEvent.click(screen.getByText('下载候选 Word'))
  await waitFor(() => expect(chapterCandidateDocx).toHaveBeenCalledWith(expect.objectContaining({ performance_review: review() }), 'c', 'performance'))
  expect(vi.mocked(downloadFile).mock.calls[0][1]).toContain('表演稿_c')
  fireEvent.click(screen.getByText('下载完整候选 JSON'))
  await waitFor(() => expect(downloadFile).toHaveBeenCalledTimes(2))
  expect(String(vi.mocked(downloadFile).mock.calls[1][0])).not.toContain('小伙计')
  expect(JSON.stringify(state)).toBe(before)
  fireEvent.click(screen.getByText('清除本地表演复核'))
  expect(screen.getByLabelText('稿件模式')).toHaveValue('reading')
})

it.each(['run', 'revision', 'role', 'oversize', 'null'])('rejects invalid import: %s', async damage => {
  render(<ChapterCandidateView state={fixture()} />)
  const value = review()
  if (damage === 'run') value.run_id = 'other'
  if (damage === 'revision') value.revision = 2
  if (damage === 'role') value.roles[0].character_id = 'other'
  upload(damage === 'null' ? null : value, damage === 'oversize' ? 2_000_001 : 100)
  await waitFor(() => expect(screen.getByRole('status')).toBeInTheDocument())
  expect(screen.getByLabelText('稿件模式')).toHaveValue('reading')
  expect(screen.queryByText('清除本地表演复核')).not.toBeInTheDocument()
})

it('discards a late import when the run state changes', async () => {
  const state = fixture(), rendered = render(<ChapterCandidateView state={state} />)
  let finish!: (text: string) => void
  fireEvent.change(screen.getByLabelText('导入表演稿复核 JSON'), { target: { files: [
    { size: 100, text: () => new Promise<string>(resolve => { finish = resolve }) },
  ] } })
  rendered.rerender(<ChapterCandidateView state={{ ...state, revision: 2 }} />)
  finish(JSON.stringify(review()))
  await waitFor(() => expect(screen.getByLabelText('稿件模式')).toHaveValue('reading'))
  expect(screen.queryByText('清除本地表演复核')).not.toBeInTheDocument()
})

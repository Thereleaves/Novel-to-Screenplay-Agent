import { useState } from 'react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import ChapterWorkbench from '../ChapterWorkbench'
import { checks } from '@/utils/__tests__/chapterSourceFixtures'
import { readChapterDiagnostic, readChapterState, sendChapterCommand, type ChapterState } from '@/services/chapterExperimentService'

vi.mock('@/services/chapterExperimentService', () => ({
  readChapterDiagnostic: vi.fn(), readChapterState: vi.fn(), sendChapterCommand: vi.fn(),
}))
const connection = { project: 'book', run: 'run:book', source: 'a'.repeat(64), token: 't'.repeat(32) }
const character = { id: 'char:book:0001', canonical_name: '苏晚' }
function state(candidate = false): ChapterState {
  return { revision: 1, source_spans: [{ id: 'src:book:0:0', original_text: '苏晚说：“等一下。”' }], snapshot: {
    project_id: 'book', run_id: 'run:book', source_sha256: connection.source,
    status: candidate ? 'WAITING_REVIEW' : 'PENDING', chapter_count: 2, accepted_chapters: 0,
    error: null, publication_allowed: false, accepted_structure: { characters: [], dialogues: [] },
    candidate: candidate ? { pending_review_ids: [], structure_review_snapshot: null,
      structure_core: { pending_review_ids: [], unresolved: [] },
      story_structure: { characters: [character], dialogues: [] } } : null,
  } }
}
function Harness() {
  const [busy, setBusy] = useState(false)
  return <ChapterWorkbench connection={connection} disabled={busy} onBusyChange={setBusy} />
}
async function load(value = state()) {
  vi.mocked(readChapterState).mockResolvedValue(value)
  render(<Harness />)
  fireEvent.click(screen.getByText('读取操作状态'))
  await screen.findByText(/操作版本：1/)
}

it('shows original chapter progress separately from units and only current-unit source', async () => {
  const value = state()
  value.snapshot.chapter_count = 1
  value.source_spans = [0, 1].map(i => ({ id: `src:book:0:${i}`, original_text: `单元原文${i}` }))
  value.snapshot.analysis_units = { version: 'paragraph-boundaries-v1', max_unit_chars: 6000,
    accepted_units: 1, current_unit_index: 1,
    units: [0, 1].map(i => ({ chapter_id: `chapter:book:0001:part:000${i + 1}`, chapter_index: 0,
      part_index: i, part_count: 2, source_span_ids: [`src:book:0:${i}`], normalized_chars: 5 })) }
  await load(value)
  expect(screen.getByText(/已接受 0 \/ 1 章/)).toBeInTheDocument()
  expect(screen.getByText(/已接受处理单元 1 \/ 2/)).toBeInTheDocument()
  expect(screen.getByText('分析下一单元')).toBeDisabled()
  expect(screen.queryByText('生成全部场景候选（短剧）')).not.toBeInTheDocument()
  const source = screen.getByText('核对当前处理单元原文').parentElement!
  expect(source).toHaveTextContent('单元原文1')
  expect(source).not.toHaveTextContent('单元原文0')
  expect(sendChapterCommand).not.toHaveBeenCalled()
})
beforeEach(() => {
  vi.mocked(readChapterDiagnostic).mockResolvedValue({ project_id: 'book', run_id: 'run:book',
    source_sha256: connection.source, revision: 1, checkpoint_status: 'PENDING', accepted_chapters: 0,
    execution_state: 'IDLE', worker_liveness: 'UNKNOWN', automatic_retry_allowed: false, active_request: null })
})
afterEach(() => { cleanup(); vi.resetAllMocks() })

it.each(['pending', 'structure-source-checks@v0.1', 'structure-source-checks@v0.2'])('blocks attribution for source checks even with cost consent: %s', async mode => {
  const value = state(true)
  value.snapshot.candidate!.structure_review_snapshot = {}
  value.snapshot.structure_source_checks = checks()
  if (mode !== 'pending') {
    value.snapshot.structure_source_checks.current!.reviewed = true
    value.snapshot.structure_source_checks.current!.remaining_risk_ids = []
    value.snapshot.structure_source_checks.current!.report.version = mode
  }
  await load(value)
  fireEvent.click(screen.getByLabelText('我同意本次模型分析可能产生费用'))
  expect(screen.getByText('继续台词归属')).toBeDisabled()
  expect(sendChapterCommand).not.toHaveBeenCalled()
})

it('generates only with consent then reads saved result and hides rerun', async () => {
  const value = state()
  value.snapshot.accepted_chapters = 2
  value.snapshot.status = 'COMPLETE_ANALYSIS'
  await load(value)
  expect(screen.getByText('生成全部场景候选（短剧）')).toBeDisabled()
  const saved: ChapterState = { ...value, revision: 2,
    snapshot: { ...value.snapshot, generation_outcome: 'READY_CANDIDATE' },
    generation_result: { outcome: 'READY_CANDIDATE', candidate: { screenplay: {}, rolebooks: [], validation: {} } } }
  vi.mocked(sendChapterCommand).mockResolvedValue({ ...saved, status: 'SUCCEEDED' })
  vi.mocked(readChapterState).mockResolvedValue(saved)
  fireEvent.click(screen.getByLabelText('我同意本次模型分析可能产生费用'))
  fireEvent.click(screen.getByText('生成全部场景候选（短剧）'))
  await screen.findByText('候选已生成并保存；未正式发布。可刷新后重新读取。')
  expect(vi.mocked(sendChapterCommand).mock.calls[0][1]).toMatchObject({ action: 'generate',
    arguments: { retry: false, target_format: 'short_drama' } })
  expect(readChapterState).toHaveBeenCalledTimes(2)
  expect(screen.queryByText('生成全部场景候选（短剧）')).not.toBeInTheDocument()
})

it('requires explicit per-call cost consent and never auto-analyzes the next chapter', async () => {
  const reply = state(true)
  vi.mocked(sendChapterCommand).mockResolvedValue({ ...reply, revision: 2, status: 'SUCCEEDED' })
  await load()
  vi.mocked(readChapterState).mockResolvedValue({ ...reply, revision: 2 })
  expect(sendChapterCommand).not.toHaveBeenCalled()
  expect(screen.getByText('分析下一章')).toBeDisabled()
  fireEvent.click(screen.getByLabelText('我同意本次模型分析可能产生费用'))
  fireEvent.click(screen.getByText('分析下一章'))
  await screen.findByText(/操作版本：2/)
  expect(sendChapterCommand).toHaveBeenCalledTimes(1)
  expect(vi.mocked(sendChapterCommand).mock.calls[0][1]).toMatchObject({ expected_revision: 1,
    source_sha256: connection.source, action: 'analyze', arguments: { retry: false } })
  expect(screen.getByLabelText('我同意本次模型分析可能产生费用')).not.toBeChecked()
})

it('shows private progress without downloads and still requires explicit failed-stage retry', async () => {
  const value = state()
  value.snapshot.accepted_chapters = 2
  value.snapshot.status = 'FAILED'
  value.snapshot.error = 'CHAPTER_GENERATION_FAILED'
  value.snapshot.generation_outcome = 'FAILED'
  value.generation_result = { outcome: 'FAILED', candidate: null }
  value.generation_progress = { profile_known: true, cached_scene_count: 1, total_scene_count: 2,
    publication_allowed: false, automatic_retry_allowed: false }
  await load(value)
  expect(screen.getByText(/匹配当前配置的内部场景：1 \/ 2/)).toBeInTheDocument()
  expect(screen.queryByRole('region', { name: '候选阅读与导出' })).not.toBeInTheDocument()
  expect(screen.getByText('生成全部场景候选（短剧）')).toBeDisabled()
  fireEvent.click(screen.getByLabelText('我同意本次模型分析可能产生费用'))
  expect(screen.getByText('生成全部场景候选（短剧）')).toBeDisabled()
  fireEvent.click(screen.getByLabelText('明确重试失败阶段'))
  expect(screen.getByText('生成全部场景候选（短剧）')).toBeEnabled()
  expect(sendChapterCommand).not.toHaveBeenCalled()
})

it('does not assume same-name identity and requires a choice for each character', async () => {
  const value = state(true)
  value.snapshot.accepted_structure.characters = [{ id: 'char:known:0001', canonical_name: '苏晚' }]
  vi.mocked(sendChapterCommand).mockResolvedValue({ ...value, revision: 2, status: 'SUCCEEDED' })
  await load(value)
  expect(screen.getByText('接受本章及人物映射')).toBeDisabled()
  fireEvent.change(screen.getByLabelText('人物映射 char:book:0001'), { target: { value: 'char:known:0001' } })
  fireEvent.click(screen.getByText('接受本章及人物映射'))
  await waitFor(() => expect(sendChapterCommand).toHaveBeenCalledTimes(1))
  expect(vi.mocked(sendChapterCommand).mock.calls[0][1]).toMatchObject({ action: 'accept',
    arguments: { decisions: { 'char:book:0001': 'char:known:0001' } } })
})

it('pending reviews block acceptance even after all identities are chosen', async () => {
  const value = state(true)
  value.snapshot.candidate!.pending_review_ids = ['line:1']
  value.snapshot.candidate!.story_structure!.dialogues = [{ id: 'line:1', text: '等一下。',
    speaker_id: character.id, speaker_type: 'CHARACTER', review_status: 'PENDING' }]
  await load(value)
  fireEvent.change(screen.getByLabelText('人物映射 char:book:0001'), { target: { value: '__NEW__' } })
  expect(screen.getByText('接受本章及人物映射')).toBeDisabled()
  expect(screen.getByText('仍有未完成复核，禁止接受本章。')).toBeInTheDocument()
})

it('unknown speakers require explicit reassignment instead of blanket confirmation', async () => {
  const value = state(true)
  value.snapshot.candidate!.pending_review_ids = ['line:1']
  value.snapshot.candidate!.story_structure!.dialogues = [{ id: 'line:1', text: '等一下。',
    speaker_id: null, speaker_type: 'UNKNOWN', review_status: 'PENDING' }]
  vi.mocked(sendChapterCommand).mockResolvedValue({ ...value, revision: 2, status: 'SUCCEEDED' })
  await load(value)
  expect(screen.getByText('确认当前归属 line:1')).toBeDisabled()
  fireEvent.change(screen.getByLabelText('改派说话人 line:1'), { target: { value: character.id } })
  fireEvent.click(screen.getByText('确认改派 line:1'))
  await waitFor(() => expect(sendChapterCommand).toHaveBeenCalledTimes(1))
  const args = vi.mocked(sendChapterCommand).mock.calls[0][1].arguments
  expect(args.correction).toMatchObject({ id: args.decision_id, project_id: 'book', scope: 'DIALOGUE',
    payload: { from_character_id: null, to_character_id: character.id, dialogue_line_id: 'line:1' } })
})

it('structure confirmation is not attribution and still gates continuation', async () => {
  const value = state(true)
  value.snapshot.candidate!.structure_review_snapshot = {}
  value.snapshot.candidate!.pending_review_ids = ['review:1']
  value.snapshot.candidate!.structure_core.pending_review_ids = ['review:1']
  await load(value)
  fireEvent.click(screen.getByLabelText('我同意本次模型分析可能产生费用'))
  expect(screen.getByText('继续台词归属')).toBeDisabled()
  expect(screen.getByText('确认结构项 review:1')).toBeEnabled()
})

it('requires fresh reading after an ambiguous command response and does not retry', async () => {
  vi.mocked(sendChapterCommand).mockRejectedValue(new Error('结果不确定'))
  await load()
  fireEvent.click(screen.getByLabelText('我同意本次模型分析可能产生费用'))
  fireEvent.click(screen.getByText('分析下一章'))
  await screen.findByText('结果不确定')
  expect(screen.queryByText('分析下一章')).not.toBeInTheDocument()
  expect(sendChapterCommand).toHaveBeenCalledTimes(1)
  expect(readChapterState).toHaveBeenCalledTimes(1)
})

it('will not enable writes when the runtime is claimed', async () => {
  vi.mocked(readChapterDiagnostic).mockResolvedValue({ ...await readChapterDiagnostic(connection),
    execution_state: 'CLAIMED', active_request: { request_id: 'busy', command_sha256: 'b'.repeat(64) } })
  vi.mocked(readChapterState).mockResolvedValue(state())
  render(<Harness />); fireEvent.click(screen.getByText('读取操作状态'))
  await screen.findByText(/运行被占用/)
  expect(screen.queryByText('分析下一章')).not.toBeInTheDocument()
})

it('failed analysis requires both retry consent and model cost consent', async () => {
  const value = state(); value.snapshot.error = 'CHAPTER_ANALYSIS_FAILED'; value.snapshot.status = 'FAILED'
  await load(value)
  fireEvent.click(screen.getByLabelText('我同意本次模型分析可能产生费用'))
  expect(screen.getByText('分析下一章')).toBeDisabled()
  fireEvent.click(screen.getByLabelText('明确重试失败阶段'))
  expect(screen.getByText('分析下一章')).toBeEnabled()
})

it('rejects many-to-one identity choices before sending an acceptance command', async () => {
  const value = state(true)
  value.snapshot.candidate!.story_structure!.characters.push({ id: 'char:book:0002', canonical_name: '另一个苏晚' })
  value.snapshot.accepted_structure.characters = [{ id: 'char:known:1', canonical_name: '苏晚' }]
  await load(value)
  for (const id of ['char:book:0001', 'char:book:0002']) {
    fireEvent.change(screen.getByLabelText(`人物映射 ${id}`), { target: { value: 'char:known:1' } })
  }
  expect(screen.getByText('接受本章及人物映射')).toBeDisabled()
  expect(sendChapterCommand).not.toHaveBeenCalled()
})

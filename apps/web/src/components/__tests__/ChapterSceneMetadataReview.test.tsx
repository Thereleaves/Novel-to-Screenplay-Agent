import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import ChapterSceneMetadataReview from '../ChapterSceneMetadataReview'
import type { ChapterState } from '@/services/chapterExperimentService'

function state(): ChapterState {
  const previous = { id: 'scene:book:0001', chapter_id: 'part1', source_span_ids: ['p0'], location: '书房', time_of_day: 'DAY' as const }
  const scene = { ...previous, chapter_id: 'part2', source_span_ids: ['p1'], time_of_day: 'UNKNOWN' as const }
  return { revision: 3, source_spans: [0, 1, 2].map(i => ({ id: `p${i}`, document_id: 'book', chapter_index: 0,
    paragraph_index: i, original_text: ['白天，书房。', '苏晚仍在书房。', '未来原文'][i] })), snapshot: {
    project_id: 'book', run_id: 'run:book', source_sha256: 'a'.repeat(64), chapter_count: 1, accepted_chapters: 0,
    status: 'WAITING_REVIEW', error: null, publication_allowed: false,
    accepted_structure: { characters: [], dialogues: [], scenes: [previous] },
    candidate: { pending_review_ids: [], structure_review_snapshot: null, structure_core: { pending_review_ids: [], unresolved: [] },
      story_structure: { characters: [], dialogues: [], scenes: [scene] } },
  } }
}
const select = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } })
const confirm = () => fireEvent.click(screen.getByLabelText('我已核对原文；若为续场，已检查中间没有时间或地点转换'))
const save = () => screen.getByRole('button', { name: '保存场景信息复核（不调用模型）' })
afterEach(cleanup)

it('never defaults unknown to previous time and requires explicit evidence/confirmation', () => {
  const submit = vi.fn()
  render(<ChapterSceneMetadataReview state={state()} disabled={false} submit={submit} />)
  expect(save()).toBeDisabled()
  select('修订场景', 'scene:book:0001')
  expect(screen.getByLabelText('修订后的时间')).toHaveValue('')
  select('修订后的时间', 'DAY')
  select('修订或保留未知的理由', '同场延续，已检查没有转换')
  confirm()
  expect(save()).toBeDisabled()
  fireEvent.click(screen.getByLabelText('明确作为同章紧邻前段的续场（不是按地点自动继承）'))
  select('复核证据段', 'p0')
  select('逐字证据摘录', '错误摘录')
  confirm()
  expect(save()).toBeDisabled()
  select('逐字证据摘录', '白天，书房。')
  confirm()
  expect(save()).toBeEnabled()
  fireEvent.click(save())
  expect(submit).toHaveBeenCalledExactlyOnceWith({ decision: {
    scene_id: 'scene:book:0001', field: 'time_of_day', value: 'DAY', reason: '同场延续，已检查没有转换',
    continuation_scene_id: 'scene:book:0001', citations: [{ span_id: 'p0', quote: '白天，书房。' }],
  } })
})

it('permits explicit unknown without fabricated evidence, but not without reason/confirmation', () => {
  const submit = vi.fn()
  render(<ChapterSceneMetadataReview state={state()} disabled={false} submit={submit} />)
  select('修订场景', 'scene:book:0001'); select('修订后的时间', 'UNKNOWN')
  confirm(); expect(save()).toBeDisabled()
  select('修订或保留未知的理由', '证据不足')
  expect(save()).toBeDisabled()
  confirm(); fireEvent.click(save())
  expect(submit.mock.calls[0][0].decision).toMatchObject({ value: 'UNKNOWN', citations: [], continuation_scene_id: null })
})

it.each(['other_chapter', 'different_location', 'not_adjacent', 'missing_coordinates'])('disables continuation for %s', mutation => {
  const value = state()
  if (mutation === 'other_chapter') value.source_spans![1].chapter_index = 1
  if (mutation === 'different_location') value.snapshot.candidate!.story_structure!.scenes![0].location = '院子'
  if (mutation === 'not_adjacent') value.source_spans![1].paragraph_index = 3
  if (mutation === 'missing_coordinates') delete value.source_spans![1].chapter_index
  render(<ChapterSceneMetadataReview state={value} disabled={false} submit={vi.fn()} />)
  select('修订场景', 'scene:book:0001')
  expect(screen.getByLabelText('明确作为同章紧邻前段的续场（不是按地点自动继承）')).toBeDisabled()
  expect(screen.queryByRole('option', { name: 'p0' })).not.toBeInTheDocument()
  expect(screen.queryByRole('option', { name: 'p2' })).not.toBeInTheDocument()
})

it('busy or pending review disables saving, and a new revision discards the old draft', () => {
  const value = state(), submit = vi.fn()
  const view = render(<ChapterSceneMetadataReview key={1} state={value} disabled={false} submit={submit} />)
  select('修订场景', 'scene:book:0001'); select('修订后的时间', 'UNKNOWN')
  select('修订或保留未知的理由', '未知'); confirm()
  expect(save()).toBeEnabled()
  view.rerender(<ChapterSceneMetadataReview key={1} state={value} disabled submit={submit} />)
  expect(save()).toBeDisabled()
  view.rerender(<ChapterSceneMetadataReview key={2} state={{ ...value, revision: 4 }} disabled={false} submit={submit} />)
  expect(screen.getByLabelText('修订场景')).toHaveValue('')
  expect(save()).toBeDisabled()
  expect(submit).not.toHaveBeenCalled()
})

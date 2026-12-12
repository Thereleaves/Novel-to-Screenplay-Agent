import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import ChapterSourceReview from '../ChapterSourceReview'
import type { ChapterState } from '@/services/chapterExperimentService'
import { checks, packet } from '@/utils/__tests__/chapterSourceFixtures'

afterEach(cleanup)
function state(): ChapterState {
  return { revision: 3, source_spans: [{ id: 'src:book:0:0', original_text: '苏晚来到书房。', normalized_text: '苏晚来到书房。' }],
    snapshot: { project_id: 'book', run_id: 'run:book', source_sha256: 'e'.repeat(64),
    status: 'WAITING_REVIEW', chapter_count: 2, accepted_chapters: 0, error: null, publication_allowed: false,
    structure_source_checks: checks(), accepted_structure: { characters: [], dialogues: [] },
    candidate: { pending_review_ids: [], structure_review_snapshot: {},
      structure_core: { pending_review_ids: [], unresolved: [] }, story_structure: { characters: [], dialogues: [] } },
  } }
}

it.each(['CHARACTER_NON_UNIQUE_ALIAS_REVIEW', 'CHARACTER_ROLE_LITERAL_ANCHOR_MISSING',
  'SCENE_LOCATION_TRANSITION_REVIEW'])('new risk %s is visible and never implicitly kept', code => {
  const value = state(), submit = vi.fn()
  value.snapshot.structure_source_checks!.current!.report.risks[0].code = code
  render(<ChapterSourceReview state={value} disabled={false} submit={submit} />)
  expect(screen.getByText(`片段 1 · ${code}`)).toBeInTheDocument()
  expect(screen.getByText(/不会自动拆场或修改人物/)).toBeInTheDocument()
  expect(screen.getByLabelText('风险 1 处理方式')).toHaveValue('')
  fireEvent.change(screen.getByLabelText('风险 1 处理方式'), { target: { value: 'NEEDS_CORRECTION' } })
  fireEvent.click(screen.getByText('提交本单元来源复核'))
  expect(submit).not.toHaveBeenCalled()
})

it('does not submit on read/template; empty reason rejected; explicit valid review sends only once', () => {
  const submit = vi.fn()
  render(<ChapterSourceReview state={state()} disabled={false} submit={submit} />)
  expect(screen.getByText(/待复核风险：1/)).toBeInTheDocument()
  expect(submit).not.toHaveBeenCalled()
  fireEvent.click(screen.getByLabelText('高级 JSON'))
  fireEvent.click(screen.getByText('填写复核模板'))
  fireEvent.click(screen.getByText('提交本单元来源复核'))
  expect(screen.getByRole('alert')).toHaveTextContent('复核理由')
  expect(submit).not.toHaveBeenCalled()
  fireEvent.change(screen.getByLabelText('原文风险复核 JSON'), { target: { value: JSON.stringify(packet()) } })
  fireEvent.click(screen.getByText('提交本单元来源复核'))
  expect(submit).toHaveBeenCalledExactlyOnceWith('review_source_checks', { review: packet() })
})

it('requires explicit enable and cannot enable after attribution', () => {
  const value = state(), submit = vi.fn()
  delete value.snapshot.structure_source_checks
  const { rerender } = render(<ChapterSourceReview state={value} disabled={false} submit={submit} />)
  expect(submit).not.toHaveBeenCalled()
  fireEvent.click(screen.getByText('启用原文风险检查'))
  expect(submit).toHaveBeenCalledExactlyOnceWith('enable_source_checks')
  value.snapshot.candidate!.structure_review_snapshot = null
  rerender(<ChapterSourceReview state={value} disabled={false} submit={submit} />)
  expect(screen.getByText('启用原文风险检查')).toBeDisabled()
})

it.each(['unresolved', 'pending', 'disabled', 'error'])('blocks premature submission: %s', kind => {
  const value = state()
  if (kind === 'unresolved') value.snapshot.candidate!.structure_core.unresolved = [{ kind: 'ENTITY', mention: '甲' }]
  if (kind === 'pending') value.snapshot.candidate!.pending_review_ids = ['pending']
  if (kind === 'error') value.snapshot.error = 'FAILED'
  const submit = vi.fn()
  render(<ChapterSourceReview state={value} disabled={kind === 'disabled'} submit={submit} />)
  if (kind !== 'disabled') {
    fireEvent.click(screen.getByLabelText('高级 JSON'))
    fireEvent.change(screen.getByLabelText('原文风险复核 JSON'), { target: { value: JSON.stringify(packet()) } })
  }
  expect(screen.getByText('提交本单元来源复核')).toBeDisabled()
  expect(submit).not.toHaveBeenCalled()
})

it.each(['structure-source-checks@v0.1', 'structure-source-checks@v0.2', 'structure-source-checks@v0.3'])('legacy %s is readable but cannot create new decisions', version => {
  const value = state()
  value.snapshot.structure_source_checks!.current!.report.version = version
  render(<ChapterSourceReview state={value} disabled={false} submit={vi.fn()} />)
  expect(screen.getByRole('alert')).toHaveTextContent('历史检查版本')
  expect(screen.queryByText('提交本单元来源复核')).not.toBeInTheDocument()
})

function fillBasic() {
  fireEvent.change(screen.getByLabelText('风险 1 处理方式'), { target: { value: 'KEEP_WITH_SOURCE' } })
  fireEvent.change(screen.getByLabelText('风险 1 保留理由'), { target: { value: packet().decisions[0].reason } })
  fireEvent.click(screen.getByLabelText('风险 1 引证 1'))
  fireEvent.click(screen.getByLabelText('我已核对风险 1 的原文，确认所选引证支持保留判断'))
}

it('defaults to an empty basic form; explicit fields produce the same source-bound packet', () => {
  const submit = vi.fn()
  render(<ChapterSourceReview state={state()} disabled={false} submit={submit} />)
  expect(screen.getByLabelText('逐项表单')).toBeChecked()
  expect(screen.getByLabelText('风险 1 处理方式')).toHaveValue('')
  expect(screen.queryByLabelText('原文风险复核 JSON')).not.toBeInTheDocument()
  fireEvent.click(screen.getByText('提交本单元来源复核'))
  expect(submit).not.toHaveBeenCalled()
  fillBasic()
  fireEvent.click(screen.getByText('提交本单元来源复核'))
  expect(submit).toHaveBeenCalledExactlyOnceWith('review_source_checks', { review: packet() })
})

it('any edit clears confirmation; needs-correction remains local and blocks submission', () => {
  const submit = vi.fn()
  render(<ChapterSourceReview state={state()} disabled={false} submit={submit} />)
  fillBasic()
  fireEvent.change(screen.getByLabelText('风险 1 保留理由'), { target: { value: '改变理由后必须重新明确确认原文。' } })
  expect(screen.getByLabelText('我已核对风险 1 的原文，确认所选引证支持保留判断')).not.toBeChecked()
  fireEvent.click(screen.getByText('提交本单元来源复核'))
  expect(submit).not.toHaveBeenCalled()
  fireEvent.change(screen.getByLabelText('风险 1 处理方式'), { target: { value: 'NEEDS_CORRECTION' } })
  expect(screen.getByRole('status')).toHaveTextContent('未修改候选或提交纠错')
  fireEvent.click(screen.getByText('提交本单元来源复核'))
  expect(submit).not.toHaveBeenCalled()
})

it('keeps advanced and basic drafts separate and does not silently replace conditions', () => {
  const submit = vi.fn()
  render(<ChapterSourceReview state={state()} disabled={false} submit={submit} />)
  fireEvent.click(screen.getByLabelText('高级 JSON'))
  fireEvent.change(screen.getByLabelText('原文风险复核 JSON'), { target: { value: JSON.stringify(packet()) } })
  fireEvent.click(screen.getByLabelText('逐项表单'))
  fireEvent.click(screen.getByText('提交本单元来源复核'))
  expect(submit).not.toHaveBeenCalled()
  fireEvent.click(screen.getByLabelText('高级 JSON'))
  expect(screen.getByLabelText('原文风险复核 JSON')).toHaveValue(JSON.stringify(packet()))
})

it('routes day-transition risks to explicit partition or advanced conditional review', () => {
  const value = state(), submit = vi.fn()
  value.snapshot.structure_source_checks!.current!.report.risks[0].code = 'SCENE_DAY_TRANSITION_REVIEW'
  render(<ChapterSourceReview state={value} disabled={false} submit={submit} />)
  expect(screen.getByText(/此项涉及跨日/)).toBeInTheDocument()
  expect(screen.queryByLabelText('风险 1 处理方式')).not.toBeInTheDocument()
  fireEvent.click(screen.getByText('提交本单元来源复核'))
  expect(submit).not.toHaveBeenCalled()
})

it('parent revision remount discards previously confirmed drafts', () => {
  const value = state(), submit = vi.fn()
  const { rerender } = render(<ChapterSourceReview key={value.revision} state={value} disabled={false} submit={submit} />)
  fillBasic()
  rerender(<ChapterSourceReview key={value.revision + 1} state={{ ...value, revision: value.revision + 1 }} disabled={false} submit={submit} />)
  expect(screen.getByLabelText('风险 1 处理方式')).toHaveValue('')
  fireEvent.click(screen.getByText('提交本单元来源复核'))
  expect(submit).not.toHaveBeenCalled()
})

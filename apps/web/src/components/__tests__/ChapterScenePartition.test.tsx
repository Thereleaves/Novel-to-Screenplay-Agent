import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import ChapterScenePartition from '../ChapterScenePartition'
import { partitionFixture } from '@/utils/__tests__/chapterPartitionFixture'

afterEach(cleanup)
const consent = '我已逐场核对覆盖、人物与引证，确认时间恢复未知、旧要点清空'

it('requires explicit drafts; editing ranges erases stale parts and approvals', () => {
  const { state } = partitionFixture(), submit = vi.fn()
  render(<ChapterScenePartition state={state} disabled={false} submit={submit} />)
  fireEvent.click(screen.getByText('提交按段落拆场（不调用模型）'))
  expect(submit).not.toHaveBeenCalled()
  fireEvent.click(screen.getByLabelText('在原段 2 前拆场'))
  expect(screen.getByLabelText('新场 1 概述')).toHaveValue('')
  fireEvent.change(screen.getByLabelText('新场 1 概述'), { target: { value: '旧范围草稿' } })
  fireEvent.click(screen.getByLabelText(consent))
  fireEvent.click(screen.getByLabelText('在原段 2 前拆场'))
  fireEvent.click(screen.getByLabelText('在原段 2 前拆场'))
  expect(screen.getByLabelText('新场 1 概述')).toHaveValue('')
  expect(screen.getByLabelText(consent)).not.toBeChecked()
  expect(submit).not.toHaveBeenCalled()
})

it('submits only explicit complete partition and revokes approval on evidence edits', () => {
  const { state, draft } = partitionFixture(), submit = vi.fn()
  render(<ChapterScenePartition state={state} disabled={false} submit={submit} />)
  fireEvent.click(screen.getByLabelText('在原段 2 前拆场'))
  draft.parts.forEach((p, i) => {
    fireEvent.change(screen.getByLabelText(`新场 ${i + 1} 概述`), { target: { value: p.summary } })
    fireEvent.change(screen.getByLabelText(`新场 ${i + 1} 分场依据`), { target: { value: p.reason } })
    fireEvent.click(screen.getByLabelText(new RegExp(`^新场 ${i + 1} 引证 1`)))
    fireEvent.click(screen.getByLabelText(`新场 ${i + 1} 出场人物：苏晚`))
  })
  fireEvent.change(screen.getByLabelText('整体拆场理由'), { target: { value: draft.reason } })
  fireEvent.click(screen.getByLabelText(consent))
  fireEvent.click(screen.getByLabelText('新场 2 出场人物：苏晚'))
  expect(screen.getByLabelText(consent)).not.toBeChecked()
  fireEvent.click(screen.getByLabelText('新场 2 出场人物：苏晚'))
  fireEvent.click(screen.getByLabelText(consent))
  fireEvent.click(screen.getByText('提交按段落拆场（不调用模型）'))
  expect(submit).toHaveBeenCalledTimes(1)
  expect(submit.mock.calls[0][0].decision.parts).toHaveLength(2)
})

it('cannot erase an existing confirmation to reopen partition editing', () => {
  const { state, boundary } = partitionFixture()
  boundary.confirmed_review_ids.push('confirmed')
  render(<ChapterScenePartition state={state} disabled={false} submit={vi.fn()} />)
  expect(screen.getByText(/按段落拆场不可用/)).toBeInTheDocument()
  expect(screen.queryByText('提交按段落拆场（不调用模型）')).not.toBeInTheDocument()
})

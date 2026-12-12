import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import ChapterStructureRestatement from '../ChapterStructureRestatement'
import { fixture } from '@/utils/__tests__/chapterRestatementFixture'

afterEach(cleanup)
it('requires explicit evidence and confirmation; edits revoke consent; sends no automatic requests', () => {
  const { state, draft } = fixture(), submit = vi.fn()
  render(<ChapterStructureRestatement state={state} disabled={false} submit={submit} />)
  expect(submit).not.toHaveBeenCalled()
  fireEvent.click(screen.getByText('提交单场结构修订（不调用模型）'))
  expect(submit).not.toHaveBeenCalled()
  fireEvent.change(screen.getByLabelText('修正后的场景概述'), { target: { value: draft.summary } })
  fireEvent.change(screen.getByLabelText('修正后的地点（未知留空）'), { target: { value: '' } })
  fireEvent.change(screen.getByLabelText('结构修订理由'), { target: { value: draft.reason } })
  fireEvent.click(screen.getByLabelText('结构引证 1'))
  const consent = screen.getByLabelText('我确认原文范围和人物不变，并接受时间恢复未知、旧要点清空')
  fireEvent.click(consent)
  fireEvent.change(screen.getByLabelText('结构修订理由'), { target: { value: draft.reason + '人工核对。' } })
  expect(consent).not.toBeChecked()
  fireEvent.click(consent)
  fireEvent.click(screen.getByText('提交单场结构修订（不调用模型）'))
  expect(submit).toHaveBeenCalledTimes(1)
  expect(submit.mock.calls[0][0].decision.revision_kind).toBe('RESTATE_SINGLE_SCENE')
})

it('confirmed boundary is explained rather than silently reset', () => {
  const { state, boundary } = fixture()
  boundary.confirmed_review_ids.push('reviewed')
  render(<ChapterStructureRestatement state={state} disabled={false} submit={vi.fn()} />)
  expect(screen.getByText(/单场结构纠错不可用/)).toBeInTheDocument()
  expect(screen.queryByText('提交单场结构修订（不调用模型）')).not.toBeInTheDocument()
})

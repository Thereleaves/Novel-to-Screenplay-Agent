import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import DraftPolish, { type Polish } from '../DraftPolish'
import { dimensions } from '@/utils/chapterQuality'

afterEach(cleanup)
const scene = { title: '车站', blocks: [
  { id: 'line', speaker: '小林', text: '你听见了吗？', kind: 'dialogue', source_ids: ['s'] },
] }
const props = {
  scenes: [scene], spans: [{ id: 's', original_text: '小林在雨中问。', paragraph_index: 0 }],
  busy: false, lastRead: '12:30',
}
function report(score: number) {
  return {
    gate: 'AWAITING_HUMAN_CONFIRMATION' as const,
    dimensions: Object.fromEntries(Object.keys(dimensions).map(key => [key, {
      score, reason: '核对长句', suggestion: '缩短铺垫', evidence: [{ line_id: 'line', quote: '听见' }],
    }])), constraints: {},
  }
}
function review(state: string): Polish {
  return { status: 'DONE', current: null, queue: [1], results: {
    1: { id: 'result', state, before: report(3), after: report(4),
      edits: [{ speaker: '小林', line_id: 'line', before: '你听见了吗？', after: '听见了吗？', reason: '更简短' }] },
  } }
}

it('requires consent for a new run and never starts one on page load', () => {
  const submit = vi.fn()
  render(<DraftPolish {...props} submit={submit} />)
  const start = screen.getByText('开始评分与优化').closest('button')!
  expect(start).toBeDisabled()
  expect(submit).not.toHaveBeenCalled()
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(start)
  expect(submit).toHaveBeenCalledWith('/optimize', { consent: true, scene: null })
  expect(start).toBeDisabled()
})

it('shows manual adoption above the scores and requires both checks for fidelity warnings', async () => {
  const submit = vi.fn()
  const job = review('BLOCKED')
  job.results[1].review_allowed = true
  render(<DraftPolish {...props} job={job} submit={submit} />)
  fireEvent.click(screen.getByText(/人工核对后可采用/))
  const apply = (await screen.findByText('采用本场优化稿')).closest('button')!
  expect(screen.getByText('五项总分 · 满分 25 分')).toBeVisible()
  expect(screen.getByText('+5')).toBeVisible()
  const checks = screen.getAllByRole('checkbox')
  fireEvent.click(checks[0])
  expect(apply).toBeDisabled()
  fireEvent.click(checks[1])
  expect(apply).toBeEnabled()
  fireEvent.click(apply)
  expect(submit).toHaveBeenCalledWith('/decision', {
    scene: 1, result_id: 'result', choice: 'accept', checked: true, risk_acknowledged: true,
  })
})

it('restores an adopted version only after confirmation', async () => {
  const submit = vi.fn()
  render(<DraftPolish {...props} job={review('APPLIED')} submit={submit} />)
  fireEvent.click(screen.getByText('第 1 场 · 车站'))
  fireEvent.click(await screen.findByText('恢复本场原稿'))
  expect(submit).not.toHaveBeenCalled()
  fireEvent.click(await screen.findByText('确认恢复'))
  expect(submit).toHaveBeenCalledWith('/decision', { scene: 1, result_id: 'result', choice: 'restore', checked: false })
})

it.each(['BLOCKED', 'PROPOSED'])('requires review before applying a %s scene', async state => {
  const submit = vi.fn()
  render(<DraftPolish {...props} job={review(state)} submit={submit} />)
  fireEvent.click(screen.getByText('第 1 场 · 车站'))
  const apply = (await screen.findByText('采用本场优化稿')).closest('button')!
  expect(apply).toBeDisabled()
  expect(screen.getAllByText('+1')).toHaveLength(5)
  expect(screen.getByText('听见了吗？')).toBeVisible()
  fireEvent.click(screen.getByText('查看小说原段和上下文'))
  expect(screen.getByText('小林在雨中问。')).toBeVisible()
  if (state === 'PROPOSED') {
    fireEvent.click(screen.getByRole('checkbox'))
    fireEvent.click(apply)
    expect(submit).toHaveBeenCalledWith('/decision', { scene: 1, result_id: 'result', choice: 'accept', checked: true })
  } else {
    fireEvent.click(apply)
    expect(submit).not.toHaveBeenCalled()
    fireEvent.click(screen.getByText('保留原稿'))
    expect(submit).toHaveBeenCalledWith('/decision', { scene: 1, result_id: 'result', choice: 'keep', checked: false })
  }
})

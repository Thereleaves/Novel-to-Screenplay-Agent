import { expect, it } from 'vitest'
import { resultAvailability } from '../resultAvailability'
import type { RunStatusVM } from '@/types/viewModels'

const run: RunStatusVM = { runId: 'r', projectId: 'p', phase: 'ADAPT',
  status: 'PENDING', progress: 0.35, reviewRequired: false }
it('distinguishes no run, pending, review, running, failed and missing completed artifacts', () => {
  expect(resultAvailability(null)).toContain('尚未选择运行')
  expect(resultAvailability(run)).toContain('继续台词分析或生成剧本')
  expect(resultAvailability({ ...run, reviewRequired: true })).toContain('存在待复核项')
  expect(resultAvailability({ ...run, status: 'RUNNING' })).toContain('任务正在执行')
  expect(resultAvailability({ ...run, status: 'FAILED', reviewRequired: true })).toContain('本次运行失败')
  expect(resultAvailability({ ...run, status: 'COMPLETED' })).toContain('产物不可用')
})

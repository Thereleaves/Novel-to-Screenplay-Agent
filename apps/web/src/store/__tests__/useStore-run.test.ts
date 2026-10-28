/**
 * Store run-related action tests — Phase 1
 *
 * Tests for run polling and state management in the Zustand store.
 * Covers setCurrentRun, stopRunPolling, startRunPolling (success,
 * terminal states, error handling, duplicate prevention), and
 * setCurrentProject's interaction with polling.
 */

import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { useStore } from '../useStore'
import type { RunStatusVM, ProjectVM } from '@/types/viewModels'

/* ─── mocks ─────────────────────────────────────────────────────────────── */

vi.mock('@/services/runService', () => ({
  getRunStatus: vi.fn(),
  startAnalyzeRun: vi.fn(),
}))

vi.mock('@/services/projectService', () => ({
  getProjects: vi.fn(),
  createProject: vi.fn(),
}))

vi.mock('@/services/structureService', () => ({
  getStoryStructure: vi.fn(),
}))

vi.mock('@/services/reviewService', () => ({
  getReviewItems: vi.fn(),
  acceptReviewDecision: vi.fn(),
}))

import { getRunStatus } from '@/services/runService'

/* ─── fixtures ──────────────────────────────────────────────────────────── */

function createMockRun(overrides: Partial<RunStatusVM> = {}): RunStatusVM {
  return {
    runId: 'run_test_001',
    projectId: 'proj_test_001',
    phase: 'ANALYZE',
    task: 'RESOLVE_CHARACTERS',
    status: 'RUNNING',
    progress: 0.5,
    reviewRequired: false,
    resultArtifactId: 'struct_proj_test_v001',
    ...overrides,
  }
}

function createMockProject(overrides: Partial<ProjectVM> = {}): ProjectVM {
  return {
    id: 'proj_test_001',
    name: '测试项目',
    targetFormat: 'short_drama',
    status: 'draft',
    currentVersion: 1,
    ...overrides,
  }
}

/* ─── test suite ────────────────────────────────────────────────────────── */

describe('useStore: run actions', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    // Reset store to initial state before each test
    useStore.setState(useStore.getInitialState())
    // Reset all mock call history
    vi.mocked(getRunStatus).mockReset()
  })

  afterEach(() => {
    // Ensure no polling leaks between tests
    useStore.getState().stopRunPolling()
    vi.useRealTimers()
  })

  /* ─── setCurrentRun ─────────────────────────────────────────────────── */

  it('stops polling at explicit ADAPT/PENDING rather than timing out', async () => {
    vi.mocked(getRunStatus).mockResolvedValue(createMockRun({ phase: 'ADAPT', status: 'PENDING' }))
    useStore.getState().startRunPolling('run_test_001')
    await vi.advanceTimersByTimeAsync(useStore.getState().runPollingIntervalMs)
    expect(useStore.getState().currentRun?.status).toBe('PENDING')
    expect(useStore.getState().runPollingInterval).toBeNull()
    expect(useStore.getState().runPollingTimeoutId).toBeNull()
  })

  it('does not restart polling when recovering ADAPT/PENDING from its URL', async () => {
    vi.mocked(getRunStatus).mockResolvedValue(createMockRun({ phase: 'ADAPT', status: 'PENDING' }))
    await useStore.getState().loadCurrentRun('run_test_001')
    expect(useStore.getState().currentRun?.phase).toBe('ADAPT')
    expect(useStore.getState().runPollingInterval).toBeNull()
  })

  it('does not commit or poll a URL recovery after its route becomes obsolete', async () => {
    let finish!: (run: RunStatusVM) => void
    vi.mocked(getRunStatus).mockImplementation(() => new Promise((resolve) => { finish = resolve }))
    let active = true
    const pending = useStore.getState().loadCurrentRun('run_test_001', {
      projectId: 'proj_test_001', isCurrent: () => active,
    })
    active = false
    finish(createMockRun())
    await pending
    expect(useStore.getState().currentRun).toBeNull()
    expect(useStore.getState().runPollingInterval).toBeNull()
  })

  it('rejects another project before committing a recovered run', async () => {
    vi.mocked(getRunStatus).mockResolvedValue(createMockRun({ projectId: 'other' }))
    await useStore.getState().loadCurrentRun('run_test_001', {
      projectId: 'proj_test_001', isCurrent: () => true,
    })
    expect(useStore.getState().currentRun).toBeNull()
    expect(useStore.getState().error).toContain('不属于当前项目')
    expect(useStore.getState().runPollingInterval).toBeNull()
  })

  describe('setCurrentRun', () => {
    it('sets the run correctly', () => {
      const run = createMockRun()
      useStore.getState().setCurrentRun(run)
      expect(useStore.getState().currentRun).toEqual(run)
    })

    it('can set run to null', () => {
      useStore.getState().setCurrentRun(createMockRun())
      expect(useStore.getState().currentRun).not.toBeNull()

      useStore.getState().setCurrentRun(null)
      expect(useStore.getState().currentRun).toBeNull()
    })
  })

  /* ─── stopRunPolling ────────────────────────────────────────────────── */

  describe('stopRunPolling', () => {
    it('clears polling state', () => {
      // Start polling first
      const mockRun = createMockRun()
      vi.mocked(getRunStatus).mockResolvedValue(mockRun)
      useStore.getState().startRunPolling('run_test_001')

      // Verify polling is active
      expect(useStore.getState().runPollingInterval).not.toBeNull()
      expect(useStore.getState().runPollingTimeoutId).not.toBeNull()
      expect(useStore.getState().runPollingStartedAt).not.toBeNull()

      // Simulate some errors to verify they get reset
      useStore.setState({ runPollingErrorCount: 2 })
      expect(useStore.getState().runPollingErrorCount).toBe(2)

      // Stop polling
      useStore.getState().stopRunPolling()

      // Verify all polling state is cleared
      expect(useStore.getState().runPollingInterval).toBeNull()
      expect(useStore.getState().runPollingTimeoutId).toBeNull()
      expect(useStore.getState().runPollingErrorCount).toBe(0)
      expect(useStore.getState().runPollingStartedAt).toBeNull()
    })

    it('is safe to call when not polling', () => {
      // Should not throw when there is no active polling
      expect(() => useStore.getState().stopRunPolling()).not.toThrow()
      expect(useStore.getState().runPollingInterval).toBeNull()
      expect(useStore.getState().runPollingErrorCount).toBe(0)
    })
  })

  /* ─── startRunPolling: success path ─────────────────────────────────── */

  describe('startRunPolling', () => {
    it('advances progress on success', async () => {
      const mockRun = createMockRun({ progress: 0.75 })
      vi.mocked(getRunStatus).mockResolvedValue(mockRun)

      useStore.getState().startRunPolling('run_test_001')

      // Advance time by one polling interval
      vi.advanceTimersByTime(useStore.getState().runPollingIntervalMs)
      // Flush microtasks so the async interval callback completes
      await Promise.resolve()

      expect(useStore.getState().currentRun).toEqual(mockRun)
      expect(useStore.getState().currentRun?.progress).toBe(0.75)
      expect(useStore.getState().runPollingErrorCount).toBe(0)
    })

    /* ─── startRunPolling: terminal states ──────────────────────────── */

    it('stops on terminal status (COMPLETED)', async () => {
      const completedRun = createMockRun({
        status: 'COMPLETED',
        progress: 1.0,
        resultArtifactId: 'struct_proj_test_v002',
      })
      vi.mocked(getRunStatus).mockResolvedValue(completedRun)

      useStore.getState().startRunPolling('run_test_001')

      // Polling should be active initially
      expect(useStore.getState().runPollingInterval).not.toBeNull()

      // Advance time by one interval
      vi.advanceTimersByTime(useStore.getState().runPollingIntervalMs)
      await Promise.resolve()

      // Verify polling stopped because run is COMPLETED
      expect(useStore.getState().runPollingInterval).toBeNull()
      expect(useStore.getState().runPollingTimeoutId).toBeNull()
      expect(useStore.getState().currentRun?.status).toBe('COMPLETED')
      expect(useStore.getState().currentRun?.progress).toBe(1.0)
    })

    it('stops on terminal status (FAILED)', async () => {
      const failedRun = createMockRun({
        status: 'FAILED',
        progress: 0.3,
        error: {
          code: 'PARSE_FAILED',
          message: '无法解析文件格式',
          phase: 'INGEST',
          task: 'PARSE_SOURCE',
          retryable: false,
        },
      })
      vi.mocked(getRunStatus).mockResolvedValue(failedRun)

      useStore.getState().startRunPolling('run_test_001')

      expect(useStore.getState().runPollingInterval).not.toBeNull()

      // Advance time by one interval
      vi.advanceTimersByTime(useStore.getState().runPollingIntervalMs)
      await Promise.resolve()

      // Verify polling stopped because run is FAILED
      expect(useStore.getState().runPollingInterval).toBeNull()
      expect(useStore.getState().runPollingTimeoutId).toBeNull()
      expect(useStore.getState().currentRun?.status).toBe('FAILED')
      expect(useStore.getState().currentRun?.error?.code).toBe('PARSE_FAILED')
    })

    it('stops on terminal status (WAITING_REVIEW)', async () => {
      const reviewRun = createMockRun({
        status: 'WAITING_REVIEW',
        progress: 0.9,
        reviewRequired: true,
      })
      vi.mocked(getRunStatus).mockResolvedValue(reviewRun)

      useStore.getState().startRunPolling('run_test_001')

      vi.advanceTimersByTime(useStore.getState().runPollingIntervalMs)
      await Promise.resolve()

      expect(useStore.getState().runPollingInterval).toBeNull()
      expect(useStore.getState().currentRun?.status).toBe('WAITING_REVIEW')
    })

    /* ─── startRunPolling: error handling ───────────────────────────── */

    it('stops after max errors', async () => {
      const errorMessage = 'Network error'
      vi.mocked(getRunStatus).mockRejectedValue(new Error(errorMessage))

      useStore.getState().startRunPolling('run_test_001')

      const intervalMs = useStore.getState().runPollingIntervalMs
      const maxErrors = useStore.getState().runPollingMaxErrors

      // Advance through maxErrors consecutive errors
      for (let i = 0; i < maxErrors; i++) {
        vi.advanceTimersByTime(intervalMs)
        await Promise.resolve()
      }

      // Verify polling stopped after max errors
      expect(useStore.getState().runPollingInterval).toBeNull()
      expect(useStore.getState().runPollingTimeoutId).toBeNull()
      // stopRunPolling resets error count to 0
      expect(useStore.getState().runPollingErrorCount).toBe(0)
      // Error message should be surfaced
      expect(useStore.getState().error).toBeTruthy()
      expect(useStore.getState().error).toContain(errorMessage)
      expect(useStore.getState().error).toContain(`${maxErrors} 次`)
    })

    it('resets error count on success after intermittent errors', async () => {
      let callCount = 0
      vi.mocked(getRunStatus).mockImplementation(async () => {
        callCount++
        if (callCount <= 2) {
          throw new Error('Temporary error')
        }
        return createMockRun({ progress: 0.8 })
      })

      useStore.getState().startRunPolling('run_test_001')

      const intervalMs = useStore.getState().runPollingIntervalMs

      // First error
      vi.advanceTimersByTime(intervalMs)
      await Promise.resolve()
      expect(useStore.getState().runPollingErrorCount).toBe(1)

      // Second error
      vi.advanceTimersByTime(intervalMs)
      await Promise.resolve()
      expect(useStore.getState().runPollingErrorCount).toBe(2)

      // Third call succeeds — error count should reset
      vi.advanceTimersByTime(intervalMs)
      await Promise.resolve()
      expect(useStore.getState().runPollingErrorCount).toBe(0)
      expect(useStore.getState().currentRun?.progress).toBe(0.8)
      // Polling should still be active (run is still RUNNING)
      expect(useStore.getState().runPollingInterval).not.toBeNull()
    })

    /* ─── startRunPolling: duplicate prevention ─────────────────────── */

    it('does not create duplicate polling when called twice', async () => {
      const mockRun = createMockRun()
      vi.mocked(getRunStatus).mockResolvedValue(mockRun)

      useStore.getState().startRunPolling('run_test_001')

      // Capture the first interval ID
      const firstIntervalId = useStore.getState().runPollingInterval
      expect(firstIntervalId).not.toBeNull()

      // Call startRunPolling again (same run)
      useStore.getState().startRunPolling('run_test_001')

      const secondIntervalId = useStore.getState().runPollingInterval
      expect(secondIntervalId).not.toBeNull()

      // The interval reference should be different (old cleared, new created)
      // but there should still be only one active interval
      expect(secondIntervalId).not.toBe(firstIntervalId)

      // Reset mock call history to count fresh calls
      vi.mocked(getRunStatus).mockClear()

      // Advance time by one interval
      vi.advanceTimersByTime(useStore.getState().runPollingIntervalMs)
      await Promise.resolve()

      // getRunStatus should have been called exactly once (not twice from duplicate polling)
      expect(getRunStatus).toHaveBeenCalledTimes(1)
    })
  })

  /* ─── setCurrentProject stops polling ─────────────────────────────────── */

  describe('setCurrentProject', () => {
    it('stops existing polling when switching projects', () => {
      // Start polling
      const mockRun = createMockRun()
      vi.mocked(getRunStatus).mockResolvedValue(mockRun)
      useStore.getState().startRunPolling('run_test_001')

      // Verify polling is active
      expect(useStore.getState().runPollingInterval).not.toBeNull()
      expect(useStore.getState().runPollingTimeoutId).not.toBeNull()

      // Switch to a different project
      const newProject = createMockProject({
        id: 'proj_new_002',
        name: '新项目',
      })
      useStore.getState().setCurrentProject(newProject)

      // Verify polling was stopped
      expect(useStore.getState().runPollingInterval).toBeNull()
      expect(useStore.getState().runPollingTimeoutId).toBeNull()
      expect(useStore.getState().runPollingErrorCount).toBe(0)

      // Verify project was updated
      expect(useStore.getState().currentProject).toEqual(newProject)
      expect(useStore.getState().currentProject?.id).toBe('proj_new_002')
    })

    it('stops polling when setting currentProject to null', () => {
      // Start polling
      const mockRun = createMockRun()
      vi.mocked(getRunStatus).mockResolvedValue(mockRun)
      useStore.getState().startRunPolling('run_test_001')

      expect(useStore.getState().runPollingInterval).not.toBeNull()

      // Clear current project
      useStore.getState().setCurrentProject(null)

      expect(useStore.getState().runPollingInterval).toBeNull()
      expect(useStore.getState().currentProject).toBeNull()
    })
  })
})

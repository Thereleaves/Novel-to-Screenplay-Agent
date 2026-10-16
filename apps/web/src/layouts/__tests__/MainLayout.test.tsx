/**
 * MainLayout run-locator tests — D2 refresh recovery
 *
 * Verifies the URL-based run locator behaviour:
 * 1. When a current run exists, its id is persisted into the URL (?run=)
 *    so a page refresh can restore it.
 * 2. When the URL carries a run id but the store is empty (fresh reload),
 *    the layout restores the run from the real backend via loadCurrentRun.
 * 3. A run that belongs to another project is rejected (store cleared,
 *    query param dropped).
 * 4. A run that cannot be restored (not found / backend unavailable)
 *    clears the query param and surfaces a warning.
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, cleanup, waitFor, act } from '@testing-library/react'
import { message } from 'antd'
import MainLayout from '../MainLayout'
import type { RunStatusVM } from '@/types/viewModels'

const mocks = vi.hoisted(() => {
  const navigate = vi.fn()
  const setDrawerOpen = vi.fn()
  const setCurrentRun = vi.fn()
  const loadCurrentRun = vi.fn()
  const location = { pathname: '/projects/proj_test_001/structure', search: '' }
  const state: Record<string, unknown> = {
    currentProject: null,
    currentRun: null,
    drawerOpen: false,
    setDrawerOpen,
    loadCurrentRun,
    setCurrentRun,
  }
  return { navigate, setDrawerOpen, setCurrentRun, loadCurrentRun, location, state }
})

vi.mock('react-router-dom', () => ({
  useParams: () => ({ projectId: 'proj_test_001' }),
  useNavigate: () => mocks.navigate,
  useLocation: () => mocks.location,
  Outlet: () => null,
}))

vi.mock('@/store/useStore', () => {
  const useStore = () => mocks.state
  useStore.getState = () => mocks.state
  return { useStore }
})

vi.mock('@/components/RunDrawer', () => ({ default: () => null }))

// antd renders in jsdom only with matchMedia polyfilled
// eslint-disable-next-line @typescript-eslint/no-explicit-any
;(window as any).matchMedia =
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (window as any).matchMedia ||
  ((query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: () => {},
    removeListener: () => {},
    addEventListener: () => {},
    removeEventListener: () => {},
    dispatchEvent: () => false,
  }))

/* ─── fixtures ──────────────────────────────────────────────────────────── */

const run: RunStatusVM = {
  runId: 'run_test_001',
  projectId: 'proj_test_001',
  phase: 'ADAPT',
  task: 'ADAPT_SCENE',
  status: 'COMPLETED',
  progress: 1.0,
  reviewRequired: false,
  resultArtifactId: 'struct:proj_test:v001',
}

beforeEach(() => {
  cleanup()
  mocks.navigate.mockClear()
  mocks.setDrawerOpen.mockClear()
  mocks.setCurrentRun.mockClear()
  mocks.loadCurrentRun.mockReset()
  mocks.loadCurrentRun.mockResolvedValue(undefined)
  mocks.location.search = ''
  mocks.state.currentRun = null
  mocks.state.currentProject = null
  mocks.setCurrentRun.mockImplementation((value) => { mocks.state.currentRun = value })
})

describe('MainLayout run locator', () => {
  it('keeps the explicit URL run while replacing an old in-memory run', () => {
    mocks.state.currentRun = run
    mocks.location.search = '?run=run_new_002'
    mocks.loadCurrentRun.mockImplementation(() => new Promise(() => {}))
    render(<MainLayout />)
    expect(mocks.navigate).not.toHaveBeenCalled()
    expect(mocks.state.currentRun).toBeNull()
    expect(mocks.loadCurrentRun).toHaveBeenCalledWith('run_new_002', expect.any(Object))
  })

  it('invalidates recovery on unmount and ignores its late completion', async () => {
    mocks.location.search = '?run=run_test_001'
    let done!: () => void
    mocks.loadCurrentRun.mockImplementation(() => new Promise<void>((resolve) => { done = resolve }))
    const view = render(<MainLayout />)
    const context = mocks.loadCurrentRun.mock.calls[0][1]
    expect(context.isCurrent()).toBe(true)
    view.unmount()
    expect(context.isCurrent()).toBe(false)
    await act(async () => { done() })
    expect(mocks.navigate).not.toHaveBeenCalled()
  })

  it('ignores the previous recovery when the URL changes without unmounting', async () => {
    mocks.location.search = '?run=run_old'
    let finishOld!: () => void
    mocks.loadCurrentRun.mockImplementationOnce(() => new Promise<void>((resolve) => { finishOld = resolve }))
    mocks.loadCurrentRun.mockImplementationOnce(() => new Promise(() => {}))
    const view = render(<MainLayout />)
    const oldContext = mocks.loadCurrentRun.mock.calls[0][1]
    mocks.location.search = '?run=run_new&tab=details'
    view.rerender(<MainLayout />)
    expect(oldContext.isCurrent()).toBe(false)
    expect(mocks.loadCurrentRun.mock.calls[1][1].isCurrent()).toBe(true)
    await act(async () => { finishOld() })
    expect(mocks.navigate).not.toHaveBeenCalled()
  })

  it('persists the current run id into the URL (?run=)', async () => {
    mocks.state.currentRun = run

    render(<MainLayout />)

    await waitFor(() => {
      expect(mocks.navigate).toHaveBeenCalledWith(
        expect.stringContaining('run=run_test_001'),
        { replace: true },
      )
    })
  })

  it('restores a run from the URL after refresh (store empty)', async () => {
    mocks.location.search = '?run=run_test_001'
    mocks.loadCurrentRun.mockImplementation(() => {
      mocks.state.currentRun = run
      return Promise.resolve()
    })

    render(<MainLayout />)

    await waitFor(() => {
      expect(mocks.loadCurrentRun).toHaveBeenCalledWith('run_test_001', expect.any(Object))
    })
    // Successful same-project restore must not clear or reject anything.
    await new Promise((resolve) => setTimeout(resolve, 20))
    expect(mocks.state.currentRun).toEqual(run)
  })

  it('rejects a URL run that belongs to another project', async () => {
    mocks.location.search = '?run=run_other_001'
    mocks.loadCurrentRun.mockImplementation(() => {
      mocks.state.currentRun = { ...run, runId: 'run_other_001', projectId: 'proj_other_001' }
      return Promise.resolve()
    })

    const warningSpy = vi
      .spyOn(message, 'warning')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      .mockImplementation(() => ({}) as any)
    try {
      render(<MainLayout />)

      await waitFor(() => {
        expect(mocks.setCurrentRun).toHaveBeenCalledWith(null)
      })
      expect(mocks.navigate).toHaveBeenCalledWith(
        { pathname: '/projects/proj_test_001/structure', search: '' },
        { replace: true },
      )
      expect(warningSpy).toHaveBeenCalled()
    } finally {
      warningSpy.mockRestore()
    }
  })

  it('clears the query param when the run cannot be restored', async () => {
    mocks.location.search = '?run=run_gone_001'
    mocks.loadCurrentRun.mockImplementation(() => {
      mocks.state.currentRun = null // not found / backend unavailable
      return Promise.resolve()
    })

    const warningSpy = vi
      .spyOn(message, 'warning')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      .mockImplementation(() => ({}) as any)
    try {
      render(<MainLayout />)

      await waitFor(() => {
        expect(mocks.navigate).toHaveBeenCalledWith(
          { pathname: '/projects/proj_test_001/structure', search: '' },
          { replace: true },
        )
      })
      expect(warningSpy).toHaveBeenCalled()
    } finally {
      warningSpy.mockRestore()
    }
  })
})

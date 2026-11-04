import { beforeEach, afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, act } from '@testing-library/react'
import '@testing-library/jest-dom'
import StructureReviewPanel from '../StructureReviewPanel'
import { useStore } from '@/store/useStore'
import type { StructureReviewVM } from '@/services/structureReviewService'
import { loadStructureReview, saveStructureDecision, continueReviewedStructure } from '@/services/structureReviewService'

vi.mock('@/services/structureReviewService', () => ({
  loadStructureReview: vi.fn(), saveStructureDecision: vi.fn(), continueReviewedStructure: vi.fn(),
}))

const snapshot: StructureReviewVM = {
  artifactId: 'structure:p:v1', fingerprint: 'hash1',
  run: { runId: 'r', projectId: 'p', phase: 'REVIEW', task: 'EXTRACT_STRUCTURE',
    status: 'WAITING_REVIEW', reviewRequired: true, progress: 0.35 },
  conflicts: [], pending: [{ id: 'char:p:0001', label: '角色：林澈', evidence: ['林澈说话。'] }],
  canConfirm: true, canContinue: false,
}
const ready: StructureReviewVM = { ...snapshot, fingerprint: 'hash2', artifactId: 'structure:p:v2',
  pending: [], canContinue: true, run: { ...snapshot.run, status: 'PENDING', reviewRequired: false } }

beforeEach(() => {
  vi.clearAllMocks()
  useStore.setState(useStore.getInitialState())
  useStore.setState({ currentRun: snapshot.run, loadStoryStructure: vi.fn().mockResolvedValue(undefined),
    startRunPolling: vi.fn() })
  vi.mocked(loadStructureReview).mockResolvedValue(snapshot)
})
afterEach(() => { cleanup(); useStore.getState().stopRunPolling() })

describe('structure review interaction boundaries', () => {
  it('does not continue or save on load; pending blocks continuation', async () => {
    render(<StructureReviewPanel runId="r" />)
    await screen.findByText('角色：林澈')
    expect(screen.getByRole('button', { name: '继续台词分析' })).toBeDisabled()
    expect(saveStructureDecision).not.toHaveBeenCalled()
    expect(continueReviewedStructure).not.toHaveBeenCalled()
  })

  it('reuses the decision ID after a lost response and refreshes current authority', async () => {
    vi.mocked(saveStructureDecision).mockRejectedValueOnce(new Error('network lost')).mockResolvedValue(snapshot)
    render(<StructureReviewPanel runId="r" />)
    fireEvent.click(await screen.findByRole('button', { name: '确认该结构项' }))
    await screen.findByText('network lost')
    vi.mocked(loadStructureReview).mockResolvedValue(ready)
    fireEvent.click(screen.getByRole('button', { name: '确认该结构项' }))
    await waitFor(() => expect(screen.getByRole('button', { name: '继续台词分析' })).toBeEnabled())
    const calls = vi.mocked(saveStructureDecision).mock.calls
    expect(calls[0][2]).toBe(calls[1][2])
    expect(useStore.getState().currentRun?.status).toBe('PENDING')
    expect(continueReviewedStructure).not.toHaveBeenCalled()
  })

  it('shows a stale decision without clearing review or dispatching models', async () => {
    vi.mocked(saveStructureDecision).mockRejectedValue(new Error('结构版本已变化'))
    render(<StructureReviewPanel runId="r" />)
    fireEvent.click(await screen.findByRole('button', { name: '确认该结构项' }))
    await screen.findByText('结构版本已变化')
    expect(screen.getByRole('button', { name: '继续台词分析' })).toBeDisabled()
    expect(useStore.getState().currentRun?.reviewRequired).toBe(true)
  })

  it('ignores a late acceptance after switching runs', async () => {
    let resolve!: (value: StructureReviewVM) => void
    vi.mocked(saveStructureDecision).mockReturnValue(new Promise(r => { resolve = r }))
    const view = render(<StructureReviewPanel runId="r" />)
    fireEvent.click(await screen.findByRole('button', { name: '确认该结构项' }))
    view.unmount()
    useStore.setState({ currentRun: { ...snapshot.run, runId: 'other', projectId: 'other' } })
    await act(async () => { resolve(ready) })
    expect(useStore.getState().currentRun?.runId).toBe('other')
    expect(loadStructureReview).toHaveBeenCalledTimes(1)
  })

  it('continues only on explicit action and starts polling the claimed run', async () => {
    vi.mocked(loadStructureReview).mockResolvedValue(ready)
    const running = { ...ready.run, phase: 'ANALYZE' as const, status: 'RUNNING' as const }
    vi.mocked(continueReviewedStructure).mockResolvedValue(running)
    render(<StructureReviewPanel runId="r" />)
    await waitFor(() => expect(screen.getByRole('button', { name: '继续台词分析' })).toBeEnabled())
    expect(continueReviewedStructure).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: '继续台词分析' }))
    await waitFor(() => expect(useStore.getState().startRunPolling).toHaveBeenCalledWith('r'))
    expect(useStore.getState().currentRun).toEqual(running)
  })
})

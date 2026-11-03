import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import StructureConfirm from '../StructureConfirm'
import { useStore } from '@/store/useStore'
import { toStructureVM } from '@/adapters'
import fixture from '../../../tests/fixtures/runtime.json'
import type { StructureSnapshotResponse } from '@/api/types'
import type { RunStatusVM } from '@/types/viewModels'

const apiMode = vi.hoisted(() => ({ mock: false }))
vi.mock('@/api/client', async (importOriginal) => ({
  ...await importOriginal<typeof import('@/api/client')>(),
  get USE_MOCK_API() { return apiMode.mock },
}))
vi.mock('@/services/structureService', () => ({ getStoryStructure: vi.fn() }))
import { getStoryStructure } from '@/services/structureService'

const analyzing: RunStatusVM = {
  runId: fixture.structure.run_status.run_id, projectId: 'proj_demo',
  phase: 'ANALYZE', status: 'RUNNING', progress: 0, reviewRequired: false,
}

beforeEach(() => {
  apiMode.mock = false
  vi.stubGlobal('matchMedia', () => ({
    matches: false, addListener: vi.fn(), removeListener: vi.fn(),
    addEventListener: vi.fn(), removeEventListener: vi.fn(),
  }))
  useStore.setState(useStore.getInitialState())
  useStore.setState({ currentProject: {
    id: 'proj_demo', name: 'Uploaded text', targetFormat: 'short_drama',
    status: 'draft', currentVersion: 1,
  }, currentRun: analyzing })
  vi.mocked(getStoryStructure).mockReset()
})

afterEach(() => {
  cleanup()
  useStore.getState().stopRunPolling()
  vi.unstubAllGlobals()
})

function openPage() {
  return render(<MemoryRouter initialEntries={['/projects/proj_demo/structure']}>
    <Routes><Route path="/projects/:projectId/structure" element={<StructureConfirm />} /></Routes>
  </MemoryRouter>)
}

describe('StructureConfirm: uploaded analysis lifecycle', () => {
  it.each([false, true])('review banner reflects actual mock mode: %s', async (mock) => {
    apiMode.mock = mock
    const snapshot = toStructureVM(fixture.structure as StructureSnapshotResponse)
    vi.mocked(getStoryStructure).mockResolvedValue(snapshot)
    useStore.setState({ currentRun: snapshot.runStatus!, loadReviewItems: vi.fn().mockResolvedValue(undefined) })
    openPage()
    const tab = await screen.findByRole('tab', { name: /评审 \(D2\)$/ })
    fireEvent.click(tab)
    expect(screen.queryByText('Mock 模式') !== null).toBe(mock)
    expect(screen.queryByText('评审接口当前使用 Mock 数据，后端实现后将自动切换') !== null).toBe(mock)
  })

  it('waits for ANALYZE, then loads the snapshot when polling reaches REVIEW', async () => {
    const snapshot = toStructureVM(fixture.structure as StructureSnapshotResponse)
    vi.mocked(getStoryStructure).mockResolvedValue(snapshot)
    openPage()
    expect(getStoryStructure).not.toHaveBeenCalled()
    await act(async () => { useStore.getState().setCurrentRun(snapshot.runStatus!) })
    await waitFor(() => expect(getStoryStructure).toHaveBeenCalledWith(analyzing.runId))
    expect(screen.queryByText('该功能暂未接通后端')).not.toBeInTheDocument()
    expect(useStore.getState().storyStructure?.artifactId).toBe(snapshot.artifactId)
  })

  it('shows a safe analysis failure without requesting a nonexistent snapshot', async () => {
    openPage()
    await act(async () => {
      useStore.getState().setCurrentRun({ ...analyzing, status: 'FAILED', error: {
        code: 'ANALYZE_PROVIDER_UNAVAILABLE', message: '模型服务未配置或不可用，未发布结构。',
        phase: 'ANALYZE', retryable: false,
      } })
    })
    expect(screen.getByText('结构分析失败')).toBeInTheDocument()
    expect(screen.getByText('模型服务未配置或不可用，未发布结构。')).toBeInTheDocument()
    expect(getStoryStructure).not.toHaveBeenCalled()
  })
})

/**
 * ComparePage runtime-consumption tests — D frontend integration
 *
 * Verifies the acceptance behaviour on the 原文—剧本对照视图:
 * 1. Backend not scheduled (no runId / no sourceId) ⇒ the store exposes
 *    *NotAvailable flags and the page renders "暂未接通" instead of
 *    claiming the task completed.
 * 2. Run + source scheduled and artifacts materialized ⇒ the page renders
 *    the screenplay blocks / validation issues / source spans (real
 *    consumption of the view models — no placeholder, no fake completion).
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, cleanup, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import ComparePage from '../ComparePage'
import type {
  RunStatusVM,
  ScreenplayVM,
  ValidationReportVM,
  CharacterVM,
  SourceSpanVM,
} from '@/types/viewModels'

/* ─── mocks (hoisted) ───────────────────────────────────────────────────── */

const mocks = vi.hoisted(() => {
  const state: Record<string, unknown> = {
    currentRun: null,
    currentSourceId: null,
    screenplay: null,
    screenplayLoading: false,
    screenplayNotAvailable: false,
    validationReport: null,
    validationLoading: false,
    validationNotAvailable: false,
    rolebooks: [],
    rolebookLoading: false,
    rolebookNotAvailable: false,
    characters: null,
    charactersLoading: false,
    charactersNotAvailable: false,
    sourceSpans: [],
    sourceSpansLoading: false,
    loadRunResults: vi.fn(),
    loadStoryStructure: vi.fn(),
    loadSourceSpans: vi.fn(),
  }
  return { state }
})

vi.mock('react-router-dom', () => ({
  useParams: () => ({ projectId: 'proj_test_001' }),
  useNavigate: () => vi.fn(),
  Link: ({ children }: { children: React.ReactNode }) => children,
}))

vi.mock('@/store/useStore', () => {
  const useStore = () => mocks.state
  useStore.getState = () => mocks.state
  return { useStore }
})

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

const char: CharacterVM = {
  id: 'char_linche',
  canonical_name: '林澈',
  name: '林澈',
  aliases: [],
  role_type: 'protagonist',
  traits: [],
  knowledge: [],
  confidence: 1,
  review_status: 'CONFIRMED',
}

const screenplay: ScreenplayVM = {
  schema_version: '0.1',
  project_id: 'proj_test_001',
  version: 1,
  scenes: [
    {
      id: 'sp_scene_001',
      source_scene_id: 'scene_001',
      cast_ids: ['char_linche'],
      blocks: [
        {
          id: 'blk_001',
          scene_id: 'sp_scene_001',
          block_type: 'heading',
          line_id: null,
          speaker_id: null,
          text: '内景 · 废弃仓库 · 夜',
          source_span_ids: ['src:doc_01:003:0042'],
          transformation_type: 'QUOTE',
          confidence: 0.95,
          rationale: null,
        },
        {
          id: 'blk_002',
          scene_id: 'sp_scene_001',
          block_type: 'dialogue',
          line_id: 'dlg_001',
          speaker_id: 'char_linche',
          text: '你们追得还真紧。',
          source_span_ids: ['src:doc_01:003:0042'],
          transformation_type: 'QUOTE',
          confidence: 0.9,
          rationale: null,
        },
      ],
    },
  ],
}

const validation: ValidationReportVM = {
  project_id: 'proj_test_001',
  version: 1,
  issues: [
    {
      code: 'EVIDENCE_GAP',
      severity: 'warning',
      message: '台词缺少原文证据',
      scene_id: null,
      block_id: null,
      suggestion: null,
    },
  ],
}

const span: SourceSpanVM = {
  id: 'src:doc_01:003:0042',
  documentId: 'doc_01',
  chapterIndex: 3,
  paragraphIndex: 42,
  originalText: '林澈猛地站起来。',
  normalizedText: '林澈猛地站起来。',
  text: '林澈猛地站起来。',
}

/* ─── tests ─────────────────────────────────────────────────────────────── */

describe('ComparePage: runtime consumption', () => {
  it('renders evidence and screenplay when the validation report is still null', async () => {
    Object.assign(mocks.state, {
      currentRun: run, currentSourceId: 'doc_01', screenplay, validationReport: null,
      characters: [char], sourceSpans: [span], rolebooks: [],
      screenplayNotAvailable: false, validationNotAvailable: false,
      rolebookNotAvailable: false, charactersNotAvailable: false,
    })
    render(<ComparePage />)
    expect(await screen.findByText('校验报告尚未就绪')).toBeInTheDocument()
    expect(screen.getAllByText(/你们追得还真紧/).length).toBeGreaterThan(0)
  })
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(mocks.state.loadRunResults as ReturnType<typeof vi.fn>).mockResolvedValue(undefined)
    vi.mocked(mocks.state.loadStoryStructure as ReturnType<typeof vi.fn>).mockResolvedValue(undefined)
    vi.mocked(mocks.state.loadSourceSpans as ReturnType<typeof vi.fn>).mockResolvedValue(undefined)
    cleanup()
    mocks.state.error = null
  })

  it('shows a real request failure instead of calling it a not-ready artifact', async () => {
    Object.assign(mocks.state, { currentRun: run, currentSourceId: 'doc_01',
      screenplay: null, characters: [char], error: '读取产物失败：500',
      screenplayNotAvailable: false, validationNotAvailable: false,
      rolebookNotAvailable: false, charactersNotAvailable: false })
    render(<ComparePage />)
    expect(await screen.findByText('读取产物失败：500')).toBeInTheDocument()
    expect(screen.queryByText('剧本尚未就绪，请先完成复核并继续生成')).not.toBeInTheDocument()
  })

  it('explains no run is selected without claiming the feature is unimplemented', async () => {
    // Backend not scheduled ⇒ no runId ⇒ store sets NotAvailable flags.
    Object.assign(mocks.state, {
      currentRun: null,
      currentSourceId: null,
      screenplay: null,
      validationReport: null,
      rolebooks: [],
      characters: null,
      sourceSpans: [],
      screenplayNotAvailable: true,
      rolebookNotAvailable: true,
      validationNotAvailable: true,
      charactersNotAvailable: true,
    })

    render(<ComparePage />)

    // Page must NOT claim completion — it renders the "not connected" state.
    expect(await screen.findByText('当前暂无可对照的结果')).toBeInTheDocument()
    // No screenplay content is fabricated.
    expect(screen.queryByText(/你们追得还真紧/)).not.toBeInTheDocument()
  })

  it('renders screenplay blocks and validation issues when run data is ready', async () => {
    Object.assign(mocks.state, {
      currentRun: run,
      currentSourceId: 'doc_01',
      screenplay,
      validationReport: validation,
      rolebooks: [],
      characters: [char],
      sourceSpans: [span],
      screenplayNotAvailable: false,
      rolebookNotAvailable: false,
      validationNotAvailable: false,
      charactersNotAvailable: false,
    })

    render(<ComparePage />)

    // Real data from the view models is rendered.
    expect(await screen.findByText('内景 · 废弃仓库 · 夜')).toBeInTheDocument()
    await waitFor(() => {
      expect(screen.getByText('你们追得还真紧。')).toBeInTheDocument()
    })
    expect(screen.getByText('台词缺少原文证据')).toBeInTheDocument()
    expect(screen.getByText('林澈猛地站起来。')).toBeInTheDocument()
    expect(screen.queryByText('该功能暂未接通后端')).not.toBeInTheDocument()
  })
})

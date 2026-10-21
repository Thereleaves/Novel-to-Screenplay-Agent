/**
 * Store runtime five-endpoint loading tests — D side
 *
 * Verifies that the store wiring for the Runtime five endpoints honours the
 * acceptance criteria:
 *
 * 1. When the backend has NOT scheduled a run (no runId) or a source has not
 *    been uploaded (no sourceId), the store sets the *NotAvailable flags and
 *    clears the data — pages must render "暂未接通" and must NOT claim the
 *    task completed.
 * 2. On success the store fills the view-model state produced by the adapter
 *    layer (never raw DTOs).
 * 3. feature_not_available errors (501 NOT_IMPLEMENTED) map to the
 *    NotAvailable flags without surfacing a generic error.
 * 4. resumeCurrentRun calls POST /runs/{id}/resume and resumes polling.
 * 5. submitReviewDecision surfaces decisionId / structureArtifactId /
 *    staleArtifactIds / replayed from the accept endpoint.
 */

import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { useStore } from '../useStore'
import { ApiError } from '@/api/client'
import type {
  StructureVM,
  RunResultsVM,
  SourceSpansVM,
  ResumeResultVM,
  ReviewItemsVM,
  ReviewAcceptResultVM,
  RunStatusVM,
  ProjectVM,
} from '@/types/viewModels'

/* ─── mocks ─────────────────────────────────────────────────────────────── */

vi.mock('@/services/projectService', () => ({
  getProjects: vi.fn(),
  createProject: vi.fn(),
}))

vi.mock('@/services/structureService', () => ({
  getStoryStructure: vi.fn(),
  getSourceSpans: vi.fn(),
  getRunResults: vi.fn(),
}))

vi.mock('@/services/screenplayService', () => ({
  resumeRun: vi.fn(),
}))

vi.mock('@/services/reviewService', () => ({
  getReviewItems: vi.fn(),
  acceptReviewDecision: vi.fn(),
}))

vi.mock('@/services/runService', () => ({
  startAnalyzeRun: vi.fn(),
  getRunStatus: vi.fn(),
}))

import {
  getStoryStructure,
  getSourceSpans,
  getRunResults,
} from '@/services/structureService'
import { resumeRun } from '@/services/screenplayService'
import { acceptReviewDecision, getReviewItems } from '@/services/reviewService'
import { getRunStatus } from '@/services/runService'
import { getProjects } from '@/services/projectService'

/* ─── fixtures ──────────────────────────────────────────────────────────── */

function createRun(overrides: Partial<RunStatusVM> = {}): RunStatusVM {
  return {
    runId: 'run_test_001',
    projectId: 'proj_test_001',
    phase: 'ANALYZE',
    task: 'ATTRIBUTE_DIALOGUE',
    status: 'COMPLETED',
    progress: 1.0,
    reviewRequired: false,
    resultArtifactId: 'struct:proj_test:v001',
    ...overrides,
  }
}

const sampleStructure: StructureVM = {
  artifactId: 'struct:proj_test:v001',
  version: 1,
  schemaVersion: '0.1',
  projectId: 'proj_test_001',
  characters: [
    {
      id: 'char_linche',
      canonical_name: '林澈',
      name: '林澈',
      aliases: [],
      role_type: 'protagonist',
      traits: [],
      knowledge: [],
      confidence: 1,
      review_status: 'CONFIRMED',
    },
  ],
  scenes: [],
  dialogues: [],
}

const sampleResults: RunResultsVM = {
  runStatus: createRun(),
  screenplay: {
    schema_version: '0.1',
    project_id: 'proj_test_001',
    version: 1,
    scenes: [],
  },
  rolebooks: [],
  validationReport: {
    project_id: '',
    version: 1,
    issues: [],
  },
}

const sampleSpans: SourceSpansVM = {
  sourceId: 'doc_01',
  projectId: 'proj_test_001',
  spans: [
    {
      id: 'src:doc_01:003:0042',
      documentId: 'doc_01',
      chapterIndex: 3,
      paragraphIndex: 42,
      originalText: '林澈猛地站起来。',
      normalizedText: '林澈猛地站起来。',
      text: '林澈猛地站起来。',
    },
  ],
}

const sampleResume: ResumeResultVM = {
  accepted: true,
  runStatus: createRun({ status: 'RUNNING', progress: 0.1 }),
}

const sampleReviewItems: ReviewItemsVM = {
  runId: 'run_test_001',
  structureArtifactId: 'struct:proj_test:v001',
  pendingCount: 1,
  items: [
    {
      decisionId: 'dec_line_006_0',
      dialogueLineId: 'line_006',
      sceneId: 'scene_003',
      text: '别跑了，林澈。',
      speakerId: 'char_pursuer',
      speakerName: '追兵',
      speakerType: 'CHARACTER',
      confidence: 0.65,
      evidenceLevel: 'E4',
      reviewStatus: 'PENDING',
      reviewRequired: true,
      sourceSpans: [],
      candidateCharacters: [],
      isUnknownSpeaker: false,
    },
  ],
}

const sampleAcceptResult: ReviewAcceptResultVM = {
  decisionId: 'dec_line_006_0',
  structureArtifactId: 'struct:proj_test:v002',
  runStatus: createRun({ phase: 'ADAPT', status: 'RUNNING', progress: 0.2 }),
  staleArtifactIds: ['screenplay:proj_test:v001'],
  replayed: true,
}

const featureNotAvailableError = () =>
  new ApiError('mock-only', 501, { code: 'NOT_IMPLEMENTED' }, 'NOT_IMPLEMENTED')

/* ─── test suite ────────────────────────────────────────────────────────── */

describe('useStore: runtime five-endpoint loading', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    useStore.setState(useStore.getInitialState())
    vi.mocked(getProjects).mockReset()
    vi.mocked(getStoryStructure).mockReset()
    vi.mocked(getSourceSpans).mockReset()
    vi.mocked(getRunResults).mockReset()
    vi.mocked(resumeRun).mockReset()
    vi.mocked(acceptReviewDecision).mockReset()
    vi.mocked(getRunStatus).mockReset()
    vi.mocked(getRunStatus).mockResolvedValue(createRun())
  })

  afterEach(() => {
    useStore.getState().stopRunPolling()
    vi.useRealTimers()
  })

  /* ─── loadStoryStructure: not scheduled / success / not available ──── */

  describe('project metadata versus deep-link run recovery', () => {
    const project: ProjectVM = {
      id: 'proj_test_001', name: 'Cold-load project', targetFormat: 'short_drama',
      status: 'draft', currentVersion: 1,
    }

    it('keeps project metadata when the run arrives before the project list', async () => {
      let resolve!: (projects: ProjectVM[]) => void
      vi.mocked(getProjects).mockReturnValue(new Promise((done) => { resolve = done }))
      const pending = useStore.getState().loadProject(project.id)
      const run = createRun()
      useStore.getState().setCurrentRun(run)
      resolve([project])
      await pending
      expect(useStore.getState().currentProject).toEqual(project)
      expect(useStore.getState().currentRun).toEqual(run)
      expect(useStore.getState().projectLoading).toBe(false)
    })

    it('a repeated metadata load does not clear a recovered run or stop polling', async () => {
      let resolve!: (projects: ProjectVM[]) => void
      const response = new Promise<ProjectVM[]>((done) => { resolve = done })
      vi.mocked(getProjects).mockReturnValue(response)
      const first = useStore.getState().loadProject(project.id)
      const run = createRun({ status: 'RUNNING' })
      useStore.getState().setCurrentRun(run)
      vi.mocked(getRunStatus).mockResolvedValue(run)
      useStore.getState().startRunPolling(run.runId)
      const epoch = useStore.getState().workspaceEpoch
      const second = useStore.getState().loadProject(project.id)
      expect(useStore.getState().currentRun).toEqual(run)
      expect(useStore.getState().workspaceEpoch).toBe(epoch)
      expect(useStore.getState().runPollingStartedAt).not.toBeNull()
      resolve([project])
      await Promise.all([first, second])
      expect(useStore.getState().currentProject).toEqual(project)
      expect(useStore.getState().currentRun).toEqual(run)
      expect(useStore.getState().runPollingStartedAt).not.toBeNull()
    })

    it('a real project switch clears the old run and ignores the old metadata response', async () => {
      let resolve!: (projects: ProjectVM[]) => void
      vi.mocked(getProjects).mockReturnValueOnce(new Promise((done) => { resolve = done }))
      const pending = useStore.getState().loadProject(project.id)
      useStore.getState().setCurrentRun(createRun())
      const next = { ...project, id: 'proj_other' }
      vi.mocked(getProjects).mockResolvedValueOnce([next])
      await useStore.getState().loadProject(next.id)
      expect(useStore.getState().currentRun).toBeNull()
      resolve([project])
      await pending
      expect(useStore.getState().currentProject).toEqual(next)
      expect(useStore.getState().projects).toEqual([next])
    })

    it('manual project selection invalidates a pending metadata error', async () => {
      let reject!: (error: Error) => void
      vi.mocked(getProjects).mockReturnValueOnce(new Promise((_, fail) => { reject = fail }))
      const pending = useStore.getState().loadProject(project.id)
      const next = { ...project, id: 'proj_other' }
      useStore.getState().setCurrentProject(next)
      reject(new Error('stale request failed'))
      await pending
      expect(useStore.getState().currentProject).toEqual(next)
      expect(useStore.getState().projectLoading).toBe(false)
      expect(useStore.getState().error).toBeNull()
    })

    it('a recovered structure clears both initial not-available flags', async () => {
      await useStore.getState().loadStoryStructure('')
      vi.mocked(getStoryStructure).mockResolvedValue(sampleStructure)
      await useStore.getState().loadStoryStructure('run_test_001')
      expect(useStore.getState().storyStructureNotAvailable).toBe(false)
      expect(useStore.getState().charactersNotAvailable).toBe(false)
    })
  })

  describe('loadStoryStructure (GET /runs/{id}/structure)', () => {
    it('empty runId ⇒ NotAvailable, clears data, does NOT call the service', async () => {
      await useStore.getState().loadStoryStructure('')
      expect(getStoryStructure).not.toHaveBeenCalled()
      const s = useStore.getState()
      expect(s.storyStructureNotAvailable).toBe(true)
      expect(s.charactersNotAvailable).toBe(true)
      expect(s.storyStructure).toBeNull()
      expect(s.characters).toBeNull()
      expect(s.structureLoading).toBe(false)
    })

    it('success fills storyStructure and characters from the adapter VM', async () => {
      vi.mocked(getStoryStructure).mockResolvedValue(sampleStructure)
      await useStore.getState().loadStoryStructure('run_test_001')
      expect(getStoryStructure).toHaveBeenCalledWith('run_test_001')
      const s = useStore.getState()
      expect(s.storyStructure).toEqual(sampleStructure)
      expect(s.characters).toEqual(sampleStructure.characters)
      expect(s.storyStructureNotAvailable).toBe(false)
      expect(s.charactersNotAvailable).toBe(false)
      expect(s.structureLoading).toBe(false)
      expect(s.charactersLoading).toBe(false)
    })

    it('feature_not_available error ⇒ NotAvailable without generic error', async () => {
      vi.mocked(getStoryStructure).mockRejectedValue(featureNotAvailableError())
      await useStore.getState().loadStoryStructure('run_test_001')
      const s = useStore.getState()
      expect(s.storyStructureNotAvailable).toBe(true)
      expect(s.charactersNotAvailable).toBe(true)
      expect(s.storyStructure).toBeNull()
      expect(s.error).toBeNull()
    })

    it('real backend error surfaces the message and does not mark available', async () => {
      vi.mocked(getStoryStructure).mockRejectedValue(new Error('backend down'))
      await useStore.getState().loadStoryStructure('run_test_001')
      const s = useStore.getState()
      expect(s.storyStructureNotAvailable).toBe(false)
      expect(s.error).toContain('backend down')
    })
  })

  /* ─── loadRunResults: not scheduled / success / not available ──────── */

  describe('loadRunResults (GET /runs/{id}/results)', () => {
    it('empty runId ⇒ all NotAvailable, clears artifacts, does NOT call service', async () => {
      useStore.setState({
        screenplay: sampleResults.screenplay,
        rolebooks: sampleResults.rolebooks,
        validationReport: sampleResults.validationReport,
      })
      await useStore.getState().loadRunResults('')
      expect(getRunResults).not.toHaveBeenCalled()
      const s = useStore.getState()
      expect(s.screenplayNotAvailable).toBe(true)
      expect(s.rolebookNotAvailable).toBe(true)
      expect(s.validationNotAvailable).toBe(true)
      expect(s.screenplay).toBeNull()
      expect(s.rolebooks).toEqual([])
      expect(s.validationReport).toBeNull()
    })

    it('success fills screenplay/rolebooks/validation and run status', async () => {
      vi.mocked(getRunResults).mockResolvedValue(sampleResults)
      await useStore.getState().loadRunResults('run_test_001')
      expect(getRunResults).toHaveBeenCalledWith('run_test_001')
      const s = useStore.getState()
      expect(s.screenplay).toEqual(sampleResults.screenplay)
      expect(s.rolebooks).toEqual([])
      expect(s.validationReport).toEqual(sampleResults.validationReport)
      expect(s.currentRun?.runId).toBe('run_test_001')
      expect(s.screenplayNotAvailable).toBe(false)
      expect(s.rolebookNotAvailable).toBe(false)
      expect(s.validationNotAvailable).toBe(false)
    })

    it('feature_not_available error ⇒ NotAvailable without generic error', async () => {
      vi.mocked(getRunResults).mockRejectedValue(featureNotAvailableError())
      await useStore.getState().loadRunResults('run_test_001')
      const s = useStore.getState()
      expect(s.screenplayNotAvailable).toBe(true)
      expect(s.rolebookNotAvailable).toBe(true)
      expect(s.validationNotAvailable).toBe(true)
      expect(s.error).toBeNull()
    })
  })

  /* ─── loadSourceSpans: no source / success ─────────────────────────── */

  describe('loadSourceSpans (GET .../sources/{id}/spans)', () => {
    it('empty sourceId ⇒ empty spans, does NOT call the service', async () => {
      await useStore.getState().loadSourceSpans('proj_test_001', '')
      expect(getSourceSpans).not.toHaveBeenCalled()
      const s = useStore.getState()
      expect(s.sourceSpans).toEqual([])
      expect(s.sourceSpansLoading).toBe(false)
    })

    it('success fills sourceSpans from the adapter VM', async () => {
      vi.mocked(getSourceSpans).mockResolvedValue(sampleSpans)
      await useStore.getState().loadSourceSpans('proj_test_001', 'doc_01')
      expect(getSourceSpans).toHaveBeenCalledWith('proj_test_001', 'doc_01')
      const s = useStore.getState()
      expect(s.sourceSpans).toEqual(sampleSpans.spans)
      expect(s.sourceSpansLoading).toBe(false)
    })

    it('setSourceDocumentId tracks the uploaded source', () => {
      useStore.getState().setSourceDocumentId('doc_01')
      expect(useStore.getState().currentSourceId).toBe('doc_01')
      useStore.getState().setSourceDocumentId(null)
      expect(useStore.getState().currentSourceId).toBeNull()
    })
  })

  /* ─── resumeCurrentRun: no run / success / 202 semantics ───────────── */

  describe('resumeCurrentRun (POST /runs/{id}/resume)', () => {
    it('returns without action when no run is scheduled', async () => {
      await useStore.getState().resumeCurrentRun()
      expect(resumeRun).not.toHaveBeenCalled()
      expect(useStore.getState().runLoading).toBe(false)
    })

    it('calls resume and starts polling with the resumed run', async () => {
      vi.mocked(resumeRun).mockResolvedValue(sampleResume)
      useStore.setState({ currentRun: createRun({ status: 'WAITING_REVIEW', progress: 0.9 }) })
      await useStore.getState().resumeCurrentRun()
      expect(resumeRun).toHaveBeenCalledWith('run_test_001')
      const s = useStore.getState()
      expect(s.currentRun?.status).toBe('RUNNING')
      expect(s.currentRun?.progress).toBe(0.1)
      expect(s.runLoading).toBe(false)
      // Polling was started for the resumed run
      expect(s.runPollingInterval).not.toBeNull()
    })

    it('does not claim completion when resume fails', async () => {
      vi.mocked(resumeRun).mockRejectedValue(new Error('resume failed'))
      useStore.setState({ currentRun: createRun({ status: 'WAITING_REVIEW', progress: 0.9 }) })
      await expect(useStore.getState().resumeCurrentRun()).rejects.toThrow('resume failed')
      const s = useStore.getState()
      expect(s.currentRun?.status).toBe('WAITING_REVIEW')
      expect(s.error).toContain('resume failed')
      expect(s.runPollingInterval).toBeNull()
    })
  })

  /* ─── submitReviewDecision: accept endpoint contract ───────────────── */

  describe('submitReviewDecision (POST .../reviews/{id}/accept)', () => {
    beforeEach(() => {
      vi.mocked(getStoryStructure).mockResolvedValue(sampleStructure)
      vi.mocked(getReviewItems).mockResolvedValue({
        ...sampleReviewItems, items: [], pendingCount: 0, structureArtifactId: 'struct:proj_test:v002',
      })
    })
    it('surfaces decisionId/structureArtifactId/staleArtifactIds/replayed', async () => {
      vi.mocked(acceptReviewDecision).mockResolvedValue(sampleAcceptResult)
      useStore.setState({ reviewItems: sampleReviewItems, currentRun: createRun({ status: 'WAITING_REVIEW', progress: 0.9 }) })

      const result = await useStore.getState().submitReviewDecision({
        reviewId: 'line_006',
        decisionId: 'dec_line_006_0',
        expectedStructureArtifactId: 'struct:proj_test:v001',
        expectedSpeakerId: 'char_pursuer',
        action: 'CONFIRM',
        projectId: 'proj_test_001',
        runId: 'run_test_001',
      })

      expect(acceptReviewDecision).toHaveBeenCalledWith(
        expect.objectContaining({
          runId: 'run_test_001',
          decisionId: 'dec_line_006_0',
          action: 'CONFIRM',
        }),
      )
      expect(result.decisionId).toBe('dec_line_006_0')
      expect(result.structureArtifactId).toBe('struct:proj_test:v002')
      expect(result.staleArtifactIds).toEqual(['screenplay:proj_test:v001'])
      expect(result.replayed).toBe(true)
    })

    it('applies run status and removes the resolved review item', async () => {
      vi.mocked(acceptReviewDecision).mockResolvedValue(sampleAcceptResult)
      useStore.setState({ reviewItems: sampleReviewItems, currentRun: createRun({ status: 'WAITING_REVIEW', progress: 0.9 }) })

      await useStore.getState().submitReviewDecision({
        reviewId: 'line_006',
        decisionId: 'dec_line_006_0',
        expectedStructureArtifactId: 'struct:proj_test:v001',
        expectedSpeakerId: 'char_pursuer',
        action: 'CONFIRM',
        projectId: 'proj_test_001',
        runId: 'run_test_001',
      })

      const s = useStore.getState()
      expect(s.currentRun?.phase).toBe('ADAPT')
      expect(s.currentRun?.status).toBe('RUNNING')
      expect(s.reviewItems?.items).toEqual([])
      expect(s.reviewItems?.pendingCount).toBe(0)
      expect(s.reviewItems?.structureArtifactId).toBe('struct:proj_test:v002')
    })

    it('409 conflict sets reviewConflict without overwriting items', async () => {
      vi.mocked(acceptReviewDecision).mockRejectedValue(
        new ApiError('stale artifact', 409, 'version mismatch'),
      )
      useStore.setState({ reviewItems: sampleReviewItems })

      await expect(
        useStore.getState().submitReviewDecision({
          reviewId: 'line_006',
          decisionId: 'dec_line_006_0',
          expectedStructureArtifactId: 'struct:proj_test:v001',
          expectedSpeakerId: 'char_pursuer',
          action: 'CONFIRM',
          projectId: 'proj_test_001',
          runId: 'run_test_001',
        }),
      ).rejects.toThrow('stale artifact')

      const s = useStore.getState()
      expect(s.reviewConflict).toBe(true)
      expect(s.reviewItems?.items).toHaveLength(1)
      expect(s.error).toBeNull()
    })

    it('non-conflict failure surfaces a generic error', async () => {
      vi.mocked(acceptReviewDecision).mockRejectedValue(new Error('network down'))
      useStore.setState({ reviewItems: sampleReviewItems })

      await expect(
        useStore.getState().submitReviewDecision({
          reviewId: 'line_006',
          decisionId: 'dec_line_006_0',
          expectedStructureArtifactId: 'struct:proj_test:v001',
          expectedSpeakerId: 'char_pursuer',
          action: 'CONFIRM',
          projectId: 'proj_test_001',
          runId: 'run_test_001',
        }),
      ).rejects.toThrow('network down')

      const s = useStore.getState()
      expect(s.reviewConflict).toBe(false)
      expect(s.error).toContain('network down')
      expect(s.reviewItems?.items).toHaveLength(1)
    })
  })
})

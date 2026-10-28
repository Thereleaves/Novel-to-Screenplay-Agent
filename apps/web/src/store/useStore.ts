import { create } from 'zustand'
import type {
  ProjectVM,
  RunStatusVM,
  ReviewItemsVM,
  ReviewAcceptResultVM,
  StructureVM,
  CharacterVM,
  ScreenplayVM,
  RolebookVM,
  ValidationReportVM,
  SourceSpanVM,
  ReviewActionVM,
} from '@/types/viewModels'
import { getProjects, createProject } from '@/services/projectService'
import { startAnalyzeRun, getRunStatus } from '@/services/runService'
import {
  getStoryStructure,
  getSourceSpans,
  getRunResults,
} from '@/services/structureService'
import { getReviewItems, acceptReviewDecision } from '@/services/reviewService'
import { resumeRun } from '@/services/screenplayService'
import { ApiError, USE_MOCK_API } from '@/api/client'

/**
 * App State — Phase 1 + Runtime five-endpoint consumption
 *
 * All domain data is stored as view models produced by the adapter layer
 * (`@/adapters`) from the **generated** contract DTOs — no Mock* types and
 * no hand-written second contract are consumed by pages.
 *
 * Backend not scheduled (no runId / no sourceId) ⇒ the corresponding
 * `*NotAvailable` flag is set and pages render "暂未接通" instead of
 * claiming the task completed.
 *
 * Data flows:  Pages → Store → Services (thin adapters) → API Client → Backend / Mock
 */
interface AppState {
  workspaceEpoch: number
  projectRequestId: number
  reviewAttempts: Record<string, { fingerprint: string; decisionId: string }>
  // ── Data: Phase 1 (view models) ────────────────────────────────────────
  projects: ProjectVM[]
  currentProject: ProjectVM | null
  currentRun: RunStatusVM | null

  // ── Data: Runtime five endpoints (view models from generated contract) ──
  /** Story structure snapshot (GET /runs/{run_id}/structure) + its characters */
  storyStructure: StructureVM | null
  /** True when storyStructure comes from mock/demo endpoints (not real backend) */
  storyStructureIsMock: boolean
  /** True when the story structure feature is not yet connected to the real backend */
  storyStructureNotAvailable: boolean

  // ── Data: Characters (derived from structure snapshot) ──────────────────
  characters: CharacterVM[] | null
  /** True when characters come from mock/demo endpoints (not real backend) */
  charactersIsMock: boolean
  /** True when the characters feature is not yet connected to the real backend */
  charactersNotAvailable: boolean

  // ── Data: Screenplay (derived from run results) ─────────────────────────
  screenplay: ScreenplayVM | null
  /** True when screenplay comes from mock/demo endpoints (not real backend) */
  screenplayIsMock: boolean
  /** True when the screenplay feature is not yet connected to the real backend */
  screenplayNotAvailable: boolean

  // ── Data: Rolebooks (derived from run results) ──────────────────────────
  rolebooks: RolebookVM[]
  /** True when rolebooks come from mock/demo endpoints (not real backend) */
  rolebooksIsMock: boolean
  /** True when the rolebook feature is not yet connected to the real backend */
  rolebookNotAvailable: boolean

  // ── Data: Validation Report (derived from run results) ──────────────────
  validationReport: ValidationReportVM | null
  /** True when validation report comes from mock/demo endpoints (not real backend) */
  validationIsMock: boolean
  /** True when the validation feature is not yet connected to the real backend */
  validationNotAvailable: boolean

  // ── Data: Source spans (GET /projects/{project_id}/sources/{source_id}/spans) ──
  sourceSpans: SourceSpanVM[]
  sourceSpansLoading: boolean
  /** Storage source id; recovered from upload or a persisted structure snapshot. */
  currentSourceId: string | null

  // ── Data: Review (D2, view models) ─────────────────────────────────────
  reviewItems: ReviewItemsVM | null
  /** True when reviewItems come from mock/demo endpoints (not real backend) */
  reviewItemsIsMock: boolean
  /** True when the review feature is not yet connected to the real backend */
  reviewItemsNotAvailable: boolean

  // ── UI state ────────────────────────────────────────────────────────────
  drawerOpen: boolean
  projectsLoading: boolean
  projectLoading: boolean
  runLoading: boolean
  structureLoading: boolean
  charactersLoading: boolean
  screenplayLoading: boolean
  rolebookLoading: boolean
  validationLoading: boolean
  reviewLoading: boolean
  reviewSubmitting: boolean
  reviewConflict: boolean
  error: string | null

  // ── Polling state ───────────────────────────────────────────────────────
  /** Active polling interval ID, null when not polling */
  runPollingInterval: ReturnType<typeof setInterval> | null
  /** Max-duration timeout ID, cleared when polling stops */
  runPollingTimeoutId: ReturnType<typeof setTimeout> | null
  /** Timestamp (ms) when polling started, null when not polling */
  runPollingStartedAt: number | null
  /** Consecutive polling error count (reset on success) */
  runPollingErrorCount: number
  /** Polling interval in ms */
  readonly runPollingIntervalMs: number
  /** Max polling duration before auto-stop (5 minutes) */
  readonly runPollingMaxDurationMs: number
  /** Max consecutive errors before auto-stop */
  readonly runPollingMaxErrors: number

  // ── Actions ─────────────────────────────────────────────────────────────
  loadProjects: () => Promise<void>
  createProject: (name: string, targetFormat?: string) => Promise<ProjectVM>
  setCurrentProject: (project: ProjectVM | null) => void
  loadProject: (projectId: string) => Promise<void>
  loadStoryStructure: (runId: string) => Promise<void>
  setStoryStructure: (structure: StructureVM | null) => void
  /** Loads screenplay/rolebooks/validationReport (+ characters) from run results endpoint */
  loadRunResults: (runId: string) => Promise<void>
  loadSourceSpans: (projectId: string, sourceId: string) => Promise<void>
  setSourceDocumentId: (sourceId: string | null) => void
  resumeCurrentRun: () => Promise<void>
  startRun: (projectId: string) => Promise<void>
  loadCurrentRun: (runId: string, context?: {
    projectId: string
    isCurrent: () => boolean
  }) => Promise<void>
  setCurrentRun: (run: RunStatusVM | null) => void
  startRunPolling: (runId: string) => void
  stopRunPolling: () => void
  setDrawerOpen: (open: boolean) => void
  clearError: () => void

  // ── Review Actions (D2) ────────────────────────────────────────────────
  loadReviewItems: (projectId: string, runId: string) => Promise<void>
  submitReviewDecision: (params: {
    decisionId?: string
    reviewId: string
    expectedStructureArtifactId: string
    expectedSpeakerId: string | null
    action: ReviewActionVM
    toCharacterId?: string
    projectId: string
    runId: string
  }) => Promise<ReviewAcceptResultVM>
  clearReviewConflict: () => void
  setReviewItems: (items: ReviewItemsVM | null) => void
}

/**
 * Determine whether a run is in a terminal state (no more polling needed).
 */
function isRunTerminal(status: RunStatusVM['status']): boolean {
  return status === 'COMPLETED' || status === 'FAILED' || status === 'WAITING_REVIEW'
}

export const useStore = create<AppState>((set, get) => ({
  workspaceEpoch: 0,
  projectRequestId: 0,
  reviewAttempts: {},
  projects: [],
  currentProject: null,
  currentRun: null,
  storyStructure: null,
  storyStructureIsMock: false,
  storyStructureNotAvailable: false,
  characters: null,
  charactersIsMock: false,
  charactersNotAvailable: false,
  screenplay: null,
  screenplayIsMock: false,
  screenplayNotAvailable: false,
  rolebooks: [],
  rolebooksIsMock: false,
  rolebookNotAvailable: false,
  validationReport: null,
  validationIsMock: false,
  validationNotAvailable: false,
  sourceSpans: [],
  sourceSpansLoading: false,
  currentSourceId: null,
  reviewItems: null,
  reviewItemsIsMock: false,
  reviewItemsNotAvailable: false,
  drawerOpen: false,
  projectsLoading: false,
  projectLoading: false,
  runLoading: false,
  structureLoading: false,
  charactersLoading: false,
  screenplayLoading: false,
  rolebookLoading: false,
  validationLoading: false,
  reviewLoading: false,
  reviewSubmitting: false,
  reviewConflict: false,
  error: null,
  runPollingInterval: null,
  runPollingTimeoutId: null,
  runPollingStartedAt: null,
  runPollingErrorCount: 0,
  runPollingIntervalMs: 2000,
  runPollingMaxDurationMs: 5 * 60 * 1000, // 5 minutes
  runPollingMaxErrors: 3,

  /* ─── Projects ──────────────────────────────────────────────────────── */

  loadProjects: async () => {
    set({ projectsLoading: true, error: null })
    try {
      const projects = await getProjects()
      set({ projects, projectsLoading: false })
    } catch (err) {
      set({
        projectsLoading: false,
        error: err instanceof Error ? err.message : '加载项目列表失败',
      })
    }
  },

  createProject: async (name: string, targetFormat = 'short_drama') => {
    set({ error: null })
    const project = await createProject(name, targetFormat)
    set({ projects: [project, ...get().projects] })
    return project
  },

  setCurrentProject: (project) => {
    set({ projectRequestId: get().projectRequestId + 1, projectLoading: false })
    // Stop any active polling before switching projects
    get().stopRunPolling()
    if (get().currentProject?.id !== project?.id) {
      set({ workspaceEpoch: get().workspaceEpoch + 1, currentRun: null, currentSourceId: null,
        storyStructure: null, characters: null, screenplay: null, rolebooks: [],
        validationReport: null, sourceSpans: [], reviewItems: null, reviewAttempts: {}, error: null })
      set({ structureLoading: false, charactersLoading: false, screenplayLoading: false,
        rolebookLoading: false, validationLoading: false, sourceSpansLoading: false,
        reviewLoading: false, reviewSubmitting: false, runLoading: false, reviewConflict: false,
        storyStructureNotAvailable: false, charactersNotAvailable: false, screenplayNotAvailable: false,
        rolebookNotAvailable: false, validationNotAvailable: false, reviewItemsNotAvailable: false })
    }
    set({ currentProject: project })
  },

  /**
   * Load a single project by ID.
   *
   * Since there is no GET /api/projects/{id} endpoint in Phase 1, we load
   * from the project list and find by ID.  If the list is empty, we fetch
   * it first.  Page refresh will therefore still work.
   */
  loadProject: async (projectId: string) => {
    // Project metadata and run recovery have independent lifetimes. A deep-link
    // run can arrive before GET /projects; do not erase that matching run or
    // invalidate its polling when a page asks for the still-missing metadata.
    if (get().currentProject?.id !== projectId && get().currentRun?.projectId !== projectId) {
      get().setCurrentProject(null)
      set({ workspaceEpoch: get().workspaceEpoch + 1, currentRun: null, currentSourceId: null,
        storyStructure: null, characters: null, screenplay: null, rolebooks: [],
        validationReport: null, sourceSpans: [], reviewItems: null, reviewAttempts: {} })
    }
    const requestId = get().projectRequestId + 1
    set({ projectRequestId: requestId, projectLoading: true, error: null })
    try {
      let project = get().projects.find((p) => p.id === projectId) ?? null
      if (!project) {
        const projects = await getProjects()
        if (get().projectRequestId !== requestId) return
        set({ projects })
        project = projects.find((p) => p.id === projectId) ?? null
      }
      if (get().projectRequestId === requestId) set({ currentProject: project, projectLoading: false })
    } catch (err) {
      if (get().projectRequestId !== requestId) return
      set({
        projectLoading: false,
        error: err instanceof Error ? err.message : '加载项目失败',
      })
    }
  },

  /* ─── Runtime five endpoints (view models from generated contract) ────── */

  /**
   * Load story structure snapshot (and its characters) for a run.
   * runId missing ⇒ feature not available (backend not scheduled) —
   * pages must NOT claim the run completed in that case.
   */
  loadStoryStructure: async (runId: string) => {
    const epoch = get().workspaceEpoch
    set({ structureLoading: true, error: null, storyStructureNotAvailable: false })
    if (!runId) {
      set({
        structureLoading: false,
        storyStructureNotAvailable: true,
        storyStructure: null,
        characters: null,
        charactersNotAvailable: true,
      })
      return
    }
    try {
      const structure = await getStoryStructure(runId)
      if (get().workspaceEpoch !== epoch) return
      set({
        storyStructure: structure,
        currentSourceId: structure.sourceId ?? get().currentSourceId,
        currentRun: structure.runStatus ?? get().currentRun,
        characters: structure.characters,
        storyStructureIsMock: USE_MOCK_API,
        charactersIsMock: USE_MOCK_API,
        structureLoading: false,
        charactersLoading: false,
        storyStructureNotAvailable: false,
        charactersNotAvailable: false,
      })
    } catch (err) {
      if (get().workspaceEpoch !== epoch) return
      const isNotAvailable = err instanceof ApiError && err.isFeatureNotAvailable
      set({
        structureLoading: false,
        charactersLoading: false,
        storyStructureNotAvailable: isNotAvailable,
        charactersNotAvailable: isNotAvailable,
        storyStructure: null, characters: null,
        error: isNotAvailable ? null : (err instanceof Error ? err.message : '加载结构失败'),
      })
    }
  },

  setStoryStructure: (structure) =>
    set({ storyStructure: structure, storyStructureIsMock: true, storyStructureNotAvailable: false }),

  /**
   * Load screenplay / rolebooks / validation report (+ characters fallback)
   * from the run results endpoint.  When the run has no finished result,
   * the contract returns NotAvailable semantics (null / []) so pages render
   * "empty / not ready" instead of a fabricated completed state.
   */
  loadRunResults: async (runId: string) => {
    const epoch = get().workspaceEpoch
    set({
      screenplayLoading: true,
      rolebookLoading: true,
      validationLoading: true,
      error: null,
      screenplayNotAvailable: false,
      rolebookNotAvailable: false,
      validationNotAvailable: false,
    })
    if (!runId) {
      set({
        screenplayLoading: false,
        rolebookLoading: false,
        validationLoading: false,
        screenplayNotAvailable: true,
        rolebookNotAvailable: true,
        validationNotAvailable: true,
        screenplay: null,
        rolebooks: [],
        validationReport: null,
      })
      return
    }
    try {
      const results = await getRunResults(runId)
      if (get().workspaceEpoch !== epoch) return
      set({
        screenplay: results.screenplay,
        rolebooks: results.rolebooks,
        validationReport: results.validationReport,
        currentRun: results.runStatus ?? get().currentRun,
        screenplayIsMock: USE_MOCK_API,
        rolebooksIsMock: USE_MOCK_API,
        validationIsMock: USE_MOCK_API,
        screenplayLoading: false,
        rolebookLoading: false,
        validationLoading: false,
      })
    } catch (err) {
      if (get().workspaceEpoch !== epoch) return
      const isNotAvailable = err instanceof ApiError && err.isFeatureNotAvailable
      const msg = err instanceof Error ? err.message : '加载运行结果失败'
      set({
        screenplayLoading: false,
        rolebookLoading: false,
        validationLoading: false,
        screenplayNotAvailable: isNotAvailable,
        rolebookNotAvailable: isNotAvailable,
        validationNotAvailable: isNotAvailable,
        screenplay: null, rolebooks: [], validationReport: null,
        error: isNotAvailable ? null : msg,
      })
    }
  },

  /** Load source spans for the given source document of a project. */
  loadSourceSpans: async (projectId: string, sourceId: string) => {
    const epoch = get().workspaceEpoch
    set({ sourceSpansLoading: true, error: null })
    if (!sourceId) {
      set({ sourceSpansLoading: false, sourceSpans: [] })
      return
    }
    try {
      const spans = await getSourceSpans(projectId, sourceId)
      if (get().workspaceEpoch !== epoch) return
      set({ sourceSpans: spans.spans, sourceSpansLoading: false })
    } catch (err) {
      if (get().workspaceEpoch !== epoch) return
      set({
        sourceSpansLoading: false,
        sourceSpans: [],
        error: err instanceof Error ? err.message : '加载原文片段失败',
      })
    }
  },

  setSourceDocumentId: (sourceId) => set({ currentSourceId: sourceId }),

  /** Resume the current run after review confirmation (202-accepted contract). */
  resumeCurrentRun: async () => {
    const runId = get().currentRun?.runId
    if (!runId) return
    const epoch = get().workspaceEpoch
    set({ runLoading: true, error: null })
    try {
      const result = await resumeRun(runId)
      if (get().workspaceEpoch !== epoch) return
      // Reads started before the accepted mutation must not regress its run status.
      get().stopRunPolling()
      set({ workspaceEpoch: epoch + 1, currentRun: result.runStatus, runLoading: false,
        structureLoading: false, charactersLoading: false, screenplayLoading: false,
        rolebookLoading: false, validationLoading: false, reviewLoading: false, sourceSpansLoading: false })
      get().startRunPolling(result.runStatus.runId)
    } catch (err) {
      if (get().workspaceEpoch !== epoch) return
      set({
        runLoading: false,
        error: err instanceof Error ? err.message : '恢复运行失败',
      })
      throw err
    }
  },

  /* ─── Agent Run (Phase 1) ──────────────────────────────────────────── */

  startRun: async (projectId: string) => {
    const epoch = get().workspaceEpoch
    set({ runLoading: true, error: null })
    try {
      const run = await startAnalyzeRun(projectId)
      if (get().workspaceEpoch !== epoch) return
      get().setCurrentRun(run)
      set({ runLoading: false, drawerOpen: true })
      // Start polling for status updates
      get().startRunPolling(run.runId)
    } catch (err) {
      if (get().workspaceEpoch !== epoch) return
      set({
        runLoading: false,
        error: err instanceof Error ? err.message : '启动运行失败',
      })
      // Re-throw so callers can handle the error (e.g. show message)
      throw err
    }
  },

  loadCurrentRun: async (runId: string, context) => {
    const epoch = get().workspaceEpoch
    const isCurrent = () => get().workspaceEpoch === epoch && (!context || context.isCurrent())
    set({ runLoading: true, error: null })
    try {
      const run = await getRunStatus(runId)
      if (!isCurrent()) return
      if (run.runId !== runId || (context && run.projectId !== context.projectId)) {
        throw new Error('该运行记录不属于当前项目或运行标识不匹配')
      }
      get().setCurrentRun(run)
      set({ runLoading: false })
      // If run is still active, start polling
      if (!isRunTerminal(run.status) && !(run.phase === 'ADAPT' && run.status === 'PENDING')) {
        get().startRunPolling(runId)
      }
    } catch (err) {
      if (!isCurrent()) return
      set({
        runLoading: false,
        error: err instanceof Error ? err.message : '加载运行状态失败',
      })
    }
  },

  setCurrentRun: (run) => {
    if (get().currentRun?.runId !== run?.runId) {
      get().stopRunPolling()
      set({ workspaceEpoch: get().workspaceEpoch + 1, storyStructure: null, characters: null,
        screenplay: null, rolebooks: [], validationReport: null, reviewItems: null, reviewAttempts: {},
        structureLoading: false, charactersLoading: false, screenplayLoading: false,
        rolebookLoading: false, validationLoading: false, reviewLoading: false, reviewSubmitting: false,
        storyStructureNotAvailable: false, charactersNotAvailable: false, screenplayNotAvailable: false,
        rolebookNotAvailable: false, validationNotAvailable: false, reviewItemsNotAvailable: false })
    }
    set({ currentRun: run })
  },

  /**
   * Start polling for run status updates.
   *
   * Stops automatically when:
   * - The run reaches a terminal state (COMPLETED / FAILED / WAITING_REVIEW)
   * - The max polling duration elapses (5 minutes) — sets an error
   * - 3 consecutive polling errors occur — surfaces the error
   *
   * Safe to call multiple times - only one active poller at a time.
   * Call stopRunPolling() on component unmount or project switch.
   */
  startRunPolling: (runId: string) => {
    // Clear any existing polling
    const existingInterval = get().runPollingInterval
    if (existingInterval) clearInterval(existingInterval)
    const existingTimeout = get().runPollingTimeoutId
    if (existingTimeout) clearTimeout(existingTimeout)

    const intervalMs = get().runPollingIntervalMs
    const maxDurationMs = get().runPollingMaxDurationMs
    const maxErrors = get().runPollingMaxErrors
    const epoch = get().workspaceEpoch

    // Reset error count and record start time
    set({ runPollingErrorCount: 0, runPollingStartedAt: Date.now() })

    const interval = setInterval(async () => {
      try {
        const run = await getRunStatus(runId)
        if (get().workspaceEpoch !== epoch || get().runPollingInterval !== interval) return
        // Success - reset consecutive error count
        set({ currentRun: run, runPollingErrorCount: 0 })

        // Stop polling when run reaches a terminal state
        if (isRunTerminal(run.status) || (run.phase === 'ADAPT' && run.status === 'PENDING')) {
          get().stopRunPolling()
          if (run.status === 'COMPLETED') await get().loadRunResults(runId)
        }
      } catch (err) {
        if (get().workspaceEpoch !== epoch || get().runPollingInterval !== interval) return
        const errorCount = get().runPollingErrorCount + 1
        set({ runPollingErrorCount: errorCount })

        if (errorCount >= maxErrors) {
          // Stop polling and surface the error after max consecutive failures
          get().stopRunPolling()
          set({
            error:
              err instanceof Error
                ? `轮询运行状态连续失败 ${maxErrors} 次：${err.message}`
                : `轮询运行状态连续失败 ${maxErrors} 次`,
          })
        }
        // Otherwise, keep polling (will retry on next interval tick)
      }
    }, intervalMs)

    // Max-duration timeout: stop polling after 5 minutes
    const timeoutId = setTimeout(() => {
      if (get().runPollingInterval) {
        get().stopRunPolling()
        set({ error: '运行状态轮询超时（5 分钟），请稍后重试或检查后端服务' })
      }
    }, maxDurationMs)

    set({ runPollingInterval: interval, runPollingTimeoutId: timeoutId })
  },

  /**
   * Stop the active run status poller, if any.
   * Clears both the polling interval and the max-duration timeout.
   */
  stopRunPolling: () => {
    const interval = get().runPollingInterval
    const timeoutId = get().runPollingTimeoutId
    if (interval) clearInterval(interval)
    if (timeoutId) clearTimeout(timeoutId)
    set({
      runPollingInterval: null,
      runPollingTimeoutId: null,
      runPollingErrorCount: 0,
      runPollingStartedAt: null,
    })
  },

  /* ─── UI ────────────────────────────────────────────────────────────── */

  setDrawerOpen: (open) => set({ drawerOpen: open }),
  clearError: () => set({ error: null }),

  /* ─── Review (D2) ───────────────────────────────────────────────────── */

  loadReviewItems: async (projectId: string, runId: string) => {
    const epoch = get().workspaceEpoch
    set({ reviewLoading: true, error: null, reviewConflict: false, reviewItemsNotAvailable: false })
    try {
      const items = await getReviewItems(projectId, runId, get().currentSourceId)
      if (get().workspaceEpoch !== epoch) return
      // Real queue is derived from canonical dialogues, not a second review-list API.
      set({ reviewItems: items, reviewItemsIsMock: USE_MOCK_API, reviewLoading: false })
    } catch (err) {
      if (get().workspaceEpoch !== epoch) return
      const isNotAvailable = err instanceof ApiError && err.isFeatureNotAvailable
      set({
        reviewLoading: false,
        reviewItems: null,
        reviewItemsNotAvailable: isNotAvailable,
        error: isNotAvailable ? null : (err instanceof Error ? err.message : '加载评审项失败'),
      })
      throw err
    }
  },

  submitReviewDecision: async (params) => {
    const epoch = get().workspaceEpoch
    const key = `${params.runId}:${params.reviewId}`
    const fingerprint = JSON.stringify([params.expectedStructureArtifactId, params.expectedSpeakerId,
      params.action, params.toCharacterId ?? null])
    const previous = get().reviewAttempts[key]
    const decisionId = params.decisionId ?? (previous?.fingerprint === fingerprint
      ? previous.decisionId : crypto.randomUUID())
    set({ reviewAttempts: { ...get().reviewAttempts, [key]: { fingerprint, decisionId } } })
    set({ reviewSubmitting: true, error: null, reviewConflict: false })
    try {
      const result = await acceptReviewDecision({
        projectId: params.projectId,
        runId: params.runId,
        decisionId,
        reviewId: params.reviewId,
        expectedStructureArtifactId: params.expectedStructureArtifactId,
        expectedSpeakerId: params.expectedSpeakerId,
        action: params.action,
        toCharacterId: params.toCharacterId,
      })
      if (get().workspaceEpoch !== epoch) return result

      // Update current run status from server response
      get().stopRunPolling()
      set({ workspaceEpoch: epoch + 1, currentRun: result.runStatus,
        screenplay: null, rolebooks: [], validationReport: null,
        storyStructure: null, characters: null,
        structureLoading: false, charactersLoading: false, screenplayLoading: false,
        rolebookLoading: false, validationLoading: false, sourceSpansLoading: false })

      // Remove the resolved item from the local review list
      const current = get().reviewItems
      if (current) {
        const updatedItems = current.items.filter(
          (item) => item.dialogueLineId !== params.reviewId,
        )
        set({
          reviewItems: {
            ...current,
            structureArtifactId: result.structureArtifactId,
            pendingCount: updatedItems.length,
            items: updatedItems,
          },
        })
      }

      set({ reviewSubmitting: false })
      const attempts = { ...get().reviewAttempts }
      delete attempts[key]
      set({ reviewAttempts: attempts })
      await Promise.allSettled([
        get().loadStoryStructure(params.runId), get().loadReviewItems(params.projectId, params.runId),
      ])
      return result
    } catch (err) {
      if (get().workspaceEpoch !== epoch) throw err
      const isConflict =
        err instanceof Error &&
        'status' in err &&
        (err as { status: number }).status === 409

      if (isConflict) {
        set({ reviewConflict: true, reviewSubmitting: false })
        const attempts = { ...get().reviewAttempts }
        delete attempts[key]
        set({ reviewAttempts: attempts })
      } else {
        set({
          reviewSubmitting: false,
          error: err instanceof Error ? err.message : '提交评审失败',
        })
      }
      throw err
    }
  },

  clearReviewConflict: () => set({ reviewConflict: false }),

  setReviewItems: (items) =>
    set({ reviewItems: items, reviewItemsIsMock: true, reviewItemsNotAvailable: false }),
}))

import { create } from 'zustand'
import type { ProjectVM, RunStatusVM, ReviewItemsVM, ReviewAcceptResultVM } from '@/types/viewModels'
import type { MockStoryStructure, MockCharacter, MockScreenplay, MockRolebook, MockValidationReport } from '@/mock/types'
import { getProjects, createProject } from '@/services/projectService'
import { startAnalyzeRun, getRunStatus } from '@/services/runService'
import { getStoryStructure, getCharacters } from '@/services/structureService'
import { getReviewItems, acceptReviewDecision } from '@/services/reviewService'
import { getScreenplay, getRolebooks, getValidationReport } from '@/services/screenplayService'
import type { ReviewActionVM } from '@/types/viewModels'
import { ApiError } from '@/api/client'

/**
 * App State — Phase 1
 *
 * Phase-1 state (projects, runs) uses view models from `@/types/viewModels`.
 * Phase-2 state (storyStructure, screenplay, rolebook, validation) still
 * uses Mock* types — those will be migrated once the backend provides them.
 *
 * Data flows:  Pages → Store → Services → API Client → Backend / Mock
 */
interface AppState {
  // ── Data: Phase 1 (view models) ────────────────────────────────────────
  projects: ProjectVM[]
  currentProject: ProjectVM | null
  currentRun: RunStatusVM | null

  // ── Data: Phase 2 (mock types, pending backend) ────────────────────────
  storyStructure: MockStoryStructure | null
  /** True when storyStructure comes from mock/demo endpoints (not real backend) */
  storyStructureIsMock: boolean
  /** True when the story structure feature is not yet connected to the real backend */
  storyStructureNotAvailable: boolean

  // ── Data: Characters (Phase 2, mock) ───────────────────────────────────
  characters: MockCharacter[] | null
  /** True when characters come from mock/demo endpoints (not real backend) */
  charactersIsMock: boolean
  /** True when the characters feature is not yet connected to the real backend */
  charactersNotAvailable: boolean

  // ── Data: Screenplay (Phase 2, mock) ───────────────────────────────────
  screenplay: MockScreenplay | null
  /** True when screenplay comes from mock/demo endpoints (not real backend) */
  screenplayIsMock: boolean
  /** True when the screenplay feature is not yet connected to the real backend */
  screenplayNotAvailable: boolean

  // ── Data: Rolebooks (Phase 2, mock) ────────────────────────────────────
  rolebooks: MockRolebook[]
  /** True when rolebooks come from mock/demo endpoints (not real backend) */
  rolebooksIsMock: boolean
  /** True when the rolebook feature is not yet connected to the real backend */
  rolebookNotAvailable: boolean

  // ── Data: Validation Report (Phase 2, mock) ────────────────────────────
  validationReport: MockValidationReport | null
  /** True when validation report comes from mock/demo endpoints (not real backend) */
  validationIsMock: boolean
  /** True when the validation feature is not yet connected to the real backend */
  validationNotAvailable: boolean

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
  loadStoryStructure: (projectId: string) => Promise<void>
  setStoryStructure: (structure: MockStoryStructure | null) => void
  loadCharacters: (projectId: string) => Promise<void>
  loadScreenplay: (projectId: string) => Promise<void>
  loadRolebooks: (projectId: string) => Promise<void>
  loadValidationReport: (projectId: string) => Promise<void>
  startRun: (projectId: string) => Promise<void>
  loadCurrentRun: (runId: string) => Promise<void>
  setCurrentRun: (run: RunStatusVM | null) => void
  startRunPolling: (runId: string) => void
  stopRunPolling: () => void
  setDrawerOpen: (open: boolean) => void
  clearError: () => void

  // ── Review Actions (D2) ────────────────────────────────────────────────
  loadReviewItems: (projectId: string, runId: string) => Promise<void>
  submitReviewDecision: (params: {
    decisionId: string
    expectedStructureArtifactId: string
    expectedSpeakerId: string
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
    // Stop any active polling before switching projects
    get().stopRunPolling()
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
    // Stop any active polling before switching projects
    get().stopRunPolling()
    set({ projectLoading: true, error: null })
    try {
      let project = get().projects.find((p) => p.id === projectId) ?? null
      if (!project) {
        await get().loadProjects()
        project = get().projects.find((p) => p.id === projectId) ?? null
      }
      set({ currentProject: project, projectLoading: false })
    } catch (err) {
      set({
        projectLoading: false,
        error: err instanceof Error ? err.message : '加载项目失败',
      })
    }
  },

  /* ─── Story Structure (Phase 2, mock) ──────────────────────────────── */

  loadStoryStructure: async (projectId: string) => {
    set({ structureLoading: true, error: null, storyStructureNotAvailable: false })
    try {
      const structure = await getStoryStructure(projectId)
      // Mark as mock data - getStoryStructure returns demo data, not real backend results
      set({ storyStructure: structure, storyStructureIsMock: true, structureLoading: false })
    } catch (err) {
      const isNotAvailable = err instanceof ApiError && err.isFeatureNotAvailable
      set({
        structureLoading: false,
        storyStructureNotAvailable: isNotAvailable,
        error: isNotAvailable ? null : (err instanceof Error ? err.message : '加载结构失败'),
      })
    }
  },

  setStoryStructure: (structure) =>
    set({ storyStructure: structure, storyStructureIsMock: true, storyStructureNotAvailable: false }),

  /* ─── Characters (Phase 2, mock) ─────────────────────────────────────── */

  loadCharacters: async (projectId: string) => {
    set({ charactersLoading: true, error: null, charactersNotAvailable: false })
    try {
      const chars = await getCharacters(projectId)
      set({ characters: chars, charactersIsMock: true, charactersLoading: false })
    } catch (err) {
      const isNotAvailable = err instanceof ApiError && err.isFeatureNotAvailable
      set({
        charactersLoading: false,
        charactersNotAvailable: isNotAvailable,
        error: isNotAvailable ? null : (err instanceof Error ? err.message : '加载角色失败'),
      })
    }
  },

  /* ─── Screenplay (Phase 2, mock) ─────────────────────────────────────── */

  loadScreenplay: async (projectId: string) => {
    set({ screenplayLoading: true, error: null, screenplayNotAvailable: false })
    try {
      const sp = await getScreenplay(projectId)
      set({ screenplay: sp, screenplayIsMock: true, screenplayLoading: false })
    } catch (err) {
      const isNotAvailable = err instanceof ApiError && err.isFeatureNotAvailable
      set({
        screenplayLoading: false,
        screenplayNotAvailable: isNotAvailable,
        error: isNotAvailable ? null : (err instanceof Error ? err.message : '加载剧本失败'),
      })
    }
  },

  /* ─── Rolebooks (Phase 2, mock) ──────────────────────────────────────── */

  loadRolebooks: async (projectId: string) => {
    set({ rolebookLoading: true, error: null, rolebookNotAvailable: false })
    try {
      const rbs = await getRolebooks(projectId)
      set({ rolebooks: rbs, rolebooksIsMock: true, rolebookLoading: false })
    } catch (err) {
      const isNotAvailable = err instanceof ApiError && err.isFeatureNotAvailable
      set({
        rolebookLoading: false,
        rolebookNotAvailable: isNotAvailable,
        error: isNotAvailable ? null : (err instanceof Error ? err.message : '加载角色本失败'),
      })
    }
  },

  /* ─── Validation Report (Phase 2, mock) ──────────────────────────────── */

  loadValidationReport: async (projectId: string) => {
    set({ validationLoading: true, error: null, validationNotAvailable: false })
    try {
      const report = await getValidationReport(projectId)
      set({ validationReport: report, validationIsMock: true, validationLoading: false })
    } catch (err) {
      const isNotAvailable = err instanceof ApiError && err.isFeatureNotAvailable
      set({
        validationLoading: false,
        validationNotAvailable: isNotAvailable,
        error: isNotAvailable ? null : (err instanceof Error ? err.message : '加载验证报告失败'),
      })
    }
  },

  /* ─── Agent Run (Phase 1) ──────────────────────────────────────────── */

  startRun: async (projectId: string) => {
    set({ runLoading: true, error: null })
    try {
      const run = await startAnalyzeRun(projectId)
      set({ currentRun: run, runLoading: false, drawerOpen: true })
      // Start polling for status updates
      get().startRunPolling(run.runId)
    } catch (err) {
      set({
        runLoading: false,
        error: err instanceof Error ? err.message : '启动运行失败',
      })
      // Re-throw so callers can handle the error (e.g. show message)
      throw err
    }
  },

  loadCurrentRun: async (runId: string) => {
    set({ runLoading: true, error: null })
    try {
      const run = await getRunStatus(runId)
      set({ currentRun: run, runLoading: false })
      // If run is still active, start polling
      if (!isRunTerminal(run.status)) {
        get().startRunPolling(runId)
      }
    } catch (err) {
      set({
        runLoading: false,
        error: err instanceof Error ? err.message : '加载运行状态失败',
      })
    }
  },

  setCurrentRun: (run) => set({ currentRun: run }),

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

    // Reset error count and record start time
    set({ runPollingErrorCount: 0, runPollingStartedAt: Date.now() })

    const interval = setInterval(async () => {
      try {
        const run = await getRunStatus(runId)
        // Success - reset consecutive error count
        set({ currentRun: run, runPollingErrorCount: 0 })

        // Stop polling when run reaches a terminal state
        if (isRunTerminal(run.status)) {
          get().stopRunPolling()
        }
      } catch (err) {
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
    set({ reviewLoading: true, error: null, reviewConflict: false, reviewItemsNotAvailable: false })
    try {
      const items = await getReviewItems(projectId, runId)
      // Mark as mock data - getReviewItems returns demo data, not real backend results
      set({ reviewItems: items, reviewItemsIsMock: true, reviewLoading: false })
    } catch (err) {
      const isNotAvailable = err instanceof ApiError && err.isFeatureNotAvailable
      set({
        reviewLoading: false,
        reviewItemsNotAvailable: isNotAvailable,
        error: isNotAvailable ? null : (err instanceof Error ? err.message : '加载评审项失败'),
      })
      throw err
    }
  },

  submitReviewDecision: async (params) => {
    set({ reviewSubmitting: true, error: null, reviewConflict: false })
    try {
      const result = await acceptReviewDecision({
        projectId: params.projectId,
        runId: params.runId,
        decisionId: params.decisionId,
        expectedStructureArtifactId: params.expectedStructureArtifactId,
        expectedSpeakerId: params.expectedSpeakerId,
        action: params.action,
        toCharacterId: params.toCharacterId,
      })

      // Update current run status from server response
      set({ currentRun: result.runStatus })

      // Remove the resolved item from the local review list
      const current = get().reviewItems
      if (current) {
        const updatedItems = current.items.filter(
          (item) => item.decisionId !== params.decisionId,
        )
        set({
          reviewItems: {
            ...current,
            structureArtifactId: result.newStructureArtifactId,
            pendingCount: result.remainingPendingCount,
            items: updatedItems,
          },
        })
      }

      set({ reviewSubmitting: false })
      return result
    } catch (err) {
      const isConflict =
        err instanceof Error &&
        'status' in err &&
        (err as { status: number }).status === 409

      if (isConflict) {
        set({ reviewConflict: true, reviewSubmitting: false })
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

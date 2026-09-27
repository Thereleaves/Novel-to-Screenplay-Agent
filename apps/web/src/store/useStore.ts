import { create } from 'zustand'
import type { ProjectVM, RunStatusVM, ReviewItemsVM, ReviewAcceptResultVM } from '@/types/viewModels'
import type { MockStoryStructure } from '@/mock/types'
import { getProjects, createProject } from '@/services/projectService'
import { startAnalyzeRun, getRunStatus } from '@/services/runService'
import { getStoryStructure } from '@/services/structureService'
import { getReviewItems, acceptReviewDecision } from '@/services/reviewService'
import type { ReviewActionVM } from '@/types/viewModels'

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

  // ── Data: Review (D2, view models) ─────────────────────────────────────
  reviewItems: ReviewItemsVM | null

  // ── UI state ────────────────────────────────────────────────────────────
  drawerOpen: boolean
  projectsLoading: boolean
  projectLoading: boolean
  runLoading: boolean
  structureLoading: boolean
  reviewLoading: boolean
  reviewSubmitting: boolean
  reviewConflict: boolean
  error: string | null

  // ── Polling state ───────────────────────────────────────────────────────
  /** Active polling interval ID, null when not polling */
  runPollingInterval: ReturnType<typeof setInterval> | null
  /** Polling interval in ms */
  readonly runPollingIntervalMs: number

  // ── Actions ─────────────────────────────────────────────────────────────
  loadProjects: () => Promise<void>
  createProject: (name: string, targetFormat?: string) => Promise<ProjectVM>
  setCurrentProject: (project: ProjectVM | null) => void
  loadProject: (projectId: string) => Promise<void>
  loadStoryStructure: (projectId: string) => Promise<void>
  setStoryStructure: (structure: MockStoryStructure | null) => void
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
  reviewItems: null,
  drawerOpen: false,
  projectsLoading: false,
  projectLoading: false,
  runLoading: false,
  structureLoading: false,
  reviewLoading: false,
  reviewSubmitting: false,
  reviewConflict: false,
  error: null,
  runPollingInterval: null,
  runPollingIntervalMs: 2000,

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

  setCurrentProject: (project) => set({ currentProject: project }),

  /**
   * Load a single project by ID.
   *
   * Since there is no GET /api/projects/{id} endpoint in Phase 1, we load
   * from the project list and find by ID.  If the list is empty, we fetch
   * it first.  Page refresh will therefore still work.
   */
  loadProject: async (projectId: string) => {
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
    set({ structureLoading: true, error: null })
    try {
      const structure = await getStoryStructure(projectId)
      set({ storyStructure: structure, structureLoading: false })
    } catch (err) {
      set({
        structureLoading: false,
        error: err instanceof Error ? err.message : '加载结构失败',
      })
    }
  },

  setStoryStructure: (structure) => set({ storyStructure: structure }),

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
   * Stops automatically when the run reaches a terminal state.
   * Safe to call multiple times — only one active poller at a time.
   */
  startRunPolling: (runId: string) => {
    const existing = get().runPollingInterval
    if (existing) {
      clearInterval(existing)
    }

    const intervalMs = get().runPollingIntervalMs
    const interval = setInterval(async () => {
      try {
        const run = await getRunStatus(runId)
        set({ currentRun: run })

        // Stop polling when run reaches a terminal state
        if (isRunTerminal(run.status)) {
          get().stopRunPolling()
        }
      } catch {
        // Silently ignore polling errors — the user can still see
        // the last known state.  A persistent failure will be surfaced
        // when they explicitly refresh.
      }
    }, intervalMs)

    set({ runPollingInterval: interval })
  },

  /**
   * Stop the active run status poller, if any.
   */
  stopRunPolling: () => {
    const interval = get().runPollingInterval
    if (interval) {
      clearInterval(interval)
      set({ runPollingInterval: null })
    }
  },

  /* ─── UI ────────────────────────────────────────────────────────────── */

  setDrawerOpen: (open) => set({ drawerOpen: open }),
  clearError: () => set({ error: null }),

  /* ─── Review (D2) ───────────────────────────────────────────────────── */

  loadReviewItems: async (projectId: string, runId: string) => {
    set({ reviewLoading: true, error: null, reviewConflict: false })
    try {
      const items = await getReviewItems(projectId, runId)
      set({ reviewItems: items, reviewLoading: false })
    } catch (err) {
      set({
        reviewLoading: false,
        error: err instanceof Error ? err.message : '加载评审项失败',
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

  setReviewItems: (items) => set({ reviewItems: items }),
}))

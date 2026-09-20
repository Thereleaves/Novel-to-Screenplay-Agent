import { create } from 'zustand'
import type { MockProject, MockAgentRun, MockStoryStructure } from '@/mock/types'
import {
  mockProjects,
  mockAgentRun,
  mockStoryStructure,
} from '@/mock/data'

/**
 * Mock-first app state
 *
 * ⚠️ 当前所有数据均为 mock，后续接入 OpenAPI 后替换
 * currentRun 的 phase/task/status 结构为 provisional mock，
 * 不代表正式 A2 Agent Contract
 */
interface AppState {
  projects: MockProject[]
  currentProject: MockProject | null
  currentRun: MockAgentRun | null
  storyStructure: MockStoryStructure | null
  drawerOpen: boolean
  setProjects: (projects: MockProject[]) => void
  setCurrentProject: (project: MockProject | null) => void
  setCurrentRun: (run: MockAgentRun | null) => void
  setStoryStructure: (structure: MockStoryStructure | null) => void
  setDrawerOpen: (open: boolean) => void
}

export const useStore = create<AppState>((set) => ({
  projects: mockProjects,
  currentProject: mockProjects[0] ?? null,
  currentRun: mockAgentRun,
  storyStructure: mockStoryStructure,
  drawerOpen: false,
  setProjects: (projects) => set({ projects }),
  setCurrentProject: (project) => set({ currentProject: project }),
  setCurrentRun: (run) => set({ currentRun: run }),
  setStoryStructure: (structure) => set({ storyStructure: structure }),
  setDrawerOpen: (open) => set({ drawerOpen: open }),
}))

import { create } from 'zustand'
import type { Project, AgentRun, StoryStructure } from '@/types'
import {
  mockProjects,
  mockAgentRun,
  mockStoryStructure,
} from '@/mock/data'

interface AppState {
  projects: Project[]
  currentProject: Project | null
  currentRun: AgentRun | null
  storyStructure: StoryStructure | null
  drawerOpen: boolean
  setProjects: (projects: Project[]) => void
  setCurrentProject: (project: Project | null) => void
  setCurrentRun: (run: AgentRun | null) => void
  setStoryStructure: (structure: StoryStructure | null) => void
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

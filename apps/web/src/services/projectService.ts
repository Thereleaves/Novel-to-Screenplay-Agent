import type { MockProject } from '@/mock/types'
import { mockProjects, mockNovelText } from '@/mock/data'

export function getProjects(): MockProject[] {
  return mockProjects
}

export function getProjectById(id: string): MockProject | undefined {
  return mockProjects.find((p) => p.id === id)
}

export function getDemoNovelText(): string {
  return mockNovelText
}

export function createProject(name: string): MockProject {
  return {
    id: `proj_${Date.now()}`,
    name,
    target_format: 'short_drama',
    status: 'DRAFT',
    current_version: 0,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  }
}

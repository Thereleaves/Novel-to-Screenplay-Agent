import type { MockScreenplay, MockRolebook, MockValidationReport, MockAgentRun } from '@/mock/types'
import {
  mockScreenplay,
  mockRolebooks,
  mockRolebookSuwan,
  mockValidationReport,
  mockAgentRun,
} from '@/mock/data'

export function getScreenplay(projectId?: string): MockScreenplay {
  if (projectId && mockScreenplay.project_id !== projectId) {
    return { ...mockScreenplay, project_id: projectId }
  }
  return mockScreenplay
}

export function getRolebook(characterId: string): MockRolebook | undefined {
  return mockRolebooks[characterId]
}

export function getRolebooks(): MockRolebook[] {
  return Object.values(mockRolebooks)
}

export function getDefaultRolebook(): MockRolebook {
  return mockRolebookSuwan
}

export function getValidationReport(): MockValidationReport {
  return mockValidationReport
}

export function getAgentRun(): MockAgentRun {
  return mockAgentRun
}

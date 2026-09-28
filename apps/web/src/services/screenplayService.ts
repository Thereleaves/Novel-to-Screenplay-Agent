import {
  getScreenplay as apiGetScreenplay,
  listRolebooks as apiListRolebooks,
  getRolebook as apiGetRolebook,
  getValidationReport as apiGetValidationReport,
  getAgentRun as apiGetAgentRun,
  triggerRun as apiTriggerRun,
} from '@/api/client'
import type { MockScreenplay, MockRolebook, MockValidationReport, MockAgentRun } from '@/mock/types'

/**
 * Screenplay Service
 */

export function getScreenplay(projectId: string): Promise<MockScreenplay> {
  return apiGetScreenplay(projectId)
}

export function getRolebook(projectId: string, characterId: string): Promise<MockRolebook | null> {
  return apiGetRolebook(projectId, characterId)
}

export function getRolebooks(projectId: string): Promise<MockRolebook[]> {
  return apiListRolebooks(projectId)
}

export function getValidationReport(projectId: string): Promise<MockValidationReport> {
  return apiGetValidationReport(projectId)
}

export function getAgentRun(projectId: string, runId: string): Promise<MockAgentRun> {
  return apiGetAgentRun(projectId, runId)
}

export function triggerRun(projectId: string): Promise<MockAgentRun> {
  return apiTriggerRun(projectId)
}

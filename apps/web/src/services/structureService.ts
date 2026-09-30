import {
  getRunStructure as apiGetRunStructure,
  getSourceSpans as apiGetSourceSpans,
  getRunResults as apiGetRunResults,
} from '@/api/client'
import {
  toStructureVM,
  toSourceSpansVM,
  toRunResultsVM,
} from '@/adapters'
import type {
  StructureVM,
  SourceSpansVM,
  RunResultsVM,
} from '@/types/viewModels'

/**
 * Structure Service — thin adapter layer.
 *
 * Pages consume view models ONLY.  Each service function calls the Runtime
 * five-endpoint client (which returns the **generated** contract DTOs) then
 * converts through `@/adapters` into UI shapes.  No hand-written second
 * contract lives here.
 */

export function getStoryStructure(runId: string): Promise<StructureVM> {
  return apiGetRunStructure(runId).then(toStructureVM)
}

export function getSourceSpans(
  projectId: string,
  sourceId: string,
): Promise<SourceSpansVM> {
  return apiGetSourceSpans(projectId, sourceId).then(toSourceSpansVM)
}

export function getRunResults(runId: string): Promise<RunResultsVM> {
  return apiGetRunResults(runId).then(toRunResultsVM)
}
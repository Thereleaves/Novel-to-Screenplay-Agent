import {
  resumeRun as apiResumeRun,
} from '@/api/client'
import { toResumeResultVM } from '@/adapters'
import type { ResumeResultVM } from '@/types/viewModels'

/**
 * Screenplay / Results Service — thin adapter layer.
 *
 * Run results (screenplay + rolebooks + validation) come from the single
 * Runtime endpoint GET /runs/{run_id}/results.  Pages consume view models
 * only; the client mock branch returns contract-shaped DTOs so the same
 * conversion path runs in demo mode.
 */

export function resumeRun(runId: string): Promise<ResumeResultVM> {
  return apiResumeRun(runId).then(toResumeResultVM)
}
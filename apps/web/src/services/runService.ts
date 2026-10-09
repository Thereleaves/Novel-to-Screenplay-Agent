/**
 * Source & Run Service — Phase 1
 *
 * Wraps source upload and agent run endpoints, returning view models.
 */

import {
  uploadSource as apiUploadSource,
  startAnalyzeRun as apiStartAnalyzeRun,
  getRun as apiGetRun,
  getDemoNovelText as apiGetDemoNovelText,
} from '@/api/client'
import { toSourceUploadResultVM, toRunStatusVM } from '@/adapters'
import type { SourceUploadResultVM, RunStatusVM } from '@/types/viewModels'

/* ─── Demo text ─────────────────────────────────────────────────────────── */

export async function getDemoNovelText(): Promise<string> {
  return apiGetDemoNovelText()
}

/* ─── Source upload ─────────────────────────────────────────────────────── */

export interface UploadSourceParams {
  projectId: string
  file?: File
  text?: string
  filename?: string
}

export async function uploadSource(params: UploadSourceParams): Promise<SourceUploadResultVM> {
  const dto = await apiUploadSource(params)
  return toSourceUploadResultVM(dto)
}

/* ─── Agent Run (analyze) ──────────────────────────────────────────────── */

export async function startAnalyzeRun(projectId: string): Promise<RunStatusVM> {
  const dto = await apiStartAnalyzeRun(projectId)
  return toRunStatusVM(dto)
}

export async function getRunStatus(runId: string): Promise<RunStatusVM> {
  const dto = await apiGetRun(runId)
  return toRunStatusVM(dto)
}

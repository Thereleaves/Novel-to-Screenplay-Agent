/**
 * Project Service — Phase 1
 *
 * Wraps the API client and returns **view models** (from `@/types/viewModels`).
 * Pages should only consume these view models — they must NOT import
 * from `@/api/generated.ts` or `@/api/client.ts` directly.
 */

import { listProjects as apiListProjects, createProject as apiCreateProject } from '@/api/client'
import type { CreateProjectRequest } from '@/api/generated'
import { toProjectVM, toProjectVMList } from '@/adapters'
import type { ProjectVM } from '@/types/viewModels'

/** Fetch the full project list. */
export async function getProjects(): Promise<ProjectVM[]> {
  const dtos = await apiListProjects()
  return toProjectVMList(dtos)
}

/** Create a new project. */
export async function createProject(name: string, targetFormat = 'short_drama'): Promise<ProjectVM> {
  const body: CreateProjectRequest = { name, target_format: targetFormat }
  const dto = await apiCreateProject(body)
  return toProjectVM(dto)
}

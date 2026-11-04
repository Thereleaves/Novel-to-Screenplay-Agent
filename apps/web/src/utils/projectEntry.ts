import type { ProjectVM } from '@/types/viewModels'

/** Preserve the backend-selected run identity across a fresh browser session. */
export function projectEntry(project: ProjectVM): string {
  const base = `/projects/${encodeURIComponent(project.id)}`
  if (!project.latestRunId) return `${base}/import`
  const page = project.status === 'screenplay_ready' ? 'screenplay' : 'structure'
  return `${base}/${page}?${new URLSearchParams({ run: project.latestRunId })}`
}

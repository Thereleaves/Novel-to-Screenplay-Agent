import { describe, expect, it } from 'vitest'
import { toProjectVM } from '@/adapters'
import { projectEntry } from '../projectEntry'

describe('saved project reentry', () => {
  const dto = { id: 'p', name: 'saved', target_format: 'short_drama', current_version: 1 }
  it.each([
    ['SCREENPLAY_READY', 'screenplay_ready', 'screenplay'],
    ['REVIEW_REQUIRED', 'review_required', 'structure'],
    ['ANALYZED', 'analyzed', 'structure'],
    ['RUNNING', 'running', 'structure'],
    ['PENDING', 'pending', 'structure'],
    ['FAILED', 'failed', 'structure'],
  ])('maps %s and restores the exact run', (status, expected, page) => {
    const project = toProjectVM({ ...dto, status, latest_run_id: 'run:p:a&b' })
    expect(project.status).toBe(expected)
    const url = new URL(projectEntry(project), 'http://localhost')
    expect(url.pathname).toBe(`/projects/p/${page}`)
    expect(url.searchParams.get('run')).toBe('run:p:a&b')
  })
  it('keeps new/legacy projects compatible without a run', () => {
    expect(projectEntry(toProjectVM({ ...dto, status: 'DRAFT' }))).toBe('/projects/p/import')
  })
})

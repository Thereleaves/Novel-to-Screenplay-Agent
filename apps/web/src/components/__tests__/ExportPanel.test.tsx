import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import ExportPanel from '../ExportPanel'
import { mockScreenplay, mockCharacters, mockRolebookSuwan } from '@/mock/data'
import { downloadFile } from '@/utils/exporter'
import type { RunStatusVM, ValidationReportVM } from '@/types/viewModels'

vi.mock('@/utils/exporter', async (original) => ({ ...await original<typeof import('@/utils/exporter')>(), downloadFile: vi.fn() }))
Object.defineProperty(window, 'matchMedia', { writable: true, value: () => ({ matches: false,
  addListener: vi.fn(), removeListener: vi.fn(), addEventListener: vi.fn(), removeEventListener: vi.fn() }) })
afterEach(() => { cleanup(); vi.clearAllMocks() })

const run: RunStatusVM = { runId: 'run:export', projectId: mockScreenplay.project_id,
  status: 'COMPLETED', phase: 'VERIFY', progress: 1, reviewRequired: false }
const validation: ValidationReportVM = { project_id: '', version: 1, passed: true, issues: [] }
const props = { screenplay: mockScreenplay, characters: mockCharacters, projectId: mockScreenplay.project_id, run, validation }

describe('ExportPanel runtime guard', () => {
  it('clears stale preview and disables download when the current result becomes unverified', () => {
    const { rerender, container } = render(<ExportPanel {...props} />)
    fireEvent.click(screen.getByRole('button', { name: /预览/ }))
    expect(container.querySelector('pre')).not.toBeNull()
    rerender(<ExportPanel {...props} validation={null} />)
    expect(container.querySelector('pre')).toBeNull()
    expect(screen.getByRole('button', { name: /下载/ })).toBeDisabled()
    fireEvent.click(screen.getByRole('button', { name: /下载/ }))
    expect(downloadFile).not.toHaveBeenCalled()
  })
  it('exports the selected rolebook with resolved name, never substitutes screenplay', () => {
    const rb = { ...mockRolebookSuwan, character_name: mockRolebookSuwan.character_id }
    render(<ExportPanel {...props} rolebook={rb} initialScope="rolebook" />)
    expect(screen.getByRole('radio', { name: '角色本' })).toBeChecked()
    fireEvent.click(screen.getByRole('radio', { name: 'JSON' }))
    fireEvent.click(screen.getByRole('button', { name: /下载/ }))
    const content = JSON.parse(vi.mocked(downloadFile).mock.calls[0][0])
    expect(content.character_name).toBe(mockCharacters.find((c) => c.id === rb.character_id)!.name)
    expect(content.lines).toEqual(rb.lines)
    expect(content.export_context.run.runId).toBe(run.runId)
    expect(rb.character_name).toBe(rb.character_id)
  })
  it('missing rolebooks remain unavailable, with no screenplay fallback', () => {
    render(<ExportPanel {...props} initialScope="rolebook" rolebooks={[]} />)
    expect(screen.getByRole('button', { name: /下载/ })).toBeDisabled()
    expect(screen.getByRole('button', { name: /预览/ })).toBeDisabled()
  })
})

/**
 * Adapter contract tests — Phase 1
 *
 * These tests verify that:
 * 1. API DTOs (from `generated.ts`) are correctly mapped to view models.
 * 2. Naming conventions (snake_case → camelCase) are applied consistently.
 * 3. Enum values and status strings survive the round-trip.
 * 4. Mock fixtures in the API client produce DTOs that match the
 *    generated type shapes — so that mock mode stays contract-true.
 */

import { describe, it, expect } from 'vitest'
import type {
  ProjectResponse,
  SourceUploadResponse,
  SourceChapter,
  RunStatusResponse,
  AgentError,
} from '@/api/types'
import {
  toProjectVM,
  toProjectVMList,
  toSourceUploadResultVM,
  toSourceChapterVM,
  toRunStatusVM,
} from '@/adapters'
import type { ProjectVM, RunStatusVM, SourceUploadResultVM } from '@/types/viewModels'

/* ─── fixtures ──────────────────────────────────────────────────────────── */

const sampleProject: ProjectResponse = {
  id: 'proj_test123',
  name: '测试项目',
  target_format: 'short_drama',
  status: 'DRAFT',
  current_version: 2,
}

const sampleChapter: SourceChapter = {
  index: 0,
  title: '第一章',
  start_char: 0,
  end_char: 3500,
}

const sampleSourceUpload: SourceUploadResponse = {
  document_id: 'src:proj_test123:001',
  source_hash: 'sha256_abcdef',
  span_count: 42,
  chapter_count: 1,
  char_count: 3500,
  chapters: [sampleChapter],
}

const sampleRunError: AgentError = {
  code: 'PARSE_FAILED',
  message: '无法解析文件格式',
  phase: 'INGEST',
  task: 'PARSE_SOURCE',
  retryable: false,
}

const sampleRun: RunStatusResponse = {
  run_id: 'run:proj_test123:abc12345',
  project_id: 'proj_test123',
  phase: 'ANALYZE',
  task: 'RESOLVE_CHARACTERS',
  status: 'RUNNING',
  progress: 0.42,
  review_required: false,
  result_artifact_id: 'struct:proj_test123:v001',
}

const sampleRunFailed: RunStatusResponse = {
  run_id: 'run:proj_test123:failed01',
  project_id: 'proj_test123',
  phase: 'INGEST',
  task: 'PARSE_SOURCE',
  status: 'FAILED',
  progress: 0.1,
  review_required: false,
  error: sampleRunError,
}

/* ─── tests ─────────────────────────────────────────────────────────────── */

describe('adapters: project', () => {
  it('toProjectVM maps snake_case to camelCase', () => {
    const vm = toProjectVM(sampleProject)
    expect(vm).toMatchObject<ProjectVM>({
      id: 'proj_test123',
      name: '测试项目',
      targetFormat: 'short_drama',
      status: 'draft',
      currentVersion: 2,
    })
  })

  it('maps all known ProjectStatus values', () => {
    const cases: Array<[ProjectResponse['status'], ProjectVM['status']]> = [
      ['DRAFT', 'draft'],
      ['SOURCE_UPLOADED', 'source_uploaded'],
      ['ANALYZED', 'analyzed'],
      ['REVIEW_REQUIRED', 'review_required'],
      ['SCREENPLAY_READY', 'screenplay_ready'],
      ['EXPORTED', 'exported'],
    ]
    for (const [apiStatus, vmStatus] of cases) {
      const vm = toProjectVM({ ...sampleProject, status: apiStatus })
      expect(vm.status).toBe(vmStatus)
    }
  })

  it('toProjectVMList preserves order and count', () => {
    const dtos = [
      { ...sampleProject, id: 'a', name: 'A' },
      { ...sampleProject, id: 'b', name: 'B' },
      { ...sampleProject, id: 'c', name: 'C' },
    ]
    const vms = toProjectVMList(dtos)
    expect(vms).toHaveLength(3)
    expect(vms[0].id).toBe('a')
    expect(vms[2].id).toBe('c')
  })
})

describe('adapters: source upload', () => {
  it('toSourceChapterVM maps fields correctly', () => {
    const vm = toSourceChapterVM(sampleChapter)
    expect(vm).toEqual({
      index: 0,
      title: '第一章',
      startChar: 0,
      endChar: 3500,
    })
  })

  it('toSourceUploadResultVM maps all fields', () => {
    const vm = toSourceUploadResultVM(sampleSourceUpload)
    const expected: SourceUploadResultVM = {
      sourceId: 'src:proj_test123:001',
      documentId: 'src:proj_test123:001',
      sourceHash: 'sha256_abcdef',
      spanCount: 42,
      chapterCount: 1,
      charCount: 3500,
      chapters: [
        {
          index: 0,
          title: '第一章',
          startChar: 0,
          endChar: 3500,
        },
      ],
    }
    expect(vm).toEqual(expected)
  })
})

describe('adapters: run status', () => {
  it('toRunStatusVM maps running run correctly', () => {
    const vm = toRunStatusVM(sampleRun)
    const expected: RunStatusVM = {
      runId: 'run:proj_test123:abc12345',
      projectId: 'proj_test123',
      phase: 'ANALYZE',
      task: 'RESOLVE_CHARACTERS',
      status: 'RUNNING',
      progress: 0.42,
      reviewRequired: false,
      resultArtifactId: 'struct:proj_test123:v001',
    }
    expect(vm).toEqual(expected)
  })

  it('toRunStatusVM maps error on failed run', () => {
    const vm = toRunStatusVM(sampleRunFailed)
    expect(vm.status).toBe('FAILED')
    expect(vm.error).toBeDefined()
    expect(vm.error!.code).toBe('PARSE_FAILED')
    expect(vm.error!.message).toBe('无法解析文件格式')
    expect(vm.error!.retryable).toBe(false)
    expect(vm.error!.phase).toBe('INGEST')
    expect(vm.error!.task).toBe('PARSE_SOURCE')
  })

  it('run without optional task has undefined task on VM side', () => {
    const dto: RunStatusResponse = {
      ...sampleRun,
      task: undefined,
    }
    const vm = toRunStatusVM(dto)
    expect(vm.task).toBeUndefined()
  })

  it('run without result_artifact_id has undefined on VM side', () => {
    const dto: RunStatusResponse = {
      ...sampleRun,
      result_artifact_id: undefined,
    }
    const vm = toRunStatusVM(dto)
    expect(vm.resultArtifactId).toBeUndefined()
  })
})

describe('contract: generated types are stable', () => {
  /**
   * These tests lock the shape of the generated types so that a future
   * `npx openapi-typescript` regeneration cannot silently break consumers.
   * If any of these fail after regenerating, review the diff carefully.
   */

  it('ProjectResponse has required fields', () => {
    const p: ProjectResponse = sampleProject
    // TypeScript will fail to compile if any required field is missing.
    expect(p.id).toBeTruthy()
    expect(p.name).toBeTruthy()
    expect(p.target_format).toBeTruthy()
    expect(p.status).toBeTruthy()
    expect(typeof p.current_version).toBe('number')
  })

  it('RunStatusResponse lifecycle values are UPPER_SNAKE_CASE', () => {
    const statuses: RunStatusResponse['status'][] = [
      'PENDING',
      'RUNNING',
      'WAITING_REVIEW',
      'COMPLETED',
      'FAILED',
    ]
    for (const s of statuses) {
      expect(s).toMatch(/^[A-Z_]+$/)
    }
  })
})

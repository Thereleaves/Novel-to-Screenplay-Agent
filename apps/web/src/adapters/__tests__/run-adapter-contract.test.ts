/**
 * Run status adapter contract tests
 *
 * These tests verify that:
 * 1. RunStatusResponse → RunStatusVM mapping is correct (snake_case → camelCase).
 * 2. Null / undefined fields on the DTO side become undefined on the VM side.
 * 3. Error objects are properly mapped via toRunErrorVM.
 * 4. Upload flow integration: SourceUploadResponse → SourceUploadResultVM
 *    mapping preserves all key fields correctly.
 */

import { describe, it, expect } from 'vitest'
import type {
  RunStatusResponse,
  AgentError,
  SourceUploadResponse,
  SourceChapter,
} from '@/api/types'
import {
  toRunStatusVM,
  toSourceUploadResultVM,
} from '@/adapters'
import type { RunStatusVM, RunErrorVM, SourceUploadResultVM } from '@/types/viewModels'

/* ─── fixtures ──────────────────────────────────────────────────────────── */

const sampleRunError: AgentError = {
  code: 'PARSE_FAILED',
  message: '无法解析文件格式',
  phase: 'INGEST',
  task: 'PARSE_SOURCE',
  retryable: false,
  detail: 'file encoding not supported',
}

const sampleRun: RunStatusResponse = {
  run_id: 'run:proj_test:abc12345',
  project_id: 'proj_test',
  phase: 'ANALYZE',
  task: 'RESOLVE_CHARACTERS',
  status: 'RUNNING',
  progress: 0.42,
  review_required: false,
  result_artifact_id: 'struct:proj_test:v001',
}

const sampleFailedRun: RunStatusResponse = {
  run_id: 'run:proj_test:failed01',
  project_id: 'proj_test',
  phase: 'INGEST',
  task: 'PARSE_SOURCE',
  status: 'FAILED',
  progress: 0.1,
  review_required: false,
  error: sampleRunError,
}

const sampleChapter: SourceChapter = {
  index: 0,
  title: '第一章 初见',
  start_char: 0,
  end_char: 3500,
}

const sampleSourceUpload: SourceUploadResponse = {
  document_id: 'src:proj_test:001',
  source_hash: 'sha256_abcdef1234567890',
  span_count: 42,
  chapter_count: 1,
  char_count: 3500,
  chapters: [sampleChapter],
}

/* =========================================================================
 * toRunStatusVM — basic mapping
 * ======================================================================= */

describe('adapters: toRunStatusVM', () => {
  it('maps snake_case to camelCase', () => {
    const vm = toRunStatusVM(sampleRun)
    const expected: RunStatusVM = {
      runId: 'run:proj_test:abc12345',
      projectId: 'proj_test',
      phase: 'ANALYZE',
      task: 'RESOLVE_CHARACTERS',
      status: 'RUNNING',
      progress: 0.42,
      reviewRequired: false,
      resultArtifactId: 'struct:proj_test:v001',
    }
    expect(vm).toEqual(expected)
  })

  it('handles null task (converts to undefined)', () => {
    const dto: RunStatusResponse = {
      ...sampleRun,
      // task is nullable in the generated schema — testing runtime null handling
      task: null,
    }
    const vm = toRunStatusVM(dto)
    expect(vm.task).toBeUndefined()
  })

  it('handles undefined task (converts to undefined)', () => {
    const dto: RunStatusResponse = {
      ...sampleRun,
      task: undefined,
    }
    const vm = toRunStatusVM(dto)
    expect(vm.task).toBeUndefined()
  })

  it('handles null result_artifact_id (converts to undefined)', () => {
    const dto: RunStatusResponse = {
      ...sampleRun,
      // result_artifact_id is nullable in the generated schema — testing runtime null handling
      result_artifact_id: null,
    }
    const vm = toRunStatusVM(dto)
    expect(vm.resultArtifactId).toBeUndefined()
  })

  it('handles undefined result_artifact_id (converts to undefined)', () => {
    const dto: RunStatusResponse = {
      ...sampleRun,
      result_artifact_id: undefined,
    }
    const vm = toRunStatusVM(dto)
    expect(vm.resultArtifactId).toBeUndefined()
  })

  it('handles error object on failed run', () => {
    const vm = toRunStatusVM(sampleFailedRun)
    expect(vm.status).toBe('FAILED')
    expect(vm.error).toBeDefined()
    expect(vm.error!.code).toBe('PARSE_FAILED')
    expect(vm.error!.message).toBe('无法解析文件格式')
  })

  it('run without error has undefined error on VM side', () => {
    const vm = toRunStatusVM(sampleRun)
    expect(vm.error).toBeUndefined()
  })
})

/* =========================================================================
 * toRunErrorVM — tested via toRunStatusVM error field
 * ======================================================================= */

describe('adapters: toRunErrorVM (via toRunStatusVM)', () => {
  it('correctly maps all error fields', () => {
    const vm = toRunStatusVM(sampleFailedRun)
    const error = vm.error!

    const expected: RunErrorVM = {
      code: 'PARSE_FAILED',
      message: '无法解析文件格式',
      phase: 'INGEST',
      task: 'PARSE_SOURCE',
      retryable: false,
      detail: 'file encoding not supported',
    }
    expect(error).toEqual(expected)
  })

  it('maps error with null task to undefined task on VM', () => {
    const errorWithNullTask: AgentError = {
      ...sampleRunError,
      // task is nullable in the generated schema — testing runtime null handling
      task: null,
    }
    const dto: RunStatusResponse = {
      ...sampleFailedRun,
      error: errorWithNullTask,
    }
    const vm = toRunStatusVM(dto)
    expect(vm.error!.task).toBeUndefined()
  })

  it('maps error with no detail field', () => {
    const errorNoDetail: AgentError = {
      code: 'UNKNOWN_ERROR',
      message: '发生未知错误',
      phase: 'ANALYZE',
      task: 'RESOLVE_CHARACTERS',
      retryable: true,
    }
    const dto: RunStatusResponse = {
      ...sampleFailedRun,
      error: errorNoDetail,
    }
    const vm = toRunStatusVM(dto)
    expect(vm.error!.code).toBe('UNKNOWN_ERROR')
    expect(vm.error!.retryable).toBe(true)
    expect(vm.error!.detail).toBeUndefined()
  })
})

/* =========================================================================
 * Upload flow integration — SourceUploadResponse → SourceUploadResultVM
 * ======================================================================= */

describe('adapters: upload flow (SourceUploadResponse → SourceUploadResultVM)', () => {
  it('keeps storage source identity distinct from parsed document identity', () => {
    const vm = toSourceUploadResultVM({ ...sampleSourceUpload, source_id: 'src:real:001', document_id: 'doc_hash' })
    expect(vm.sourceId).toBe('src:real:001')
    expect(vm.documentId).toBe('doc_hash')
  })
  it('correctly maps all top-level fields with camelCase', () => {
    const vm = toSourceUploadResultVM(sampleSourceUpload)
    const expected: SourceUploadResultVM = {
      sourceId: 'src:proj_test:001',
      documentId: 'src:proj_test:001',
      sourceHash: 'sha256_abcdef1234567890',
      spanCount: 42,
      chapterCount: 1,
      charCount: 3500,
      chapters: expect.any(Array),
    }
    expect(vm).toMatchObject(expected)
  })

  it('preserves char_count as charCount', () => {
    const vm = toSourceUploadResultVM(sampleSourceUpload)
    expect(vm.charCount).toBe(3500)
    expect(typeof vm.charCount).toBe('number')
  })

  it('maps document_id to documentId', () => {
    const vm = toSourceUploadResultVM(sampleSourceUpload)
    expect(vm.documentId).toBe('src:proj_test:001')
  })

  it('maps source_hash to sourceHash', () => {
    const vm = toSourceUploadResultVM(sampleSourceUpload)
    expect(vm.sourceHash).toBe('sha256_abcdef1234567890')
  })

  it('maps span_count to spanCount', () => {
    const vm = toSourceUploadResultVM(sampleSourceUpload)
    expect(vm.spanCount).toBe(42)
  })

  it('maps chapter_count to chapterCount', () => {
    const vm = toSourceUploadResultVM(sampleSourceUpload)
    expect(vm.chapterCount).toBe(1)
  })

  it('correctly maps nested chapters array', () => {
    const vm = toSourceUploadResultVM(sampleSourceUpload)
    expect(vm.chapters).toHaveLength(1)
    expect(vm.chapters[0]).toEqual({
      index: 0,
      title: '第一章 初见',
      startChar: 0,
      endChar: 3500,
    })
  })

  it('handles multiple chapters', () => {
    const multiChapterUpload: SourceUploadResponse = {
      ...sampleSourceUpload,
      chapter_count: 3,
      chapters: [
        { index: 0, title: '第一章', start_char: 0, end_char: 1000 },
        { index: 1, title: '第二章', start_char: 1000, end_char: 2500 },
        { index: 2, title: '第三章', start_char: 2500, end_char: 3500 },
      ],
    }
    const vm = toSourceUploadResultVM(multiChapterUpload)
    expect(vm.chapters).toHaveLength(3)
    expect(vm.chapters[1].title).toBe('第二章')
    expect(vm.chapters[2].startChar).toBe(2500)
    expect(vm.chapters[2].endChar).toBe(3500)
  })

  it('VM conforms to SourceUploadResultVM type shape', () => {
    const vm = toSourceUploadResultVM(sampleSourceUpload)
    // TypeScript compilation validates the return type
    const typedVm: SourceUploadResultVM = vm
    expect(typedVm.documentId).toBeTruthy()
    expect(typeof typedVm.charCount).toBe('number')
    expect(typeof typedVm.spanCount).toBe('number')
    expect(Array.isArray(typedVm.chapters)).toBe(true)
  })
})

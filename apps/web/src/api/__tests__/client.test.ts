/**
 * API Client tests — upload & run functionality
 *
 * These tests verify that:
 * 1. Error message extraction (extractFastApiMessage) handles all FastAPI
 *    error shapes correctly via the public apiRequest surface.
 * 2. uploadSource builds FormData properly for both file and text uploads.
 * 3. startAnalyzeRun / getRun hit the correct endpoints.
 * 4. ApiError is thrown with proper status codes and detail preservation.
 *
 * Mocking strategy: vi.fn() on globalThis.fetch — no MSW dependency.
 */

import { describe, it, expect, beforeEach, vi } from 'vitest'
import {
  uploadSource,
  startAnalyzeRun,
  getRun,
  ApiError,
} from '../client'
import type { SourceUploadResponse, RunStatusResponse } from '../types'

/* ─── fetch mock setup ─────────────────────────────────────────────────── */

const mockFetch = vi.fn()
// eslint-disable-next-line @typescript-eslint/no-explicit-any
;(globalThis as any).fetch = mockFetch

function mockResponse(body: unknown, status = 200, init?: ResponseInit) {
  const payload = typeof body === 'string' ? body : JSON.stringify(body)
  mockFetch.mockResolvedValueOnce({
    ok: status >= 200 && status < 300,
    status,
    json: () => Promise.resolve(body),
    text: () => Promise.resolve(payload),
    ...init,
  })
}

function mockErrorResponse(body: unknown, status: number) {
  mockFetch.mockResolvedValueOnce({
    ok: false,
    status,
    json: () => Promise.resolve(body),
    text: () => Promise.resolve(JSON.stringify(body)),
  })
}

beforeEach(() => {
  mockFetch.mockClear()
})

/* ─── helpers ───────────────────────────────────────────────────────────── */

function getCapturedUrl(): string {
  expect(mockFetch).toHaveBeenCalledTimes(1)
  return mockFetch.mock.calls[0][0] as string
}

function getCapturedOptions(): RequestInit {
  expect(mockFetch).toHaveBeenCalledTimes(1)
  return mockFetch.mock.calls[0][1] as RequestInit
}

/* =========================================================================
 * extractFastApiMessage — tested indirectly via apiRequest error handling
 * ======================================================================= */

describe('API client: error message extraction (extractFastApiMessage)', () => {
  it('extracts string detail correctly', async () => {
    mockErrorResponse({ detail: 'Project not found' }, 404)

    let thrown: ApiError | null = null
    try {
      await getRun('run_does_not_exist')
    } catch (e) {
      thrown = e as ApiError
    }

    expect(thrown).toBeInstanceOf(ApiError)
    expect(thrown!.message).toBe('Project not found')
    expect(thrown!.status).toBe(404)
  })

  it('extracts array of validation error objects correctly (422)', async () => {
    mockErrorResponse(
      {
        detail: [
          {
            loc: ['body', 'name'],
            msg: 'field required',
            type: 'value_error.missing',
          },
        ],
      },
      422,
    )

    let thrown: ApiError | null = null
    try {
      await getRun('run_bad')
    } catch (e) {
      thrown = e as ApiError
    }

    expect(thrown).toBeInstanceOf(ApiError)
    expect(thrown!.status).toBe(422)
    expect(thrown!.message).toContain('body → name')
    expect(thrown!.message).toContain('field required')
  })

  it('handles object detail with message field', async () => {
    mockErrorResponse(
      {
        detail: {
          message: 'Custom structured error message',
          code: 'CUSTOM_ERR',
        },
      },
      400,
    )

    let thrown: ApiError | null = null
    try {
      await getRun('run_x')
    } catch (e) {
      thrown = e as ApiError
    }

    expect(thrown).toBeInstanceOf(ApiError)
    expect(thrown!.message).toBe('Custom structured error message')
    expect(thrown!.status).toBe(400)
  })

  it('handles object detail with msg field', async () => {
    mockErrorResponse(
      {
        detail: {
          msg: 'Error via msg field',
        },
      },
      400,
    )

    let thrown: ApiError | null = null
    try {
      await getRun('run_x')
    } catch (e) {
      thrown = e as ApiError
    }

    expect(thrown).toBeInstanceOf(ApiError)
    expect(thrown!.message).toBe('Error via msg field')
    expect(thrown!.status).toBe(400)
  })

  it('handles unexpected shapes gracefully (null body)', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 500,
      json: () => Promise.reject(new Error('invalid json')),
      text: () => Promise.resolve(''),
    })

    let thrown: ApiError | null = null
    try {
      await getRun('run_x')
    } catch (e) {
      thrown = e as ApiError
    }

    expect(thrown).toBeInstanceOf(ApiError)
    expect(thrown!.status).toBe(500)
    expect(thrown!.message).toBe('HTTP 500')
  })

  it('handles empty array detail gracefully', async () => {
    mockErrorResponse({ detail: [] }, 422)

    let thrown: ApiError | null = null
    try {
      await getRun('run_x')
    } catch (e) {
      thrown = e as ApiError
    }

    expect(thrown).toBeInstanceOf(ApiError)
    expect(thrown!.status).toBe(422)
    // Empty array falls through to the HTTP status fallback
    expect(thrown!.message).toBe('HTTP 422')
  })
})

/* =========================================================================
 * ApiError & error handling behaviour
 * ======================================================================= */

describe('API client: ApiError behaviour', () => {
  it('API errors are properly thrown as ApiError with status code', async () => {
    mockErrorResponse({ detail: 'Not found' }, 404)

    let thrown: ApiError | null = null
    try {
      await getRun('run_404')
    } catch (e) {
      thrown = e as ApiError
    }

    expect(thrown).toBeInstanceOf(ApiError)
    expect(thrown!.status).toBe(404)
    expect(thrown!.name).toBe('ApiError')
    expect(thrown!.message).toBe('Not found')
  })

  it('409 conflict errors preserve the detail message', async () => {
    const conflictDetail = '版本冲突：结构快照已更新，请刷新页面后重试'
    mockErrorResponse(
      {
        detail: conflictDetail,
        error_code: 'VERSION_CONFLICT',
      },
      409,
    )

    let thrown: ApiError | null = null
    try {
      await getRun('run_conflict')
    } catch (e) {
      thrown = e as ApiError
    }

    expect(thrown).toBeInstanceOf(ApiError)
    expect(thrown!.status).toBe(409)
    expect(thrown!.message).toBe(conflictDetail)
    expect(thrown!.detail).toBe(conflictDetail)
    expect(thrown!.errorCode).toBe('VERSION_CONFLICT')
  })

  it('5xx errors are marked retryable', async () => {
    mockErrorResponse({ detail: 'Internal server error' }, 500)

    let thrown: ApiError | null = null
    try {
      await getRun('run_500')
    } catch (e) {
      thrown = e as ApiError
    }

    expect(thrown).toBeInstanceOf(ApiError)
    expect(thrown!.retryable).toBe(true)
  })

  it('4xx errors are not retryable by default', async () => {
    mockErrorResponse({ detail: 'Bad request' }, 400)

    let thrown: ApiError | null = null
    try {
      await getRun('run_400')
    } catch (e) {
      thrown = e as ApiError
    }

    expect(thrown).toBeInstanceOf(ApiError)
    expect(thrown!.retryable).toBe(false)
  })
})

/* =========================================================================
 * uploadSource — FormData building
 * ======================================================================= */

describe('API client: uploadSource', () => {
  const sampleUploadResponse: SourceUploadResponse = {
    document_id: 'src:proj_test:001',
    source_hash: 'sha256_abcdef',
    span_count: 42,
    chapter_count: 1,
    char_count: 3500,
    chapters: [
      {
        index: 0,
        title: '第一章',
        start_char: 0,
        end_char: 3500,
      },
    ],
  }

  it('correctly builds FormData with file', async () => {
    mockResponse(sampleUploadResponse)

    const file = new File(['小说内容'.repeat(100)], 'novel.txt', {
      type: 'text/plain',
    })

    const result = await uploadSource({
      projectId: 'proj_test',
      file,
    })

    // Verify URL
    const url = getCapturedUrl()
    expect(url).toContain('/api/projects/proj_test/sources')

    // Verify method
    const opts = getCapturedOptions()
    expect(opts.method).toBe('POST')

    // Verify body is FormData and contains the file
    expect(opts.body).toBeInstanceOf(FormData)
    const formData = opts.body as FormData
    expect(formData.has('file')).toBe(true)
    expect(formData.get('file')).toBeInstanceOf(File)
    expect((formData.get('file') as File).name).toBe('novel.txt')

    // Verify response parsing
    expect(result.document_id).toBe('src:proj_test:001')
    expect(result.char_count).toBe(3500)
  })

  it('correctly sends text content', async () => {
    mockResponse(sampleUploadResponse)

    const textContent = '这是一段测试小说文本。'
    const result = await uploadSource({
      projectId: 'proj_test',
      text: textContent,
      filename: 'pasted.txt',
    })

    const opts = getCapturedOptions()
    expect(opts.method).toBe('POST')
    expect(opts.body).toBeInstanceOf(FormData)

    const formData = opts.body as FormData
    expect(formData.has('text')).toBe(true)
    expect(formData.get('text')).toBe(textContent)
    expect(formData.has('filename')).toBe(true)
    expect(formData.get('filename')).toBe('pasted.txt')

    expect(result).toBeDefined()
    expect(result.document_id).toBeTruthy()
  })

  it('URL-encodes projectId in the path', async () => {
    mockResponse(sampleUploadResponse)

    await uploadSource({
      projectId: 'proj/with/slashes',
      text: 'hello',
    })

    const url = getCapturedUrl()
    expect(url).toContain('/api/projects/proj%2Fwith%2Fslashes/sources')
  })

  it('POST requests include Idempotency-Key header', async () => {
    mockResponse(sampleUploadResponse)

    await uploadSource({
      projectId: 'proj_test',
      text: 'hello',
    })

    const opts = getCapturedOptions()
    const headers = opts.headers as Record<string, string>
    expect(headers['Idempotency-Key']).toBeDefined()
    expect(typeof headers['Idempotency-Key']).toBe('string')
    expect(headers['Idempotency-Key'].length).toBeGreaterThan(0)
  })
})

/* =========================================================================
 * startAnalyzeRun & getRun — endpoint correctness
 * ======================================================================= */

describe('API client: run endpoints', () => {
  const sampleRunResponse: RunStatusResponse = {
    run_id: 'run:proj_test:abc123',
    project_id: 'proj_test',
    phase: 'INGEST',
    task: 'PARSE_SOURCE',
    status: 'RUNNING',
    progress: 0.0,
    review_required: false,
    result_artifact_id: undefined,
  }

  describe('startAnalyzeRun', () => {
    it('calls correct endpoint (POST /projects/{projectId}/runs/analyze)', async () => {
      mockResponse(sampleRunResponse)

      const result = await startAnalyzeRun('proj_test')

      const url = getCapturedUrl()
      expect(url).toContain('/api/projects/proj_test/runs/analyze')

      const opts = getCapturedOptions()
      expect(opts.method).toBe('POST')

      expect(result.run_id).toBe('run:proj_test:abc123')
      expect(result.status).toBe('RUNNING')
    })

    it('URL-encodes projectId', async () => {
      mockResponse(sampleRunResponse)

      await startAnalyzeRun('proj/123')

      const url = getCapturedUrl()
      expect(url).toContain('/api/projects/proj%2F123/runs/analyze')
    })
  })

  describe('getRun', () => {
    it('calls correct endpoint (GET /runs/{runId})', async () => {
      mockResponse({
        ...sampleRunResponse,
        status: 'COMPLETED',
        progress: 1.0,
        result_artifact_id: 'struct:proj_test:v001',
      })

      const result = await getRun('run:proj_test:abc123')

      const url = getCapturedUrl()
      expect(url).toContain('/api/runs/run%3Aproj_test%3Aabc123')

      const opts = getCapturedOptions()
      // GET requests have no method specified or method is undefined/GET
      expect(opts.method ?? 'GET').toBe('GET')

      expect(result.run_id).toBe('run:proj_test:abc123')
      expect(result.status).toBe('COMPLETED')
      expect(result.result_artifact_id).toBe('struct:proj_test:v001')
    })

    it('URL-encodes runId with colons', async () => {
      mockResponse(sampleRunResponse)

      await getRun('run:proj:id')

      const url = getCapturedUrl()
      expect(url).toContain('/api/runs/run%3Aproj%3Aid')
    })
  })
})

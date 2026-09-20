// API client — P0 uses mock data with a thin abstraction for future real API calls

const API_BASE = '/api'

function genIdempotencyKey(): string {
  return `key_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) ?? {}),
  }

  if (options.method === 'POST') {
    headers['Idempotency-Key'] = genIdempotencyKey()
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers })

  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    const err = new Error(body.message ?? `HTTP ${res.status}`) as Error & {
      errorCode?: string
      stage?: string
      retryable?: boolean
    }
    err.errorCode = body.error_code
    err.stage = body.stage
    err.retryable = body.retryable
    throw err
  }

  return res.json()
}

// SSE event subscription
export function subscribeRunEvents(
  runId: string,
  onEvent: (data: { stage: string; progress: number; message: string; pending_review_count: number }) => void,
  onError?: (err: Event) => void,
): EventSource {
  const es = new EventSource(`${API_BASE}/runs/${runId}/events`)
  es.onmessage = (ev) => {
    try {
      const data = JSON.parse(ev.data)
      onEvent(data)
    } catch {
      // ignore parse errors
    }
  }
  es.onerror = (err) => {
    onError?.(err)
  }
  return es
}

// ============= Export API =============

import type { MockExportRequest, MockExportResult } from '@/mock/types'

export async function requestExport(
  req: MockExportRequest,
): Promise<MockExportResult> {
  return apiRequest<MockExportResult>('/exports', {
    method: 'POST',
    body: JSON.stringify(req),
  })
}

export async function getExport(
  exportId: string,
): Promise<MockExportResult> {
  return apiRequest<MockExportResult>(`/exports/${exportId}`)
}

export async function listExports(
  projectId: string,
): Promise<MockExportResult[]> {
  return apiRequest<MockExportResult[]>(`/projects/${projectId}/exports`)
}

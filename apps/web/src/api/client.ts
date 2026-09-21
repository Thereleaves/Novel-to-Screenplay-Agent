// API client foundation. Only call paths present in generated-schema.d.ts.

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

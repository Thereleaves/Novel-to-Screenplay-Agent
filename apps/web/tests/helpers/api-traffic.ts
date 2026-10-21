import type { Page, Request } from '@playwright/test'

export type ApiTrafficEntry = { method: string; path: string; status: number | 'pending' | 'failed' }

/** Read at teardown, after responses arrive. No headers, bodies or query secrets. */
export function recordApiTraffic(page: Page): () => ApiTrafficEntry[] {
  const entries = new Map<Request, ApiTrafficEntry>()
  page.on('request', (req) => {
    const path = new URL(req.url()).pathname
    if (path.startsWith('/api/')) entries.set(req, { method: req.method(), path, status: 'pending' })
  })
  page.on('response', (res) => {
    const entry = entries.get(res.request())
    if (entry) entry.status = res.status()
  })
  page.on('requestfailed', (req) => {
    const entry = entries.get(req)
    if (entry) entry.status = 'failed'
  })
  return () => [...entries.values()]
}

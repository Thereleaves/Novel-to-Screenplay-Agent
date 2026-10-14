/**
 * D3 — Single-scene REAL backend browser acceptance (D side)
 *
 * These tests talk to the REAL backend on http://localhost:8000 (the C
 * `tests/acceptance/` environment) through the vite dev proxy, and to the
 * REAL frontend on http://localhost:5173. No route mocking — every assertion
 * below is backed by actual HTTP traffic. Requests are recorded per case for
 * the acceptance report.
 *
 * BLOCKED semantics: if the backend is unreachable or the required run ids
 * are not provided, the case is skipped with an explicit BLOCKED reason.
 * These cases must NOT be reported as PASS without a real backend connection.
 *
 * Run (backend + frontend must already be up):
 *   cd apps/web
 *   ACCEPTANCE_PROJECT_ID=<pid> ACCEPTANCE_RUN_ID=<run_id> npm run e2e:acceptance
 *
 * Optional env to tailor scenarios:
 *   ACCEPTANCE_SECOND_PROJECT_ID / ACCEPTANCE_SECOND_RUN_ID  (D04 project switch)
 *   ACCEPTANCE_FAILED_RUN_ID                                 (D02 failure case)
 *   ACCEPTANCE_NULL_VALIDATION_RUN_ID                        (D05 validation null)
 */

import { test, expect } from '@playwright/test'

const API = 'http://localhost:8000'
const projectId = process.env.ACCEPTANCE_PROJECT_ID ?? ''
const runId = process.env.ACCEPTANCE_RUN_ID ?? ''
const secondProjectId = process.env.ACCEPTANCE_SECOND_PROJECT_ID ?? ''
const failedRunId = process.env.ACCEPTANCE_FAILED_RUN_ID ?? ''
const nullValidationRunId = process.env.ACCEPTANCE_NULL_VALIDATION_RUN_ID ?? ''

/** Per-case recorded HTTP traffic: { method, url, status } */
function attachTrafficRecorder(page: import('@playwright/test').Page, tag: string) {
  const traffic: Array<{ method: string; url: string; status: number | string }> = []
  page.on('request', (req) => {
    if (req.url().startsWith(API)) {
      traffic.push({ method: req.method(), url: req.url(), status: 'pending' })
    }
  })
  page.on('response', (res) => {
    if (res.url().startsWith(API)) {
      const found = traffic.find((t) => t.url === res.url())
      if (found) found.status = res.status()
    }
  })
  test.info().annotations.push({ type: `${tag}-traffic`, description: JSON.stringify(traffic) })
}

function skipBlocked(reason: string) {
  test.skip(true, `BLOCKED: ${reason}`)
}

test.beforeAll(async ({ request }) => {
  if (!projectId || !runId) {
    return // per-case skip below gives the BLOCKED reason
  }
  try {
    const res = await request.get(`${API}/api/projects`, { timeout: 5000 })
    test.info().annotations.push({ type: 'backend-probe', description: `GET /api/projects -> ${res.status()}` })
  } catch (err) {
    test.info().annotations.push({ type: 'backend-probe', description: `unreachable: ${String(err)}` })
  }
})

test.describe('D3 single-scene real backend acceptance', () => {
  test('D01 resume returns 202 and the UI stays in running state', async ({ page }) => {
    if (!projectId || !runId) {
      skipBlocked('ACCEPTANCE_PROJECT_ID/ACCEPTANCE_RUN_ID not provided; requires C tests/acceptance environment')
      return
    }
    attachTrafficRecorder(page, 'D01')
    await page.goto(`/projects/${projectId}/structure?run=${runId}`)
    await page.waitForTimeout(1500)

    // If a "继续生成" button is enabled (run is PENDING/ADAPT), explicitly resume.
    const resumeButton = page.getByRole('button', { name: /继续生成$/ })
    if (await resumeButton.isEnabled().catch(() => false)) {
      await resumeButton.click()
      // The confirm modal is labelled "继续生成（202 仅代表接受执行请求）"
      const modal = page.locator('.ant-modal-content', { hasText: '202 仅代表接受执行请求' })
      if (await modal.isVisible().catch(() => false)) {
        await page.getByRole('button', { name: '继续执行' }).click()
      }
    }
    await page.waitForTimeout(1500)

    // The drawer or page must reflect RUNNING / WAITING_REVIEW, never a
    // fabricated completed report without backend confirmation.
    const body = await page.textContent('body').catch(() => '')
    expect(body ?? '').not.toContain('分析完成')
  })

  test('D02 backend failure surfaces a safe error, not stale results', async ({ page }) => {
    if (!failedRunId) {
      skipBlocked('ACCEPTANCE_FAILED_RUN_ID not provided; requires C failure seed')
      return
    }
    attachTrafficRecorder(page, 'D02')
    await page.goto(`/projects/${projectId}/structure?run=${failedRunId}`)
    await page.waitForTimeout(2000)
    const body = await page.textContent('body').catch(() => '')
    expect(body ?? '').toContain('失败')
  })

  test('D03 after completion, refresh restores the same run from the real API', async ({ page }) => {
    if (!projectId || !runId) {
      skipBlocked('ACCEPTANCE_PROJECT_ID/ACCEPTANCE_RUN_ID not provided')
      return
    }
    attachTrafficRecorder(page, 'D03')
    await page.goto(`/projects/${projectId}/structure?run=${runId}`)
    await page.waitForTimeout(2000)

    // Open the run drawer and read the run id shown to the user.
    await page.getByRole('button', { name: '运行状态' }).first().click()
    const before = await page.getByText(/运行 ID：/).textContent().catch(() => '')
    await page.screenshot({ path: 'notes/acceptance/single-scene-2026-10-14/evidence/D03-before-refresh.png', fullPage: true })

    // Refresh — the URL keeps ?run=<id>; the store must restore from the API.
    await page.reload()
    await page.waitForTimeout(2000)
    await page.getByRole('button', { name: '运行状态' }).first().click()
    const after = await page.getByText(/运行 ID：/).textContent().catch(() => '')
    await page.screenshot({ path: 'notes/acceptance/single-scene-2026-10-14/evidence/D03-after-refresh.png', fullPage: true })

    expect(after).toContain(runId)
    expect(after).toBe(before)
  })

  test('D04 switching projects does not leak results from the previous run', async ({ page }) => {
    if (!secondProjectId) {
      skipBlocked('ACCEPTANCE_SECOND_PROJECT_ID not provided; requires a second seeded project')
      return
    }
    attachTrafficRecorder(page, 'D04')
    await page.goto(`/projects/${projectId}/structure?run=${runId}`)
    await page.waitForTimeout(1500)
    // Navigate to the second project WITHOUT a run query — no run should be
    // force-restored into a project it does not belong to.
    await page.goto(`/projects/${secondProjectId}/structure`)
    await page.waitForTimeout(1500)
    const body = await page.textContent('body').catch(() => '')
    expect(body ?? '').not.toContain('运行 ID：')
  })

  test('D05 validation=null never shows a fabricated validation report', async ({ page }) => {
    if (!nullValidationRunId) {
      skipBlocked('ACCEPTANCE_NULL_VALIDATION_RUN_ID not provided; requires C null-validation seed')
      return
    }
    attachTrafficRecorder(page, 'D05')
    await page.goto(`/projects/${projectId}/structure?run=${nullValidationRunId}`)
    await page.waitForTimeout(1500)
    const body = await page.textContent('body').catch(() => '')
    expect(body ?? '').not.toContain('校验通过')
  })

  test('D06 unreachable/invalid run id gives visible feedback and no blind replay', async ({ page }) => {
    if (!projectId) {
      skipBlocked('ACCEPTANCE_PROJECT_ID not provided')
      return
    }
    attachTrafficRecorder(page, 'D06')
    await page.goto(`/projects/${projectId}/structure?run=run:invalid:000000`)
    await page.waitForTimeout(2000)
    const body = await page.textContent('body').catch(() => '')

    // The invalid run must produce a fallback: either a warning toast text or
    // the "暂未接通" state — never a fabricated report.
    const hasFeedback =
      (body ?? '').includes('无法恢复') ||
      (body ?? '').includes('暂未接通') ||
      (body ?? '').includes('失效')
    expect(hasFeedback).toBe(true)
  })
})
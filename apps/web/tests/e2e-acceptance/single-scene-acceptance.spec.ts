/** Real HTTP acceptance. Missing environment is BLOCKED, never PASS.
 * D01 consumes a pending/gated seed; D03/D04 require separate completed seeds.
 * No response interception or fabricated result data is used here.
 */
import { test, expect, type Page, type APIRequestContext } from '@playwright/test'
import type { components } from '../../src/api/generated-schema'
import { recordApiTraffic } from '../helpers/api-traffic'

type Results = components['schemas']['RunResultsResponse']
type Run = components['schemas']['RunStatus']
const api = process.env.ACCEPTANCE_API_URL ?? 'http://localhost:8000'
const project = process.env.ACCEPTANCE_PROJECT_ID ?? ''
const pendingRun = process.env.ACCEPTANCE_RUN_ID ?? ''
const completedRun = process.env.ACCEPTANCE_COMPLETED_RUN_ID ?? ''
const failedRun = process.env.ACCEPTANCE_FAILED_RUN_ID ?? ''
const nullRun = process.env.ACCEPTANCE_NULL_VALIDATION_RUN_ID ?? ''
const secondProject = process.env.ACCEPTANCE_SECOND_PROJECT_ID ?? ''
const secondRun = process.env.ACCEPTANCE_SECOND_RUN_ID ?? ''
const reviewRun = process.env.ACCEPTANCE_REVIEW_RUN_ID ?? ''

function requireSeed(...ids: string[]) {
  test.skip(ids.some((id) => !id), 'BLOCKED: required scenario seed IDs were not supplied')
}
function pathIs(url: string, path: string) {
  return decodeURIComponent(new URL(url).pathname) === path
}
async function readRun(request: APIRequestContext, id: string, projectId = project): Promise<Run> {
  const response = await request.get(`${api}/api/runs/${encodeURIComponent(id)}`)
  expect(response.status(), 'Configured seed must exist').toBe(200)
  const run: Run = await response.json()
  expect(run.run_id).toBe(id)
  expect(run.project_id).toBe(projectId)
  return run
}
async function pageResults(page: Page, id: string, action: () => Promise<unknown>): Promise<Results> {
  const pending = page.waitForResponse((response) => response.request().method() === 'GET'
    && pathIs(response.url(), `/api/runs/${id}/results`))
  await action()
  const response = await pending
  expect(response.status()).toBe(200)
  const result: Results = await response.json()
  expect(result.run_status.run_id).toBe(id)
  return result
}
async function openDrawer(page: Page, id: string) {
  await page.getByRole('button', { name: /运行状态$/ }).click()
  await expect(page.locator('.ant-drawer').getByText(id, { exact: true })).toBeVisible()
}
function completedBundle(result: Results, projectId = project) {
  expect(result.run_status.project_id).toBe(projectId)
  expect(result.run_status.status).toBe('COMPLETED')
  expect(result.screenplay?.type).toBe('screenplay')
  expect(result.rolebooks.length).toBeGreaterThan(0) // success seed has dialogue
  expect(result.rolebooks.every((book) => book.type === 'rolebook')).toBe(true)
  expect(result.validation?.type).toBe('validation')
  expect(result.validation?.content).toMatchObject({ passed: true })
}

// Browser requests use the Vite origin; match paths and correlate by Request identity.
const recordings = new WeakMap<Page, ReturnType<typeof recordApiTraffic>>()
test.beforeEach(async ({ page, request }) => {
  recordings.set(page, recordApiTraffic(page))
  if (process.env.ACCEPTANCE_RECORD_VIDEO === '1') {
    // Disclosure overlay only: no API responses or business state are changed.
    await page.addInitScript(() => {
      document.addEventListener('DOMContentLoaded', () => {
        const label = document.createElement('div')
        label.textContent = 'TEST_ONLY · 固定样例 / 测试 Provider · 真实 API 与存储 · 自动验收录像'
        label.style.cssText = 'position:fixed;bottom:0;left:0;right:0;z-index:2147483647;'
          + 'background:#172554;color:#fff;text-align:center;font:14px sans-serif;'
          + 'padding:7px;pointer-events:none;'
        document.body.appendChild(label)
      }, { once: true })
    })
  }
  requireSeed(project)
  let reachable = false
  try { reachable = (await request.get(`${api}/health`, { timeout: 5000 })).ok() } catch { /* BLOCKED */ }
  test.skip(!reachable, 'BLOCKED: C acceptance backend is unreachable or unhealthy')
})
test.afterEach(async ({ page }, info) => {
  await info.attach('http-traffic.json', {
    body: Buffer.from(JSON.stringify(recordings.get(page)?.() ?? [], null, 2)),
    contentType: 'application/json',
  })
})

test('D01 real resume returns 202 and a gated run stays RUNNING', async ({ page, request }) => {
  requireSeed(pendingRun)
  expect(await readRun(request, pendingRun)).toMatchObject({
    phase: 'ADAPT', status: 'PENDING', review_required: false,
  })
  await page.goto(`/projects/${project}/structure?run=${encodeURIComponent(pendingRun)}`)
  const resume = page.getByRole('button', { name: /继续生成$/ })
  await expect(resume).toBeEnabled()
  await resume.click()
  const responsePromise = page.waitForResponse((res) => res.request().method() === 'POST'
    && pathIs(res.url(), `/api/runs/${pendingRun}/resume`))
  await page.getByRole('button', { name: '继续执行', exact: true }).click()
  const response = await responsePromise
  expect(response.status()).toBe(202)
  expect(await response.json()).toMatchObject({ accepted: true, run_status: { status: 'RUNNING' } })
  await expect(page.locator('.ant-drawer').getByText('运行中', { exact: true })).toBeVisible()
  expect((await readRun(request, pendingRun)).status).toBe('RUNNING')
  // Settle this consumed seed before another run publishes into the same project.
  // Concurrent same-project publication is outside this single-run demo acceptance.
  expect((await request.post(`${api}/api/_acceptance/release`)).status()).toBe(200)
  await expect.poll(async () => (await readRun(request, pendingRun)).status, { timeout: 15000 }).toBe('COMPLETED')
})

test('D02 failed run shows its error and no new results', async ({ page, request }) => {
  requireSeed(failedRun)
  const run = await readRun(request, failedRun)
  expect(run.status).toBe('FAILED')
  expect(run.error?.message).toBeTruthy()
  const result = await pageResults(page, failedRun, () =>
    page.goto(`/projects/${project}/screenplay?run=${encodeURIComponent(failedRun)}`))
  expect(result).toMatchObject({ screenplay: null, rolebooks: [], validation: null })
  await openDrawer(page, failedRun)
  await expect(page.locator('.ant-drawer').getByText(run.error!.message, { exact: true })).toBeVisible()
})

test('D03 refresh restores the same completed bundle from HTTP', async ({ page, request }, info) => {
  requireSeed(completedRun)
  expect((await readRun(request, completedRun)).status).toBe('COMPLETED')
  const before = await pageResults(page, completedRun, () =>
    page.goto(`/projects/${project}/screenplay?run=${encodeURIComponent(completedRun)}`))
  completedBundle(before)
  const screenplay = before.screenplay!.content as components['schemas']['CanonicalScreenplay']
  const text = screenplay.scenes[0].blocks[0].text
  await expect(page.getByText(text, { exact: true }).first()).toBeVisible()
  await expect(page.getByText('第三版：修复台词归属', { exact: true })).toHaveCount(0)
  await info.attach('before-refresh', { body: await page.screenshot(), contentType: 'image/png' })
  const after = await pageResults(page, completedRun, () => page.reload())
  completedBundle(after)
  expect(after).toEqual(before)
  await expect(page.getByText(text, { exact: true }).first()).toBeVisible()
  await openDrawer(page, completedRun)
  await expect(page.locator('.ant-drawer').getByText('本轮执行完成', { exact: true })).toBeVisible()
  const report = after.validation!.content as components['schemas']['ValidationReport']
  if (report.issues.length === 0) {
    await expect(page.locator('.ant-drawer').getByText('暂无问题', { exact: true })).toBeVisible()
  } else {
    await expect(page.locator('.ant-drawer').getByText(report.issues[0].message, { exact: true })).toBeVisible()
  }
  await info.attach('after-refresh', { body: await page.screenshot(), contentType: 'image/png' })
  await page.getByRole('button', { name: 'Close', exact: true }).click()
  const roleResult = await pageResults(page, completedRun, () =>
    page.getByRole('menuitem', { name: '角色本' }).click())
  expect(roleResult.rolebooks).toEqual(before.rolebooks)
  await expect(page.getByText(/台词覆盖率 100%/)).toHaveCount(0)
  await expect(page.getByText(/2026-09-0[34]/)).toHaveCount(0)
  const book = before.rolebooks[0].content as components['schemas']['Rolebook']
  await expect(page.getByText(book.scenes[0].core.lines[0].text, { exact: true }).first()).toBeVisible()
})

test('D04 SPA project switch displays only the second run', async ({ page, request }) => {
  requireSeed(completedRun, secondProject, secondRun)
  await readRun(request, completedRun)
  await readRun(request, secondRun, secondProject)
  const first = await pageResults(page, completedRun, () =>
    page.goto(`/projects/${project}/screenplay?run=${encodeURIComponent(completedRun)}`))
  completedBundle(first)
  const second = await pageResults(page, secondRun, () => page.evaluate((url) => {
    history.pushState(null, '', url)
    dispatchEvent(new PopStateEvent('popstate'))
  }, `/projects/${secondProject}/screenplay?run=${encodeURIComponent(secondRun)}`))
  completedBundle(second, secondProject)
  expect(second.screenplay!.artifact_id).not.toBe(first.screenplay!.artifact_id)
  await openDrawer(page, secondRun)
  await expect(page.locator('.ant-drawer').getByText(completedRun, { exact: true })).toHaveCount(0)
})

test('D05 a real null report is shown as not ready', async ({ page, request }) => {
  requireSeed(nullRun)
  await readRun(request, nullRun)
  const result = await pageResults(page, nullRun, async () => {
    await page.goto(`/projects/${project}/structure?run=${encodeURIComponent(nullRun)}`)
    await openDrawer(page, nullRun)
  })
  expect(result.validation).toBeNull()
  await expect(page.locator('.ant-drawer').getByText('校验报告尚未就绪', { exact: true })).toBeVisible()
})

test('D06 invalid run receives 404 and visible feedback', async ({ page, request }) => {
  const id = 'run:acceptance:does-not-exist'
  expect((await request.get(`${api}/api/runs/${encodeURIComponent(id)}`)).status()).toBe(404)
  const responsePromise = page.waitForResponse((res) => pathIs(res.url(), `/api/runs/${id}`))
  await page.goto(`/projects/${project}/structure?run=${encodeURIComponent(id)}`)
  expect((await responsePromise).status()).toBe(404)
  await expect(page.getByText(/无法恢复该运行记录/)).toBeVisible()
  await expect(page).not.toHaveURL(/\?run=/)
})

test('A07 real review blocks resume then publishes a refreshable bundle', async ({ page, request }, info) => {
  requireSeed(reviewRun)
  expect(await readRun(request, reviewRun)).toMatchObject({
    phase: 'REVIEW', status: 'WAITING_REVIEW', review_required: true,
  })
  const resumeUrl = `${api}/api/runs/${encodeURIComponent(reviewRun)}/resume`
  expect((await request.post(resumeUrl)).status()).toBe(409)
  const initial = await request.get(`${api}/api/runs/${encodeURIComponent(reviewRun)}/results`)
  expect(await initial.json()).toMatchObject({ screenplay: null, rolebooks: [], validation: null })
  await page.goto(`/projects/${project}/structure?run=${encodeURIComponent(reviewRun)}`)
  await expect(page.getByRole('button', { name: /继续生成$/ })).toBeDisabled()
  await page.getByRole('tab', { name: /评审 \(D2\)$/ }).click()
  await expect(page.locator('.review-item-card')).toHaveCount(1)
  const acceptPromise = page.waitForResponse((res) => res.request().method() === 'POST'
    && decodeURIComponent(new URL(res.url()).pathname).startsWith(`/api/runs/${reviewRun}/reviews/`))
  await page.getByRole('button', { name: /确认$/ }).click()
  expect((await acceptPromise).status()).toBe(200)
  await expect(page.getByText('所有评审项已处理完毕')).toBeVisible()
  await page.getByRole('button', { name: /继续生成$/ }).click()
  const resumePromise = page.waitForResponse((res) => res.request().method() === 'POST'
    && pathIs(res.url(), `/api/runs/${reviewRun}/resume`))
  await page.getByRole('button', { name: '继续执行', exact: true }).click()
  const resumed = await resumePromise
  expect(resumed.status()).toBe(202)
  expect(await resumed.json()).toMatchObject({ accepted: true, run_status: { status: 'RUNNING' } })
  // D01 proves the held RUNNING UI. Its shared gate may already be open here,
  // so A07 must allow a fast real completion instead of requiring a transient UI.
  // Only the explicitly test-only Provider gate is controlled; API results are never mocked.
  expect((await request.post(`${api}/api/_acceptance/release`)).status()).toBe(200)
  await expect.poll(async () => (await readRun(request, reviewRun)).status, { timeout: 15000 }).toBe('COMPLETED')
  await expect(page.locator('.ant-drawer').getByText('暂无问题', { exact: true })).toBeVisible()
  await expect(page.locator('.ant-modal')).toBeHidden()
  await page.locator('.ant-drawer').getByRole('button', { name: 'Close', exact: true }).click()
  const before = await pageResults(page, reviewRun, () =>
    page.getByRole('menuitem', { name: '完整剧本' }).click())
  completedBundle(before)
  const screenplay = before.screenplay!.content as components['schemas']['CanonicalScreenplay']
  await expect(page.getByText(screenplay.scenes[0].blocks[0].text, { exact: true }).first()).toBeVisible()
  const after = await pageResults(page, reviewRun, () => page.reload())
  expect(after).toEqual(before)
  const books = await pageResults(page, reviewRun, () => page.getByRole('menuitem', { name: '角色本' }).click())
  expect(books.rolebooks).toEqual(before.rolebooks)
  const book = books.rolebooks[0].content as components['schemas']['Rolebook']
  await expect(page.getByText(book.scenes[0].core.lines[0].text, { exact: true }).first()).toBeVisible()
  await info.attach('live-generated-bundle.json', {
    body: Buffer.from(JSON.stringify(before, null, 2)), contentType: 'application/json',
  })
  await info.attach('live-rolebook.png', { body: await page.screenshot(), contentType: 'image/png' })
})

/** Route simulation for UI concurrency only; NOT C/D real-backend acceptance. */
import { test, expect } from '@playwright/test'
import fixture from '../fixtures/runtime.json' with { type: 'json' }
import { recordApiTraffic } from '../helpers/api-traffic'

test('delayed project metadata does not discard a restored deep-link run', async ({ page }) => {
  const run = fixture.accept.run_status
  let release!: () => void
  const metadataGate = new Promise<void>((resolve) => { release = resolve })
  await page.route('**/api/**', async (route) => {
    const path = decodeURIComponent(new URL(route.request().url()).pathname)
    if (!path.startsWith('/api/')) return route.continue()
    const send = (body: unknown) => route.fulfill({ contentType: 'application/json', body: JSON.stringify(body) })
    if (path === '/api/projects') {
      await metadataGate
      return send([{
        id: 'proj_demo', name: 'Delayed metadata project', target_format: 'short_drama',
        status: 'DRAFT', current_version: 1,
      }])
    }
    if (path.endsWith('/structure')) return send({ ...fixture.structure, run_status: run })
    if (path.endsWith('/results')) return send({ run_status: run, screenplay: null, rolebooks: [], validation: null })
    if (path === `/api/runs/${run.run_id}`) return send(run)
    return route.fulfill({ status: 404, body: '{}' })
  })
  try {
    await page.goto(`/projects/proj_demo/structure?run=${encodeURIComponent(run.run_id)}`)
    await page.getByRole('button', { name: /运行状态$/ }).click()
    await expect(page.locator('.ant-drawer').getByText(run.run_id, { exact: true })).toBeVisible()
    release()
    await expect(page.getByText('Delayed metadata project', { exact: false }).first()).toBeVisible()
    await expect(page.locator('.ant-drawer').getByText(run.run_id, { exact: true })).toBeVisible()
    await page.locator('.ant-drawer').getByRole('button', { name: 'Close', exact: true }).click()
    await expect(page.getByRole('button', { name: /继续生成$/ })).toBeEnabled()
    await expect(page.getByText('该功能暂未接通后端', { exact: true })).toHaveCount(0)
  } finally {
    release()
  }
})

for (const entryPage of ['screenplay', 'structure']) {
test(`${entryPage}: cold deep link, refresh and same-project SPA run switch preserve the selected run`, async ({ page }) => {
  const traffic = recordApiTraffic(page)
  const first = 'run:proj_demo:0001'
  const second = 'run:proj_demo:0002'
  await page.route('**/api/**', async (route) => {
    const path = decodeURIComponent(new URL(route.request().url()).pathname)
    if (!path.startsWith('/api/')) return route.continue()
    const send = (body: unknown) => route.fulfill({ contentType: 'application/json', body: JSON.stringify(body) })
    if (path === '/api/projects') return send([{
      id: 'proj_demo', name: 'Synthetic project', target_format: 'short_drama', status: 'DRAFT', current_version: 1,
    }])
    const id = path.includes(second) ? second : first
    const status = { ...fixture.results.run_status, run_id: id, status: 'COMPLETED' }
    if (path.endsWith('/structure')) return send({ ...fixture.structure, run_status: status })
    if (path.endsWith('/results')) return send({ ...fixture.results, run_status: status })
    if (path.endsWith('/spans')) return send(fixture.spans)
    if (path === `/api/runs/${id}`) return send(status)
    return route.fulfill({ status: 404, body: '{}' })
  })
  await page.goto(`/projects/proj_demo/${entryPage}?run=${encodeURIComponent(first)}`)
  if (entryPage === 'screenplay') {
    const item = page.locator('.screenplay-scene-menu .ant-menu-item').first()
    await expect(item).toBeVisible()
    expect(await item.evaluate((element) => {
      const box = element.getBoundingClientRect()
      const labels = [...element.querySelectorAll('.ant-typography')]
      return labels.length === 2 && labels.every((label) => {
        const rect = label.getBoundingClientRect()
        return rect.top >= box.top && rect.bottom <= box.bottom
      })
    })).toBe(true)
  }
  await page.getByRole('button', { name: /运行状态$/ }).click()
  await expect(page.locator('.ant-drawer').getByText(first, { exact: true })).toBeVisible()
  await page.reload()
  await page.getByRole('button', { name: /运行状态$/ }).click()
  await expect(page.locator('.ant-drawer').getByText(first, { exact: true })).toBeVisible()
  await page.evaluate((id) => {
    history.pushState(null, '', `/projects/proj_demo/screenplay?run=${encodeURIComponent(id)}`)
    dispatchEvent(new PopStateEvent('popstate'))
  }, second)
  await expect(page.locator('.ant-drawer').getByText(second, { exact: true })).toBeVisible()
  await expect(page).toHaveURL(new RegExp(encodeURIComponent(second)))
  await page.getByRole('button', { name: 'Close', exact: true }).click()
  await page.getByRole('menuitem', { name: '角色本' }).click()
  await page.getByRole('button', { name: /运行状态$/ }).click()
  await expect(page.locator('.ant-drawer').getByText(second, { exact: true })).toBeVisible()
  // Same-origin proxy requests and repeated URLs must retain separate statuses.
  const firstReads = traffic().filter((entry) => decodeURIComponent(entry.path) === `/api/runs/${first}`)
  expect(firstReads.length).toBeGreaterThanOrEqual(2)
  expect(firstReads.every((entry) => entry.method === 'GET' && entry.status === 200)).toBe(true)
  expect(traffic().every((entry) => entry.path.startsWith('/api/'))).toBe(true)
})
}

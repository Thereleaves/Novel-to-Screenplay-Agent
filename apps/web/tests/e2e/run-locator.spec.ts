/** Route simulation for UI concurrency only; NOT C/D real-backend acceptance. */
import { test, expect } from '@playwright/test'
import fixture from '../fixtures/runtime.json' with { type: 'json' }
import { recordApiTraffic } from '../helpers/api-traffic'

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

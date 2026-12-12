import { test, expect } from '@playwright/test'
import fixture from '../fixtures/runtime.json' with { type: 'json' }

// Browser-routing simulation only. Python separately validates this fixture
// against the actual C models and A validators. No LLM or production scheduler.
test('canonical review -> explicit resume 202 -> null validation remains displayable', async ({ page }) => {
  const snapshot = structuredClone(fixture.structure)
  let run = snapshot.run_status
  let accepted = false
  let resumed = false
  let ready = false
  let resultReads = 0
  const decisions: Array<{ url: string; body: Record<string, unknown> }> = []
  const requests: string[] = []
  await page.route('**/api/**', async (route) => {
    const request = route.request()
    const path = decodeURIComponent(new URL(request.url()).pathname)
    if (!path.startsWith('/api/')) return route.continue()
    requests.push(path)
    const send = (value: unknown, status = 200) => route.fulfill({
      status, contentType: 'application/json', body: JSON.stringify(value),
    })
    if (path === '/api/projects') return send([{
      id: 'proj_demo', name: '合成测试项目', target_format: 'short_drama', status: 'DRAFT', current_version: 1,
    }])
    if (path === '/api/projects/proj_demo/sources') return send({
      document_id: 'doc', source_hash: '0'.repeat(64), span_count: 3, chapter_count: 1,
      char_count: 400, chapters: [],
    })
    if (path === '/api/projects/proj_demo/runs/analyze') return send(run)
    if (path.endsWith('/spans')) return send(fixture.spans)
    if (path.endsWith('/structure')) return send({ ...snapshot, run_status: run })
    if (path.endsWith('/accept')) {
      decisions.push({ url: path, body: request.postDataJSON() })
      accepted = true
      snapshot.structure.dialogues[0].review_status = 'APPROVED'
      snapshot.artifact_id = fixture.accept.structure_artifact_id
      run = fixture.accept.run_status
      return send({ ...fixture.accept, decision_id: decisions[0].body.decision_id })
    }
    if (path.endsWith('/resume')) {
      expect(accepted).toBe(true)
      resumed = true
      run = fixture.resume.run_status
      return send(fixture.resume, 202)
    }
    if (path.endsWith('/results')) {
      resultReads += 1
      return send(ready ? fixture.results : { run_status: run, screenplay: null, rolebooks: [], validation: null })
    }
    if (path === '/api/runs/run:proj_demo:0001') return send(run)
    return send({ detail: { code: 'UNEXPECTED_ENDPOINT', message: path } }, 404)
  })

  await page.goto('/projects/proj_demo/import')
  await page.getByPlaceholder('在此粘贴小说文本…').fill('合成测试文本，不调用真实模型。'.repeat(40))
  await page.getByRole('button', { name: '开始解析' }).click()
  await expect(page).toHaveURL(/\/structure$/)
  await page.getByRole('dialog', { name: /运行状态/ }).getByRole('button', { name: 'Close', exact: true }).click()
  await expect(page.getByRole('button', { name: /继续生成$/ })).toBeDisabled()
  await page.getByRole('tab', { name: /评审 \(D2\)$/ }).click()
  await expect(page.locator('.review-item-card')).toHaveCount(1)
  await page.getByRole('button', { name: /确认$/ }).click()
  await expect(page.getByText('所有评审项已处理完毕')).toBeVisible()
  expect(decisions).toHaveLength(1)
  expect(decisions[0].url).toBe('/api/runs/run:proj_demo:0001/reviews/line:scene:proj_demo:0001:0001/accept')
  expect(decisions[0].body.decision_id).not.toBe('line:scene:proj_demo:0001:0001')
  expect(decisions[0].body.expected_structure_artifact_id).toBe('structure:proj_demo:v1')
  await expect(page.getByText('待确认 (0)', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: /继续生成$/ })).toBeEnabled()
  await page.getByRole('button', { name: /继续生成$/ }).click()
  await page.getByRole('button', { name: '继续执行', exact: true }).click()
  await expect.poll(() => resumed).toBe(true)
  await expect(page.getByText('校验报告尚未就绪')).toBeVisible()
  // Each status transition may trigger one read. Same-object updates must not loop.
  await page.waitForTimeout(300)
  expect(resultReads).toBeLessThan(8)
  await expect(page.locator('.ant-modal')).toBeHidden()
  await page.getByRole('dialog', { name: /运行状态/ }).getByRole('button', { name: 'Close', exact: true }).click()
  ready = true
  await page.getByRole('menuitem', { name: '对照视图' }).click()
  await expect(page).toHaveURL((url) =>
    url.pathname === '/projects/proj_demo/compare' && url.searchParams.get('run') === run.run_id,
  )
  await expect(page.getByRole('main').getByText('校验报告尚未就绪')).toBeVisible()
  await expect(page.getByText('EXT. 巷口 - NIGHT')).toBeVisible()
  expect(requests.some((path) => path.includes('/review/items'))).toBe(false)
})

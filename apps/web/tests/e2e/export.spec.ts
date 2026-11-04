/** Simulated API, actual browser downloads. Real persisted-result check is separate. */
import { test, expect, type Page } from '@playwright/test'
import fs from 'node:fs'
import JSZip from 'jszip'
import fixture from '../fixtures/runtime.json' with { type: 'json' }
import { recordApiTraffic } from '../helpers/api-traffic'

async function serve(page: Page, variant: 'ready' | 'missing' | 'failed' = 'ready') {
  const run = { ...fixture.results.run_status, status: variant === 'failed' ? 'FAILED' : 'COMPLETED',
    result_artifact_id: fixture.results.screenplay.artifact_id }
  await page.route('**/api/**', async (route) => {
    const path = decodeURIComponent(new URL(route.request().url()).pathname)
    if (!path.startsWith('/api/')) return route.continue()
    const send = (body: unknown) => route.fulfill({ contentType: 'application/json', body: JSON.stringify(body) })
    if (path === '/api/projects') return send([{ id: 'proj_demo', name: 'Export check', target_format: 'short_drama', status: 'DRAFT', current_version: 1 }])
    if (path.endsWith('/structure')) return send({ ...fixture.structure, run_status: run })
    if (path.endsWith('/results')) return send({ ...fixture.results, run_status: run,
      validation: variant === 'missing' ? null : { artifact_id: 'validation:proj_demo:v1', type: 'validation', version: 1, schema_version: '0.1',
        content: { passed: true, issues: [{ issue_code: 'SOURCE_ORDER_PARTIAL', severity: 'WARNING', message: '顺序覆盖有限，不是完整语义验收', affected_ids: [], repairable: false }] } } })
    if (path.endsWith('/spans')) return send(fixture.spans)
    if (path === `/api/runs/${run.run_id}`) return send(run)
    return route.fulfill({ status: 404, body: '{}' })
  })
  return run
}

test('screenplay/rolebook entry points download real files without server writes', async ({ page }) => {
  const traffic = recordApiTraffic(page)
  const run = await serve(page)
  await page.goto(`/projects/proj_demo/screenplay?run=${encodeURIComponent(run.run_id)}`)
  await page.getByRole('button', { name: /导出剧本$/ }).click()
  for (const [label, ext] of [['Markdown', 'md'], ['Word（.docx）', 'docx'], ['JSON', 'json']]) {
    await page.locator('label').filter({ has: page.getByRole('radio', { name: label, exact: true }) }).click()
    const [download] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: /下载/ }).click()])
    expect(download.suggestedFilename()).toMatch(new RegExp(`\\.${ext}$`))
    expect(download.suggestedFilename()).not.toMatch(/[:/\\]/)
    const bytes = fs.readFileSync((await download.path())!)
    const content = ext === 'docx'
      ? await (await JSZip.loadAsync(bytes)).file('word/document.xml')!.async('string')
      : bytes.toString('utf8')
    expect(content).toContain('你来了。')
    expect(content).toContain(ext === 'md' ? run.run_id.replaceAll('_', '\\_') : run.run_id)
    expect(content).toContain('顺序覆盖有限')
    if (ext === 'json') {
      const parsed = JSON.parse(content)
      expect(parsed.scenes[0].blocks.map((b: { text: string }) => b.text)).toEqual(fixture.results.screenplay.content.scenes[0].blocks.map((b) => b.text))
      expect(parsed.export_context.validation.passed).toBe(true)
    }
  }
  await page.getByRole('menuitem', { name: '角色本' }).click()
  await page.getByRole('button', { name: /导出角色本$/ }).click()
  await expect(page.getByRole('radio', { name: '角色本', exact: true })).toBeChecked()
  await page.locator('label').filter({ has: page.getByRole('radio', { name: 'JSON', exact: true }) }).click()
  const [bookDownload] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: /下载/ }).click()])
  const book = JSON.parse(fs.readFileSync((await bookDownload.path())!, 'utf8'))
  expect(book.character_name).toBe('苏晚')
  expect(book.character_id).toBe('char:proj_demo:0002')
  expect(book.lines.map((l: { text: string }) => l.text)).toEqual(['你来了。'])
  expect(book.export_context.run.runId).toBe(run.run_id)
  await page.locator('label').filter({
    has: page.getByRole('radio', { name: 'Word（.docx）', exact: true }),
  }).click()
  const [wordDownload] = await Promise.all([
    page.waitForEvent('download'), page.getByRole('button', { name: /下载/ }).click(),
  ])
  expect(wordDownload.suggestedFilename()).toMatch(/\.docx$/)
  const archive = await JSZip.loadAsync(fs.readFileSync((await wordDownload.path())!))
  const xml = await archive.file('word/document.xml')!.async('string')
  for (const text of ['苏晚', '你来了。', run.run_id, 'SOURCE_ORDER_PARTIAL']) {
    expect(xml).toContain(text)
  }
  expect(traffic().filter((r) => r.method !== 'GET')).toEqual([])
})

for (const variant of ['missing', 'failed'] as const) {
  test(`export stays blocked for ${variant} even if stale content exists`, async ({ page }) => {
    const run = await serve(page, variant)
    await page.goto(`/projects/proj_demo/compare?run=${encodeURIComponent(run.run_id)}`)
    await page.getByRole('button', { name: /导出剧本\/角色本$/ }).click()
    await expect(page.getByRole('button', { name: /下载/ })).toBeDisabled()
    await expect(page.getByRole('button', { name: /预览/ })).toBeDisabled()
  })
}

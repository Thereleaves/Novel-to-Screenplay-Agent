// Offline static review-page acceptance. No application server or model provider.
import { chromium, expect } from '@playwright/test'
import { createHash } from 'node:crypto'
import { readFile, mkdir, writeFile, chmod } from 'node:fs/promises'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { resolve } from 'node:path'

const root = fileURLToPath(new URL('../../../', import.meta.url))
const folder = 'data/real_acceptance/fresh-quality-view-20261125'
const trial = 'data/real_acceptance/fresh-quality-20261125'
const files = [
  ...['view.json', 'review.html', 'receipt.json'].map(n => `${folder}/${n}`),
  ...['manifest.json', 'result.json', 'raw-1.json', 'raw-2.json', 'raw-3.json', 'budget.sqlite'].map(n => `${trial}/${n}`),
  'data/real_acceptance/fresh-quality-review-20261125/review.json',
  'data/real_acceptance/fresh-workflow-20261125-relay-fix/chapters.sqlite',
]
const hashes = async () => Object.fromEntries(await Promise.all(files.map(async p =>
  [p, createHash('sha256').update(await readFile(resolve(root, p))).digest('hex')])) )
const before = await hashes()
const view = JSON.parse(await readFile(resolve(root, folder, 'view.json'), 'utf8'))
expect(view.report_sha256).toBe('5e18973075d9977dc4fe7c10c63de339cd829b1e1fc9cc9e84a133a38c2185af')
expect(view.report.decision).toBe('KEEP_ORIGINAL')
const out = resolve(root, `data/real_acceptance/quality-review-browser-${Date.now()}`)
await mkdir(out, { mode: 0o700 })
const browser = await chromium.launch({ headless: true })
const errors = [], external = []
try {
  for (const width of [1280, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 900 } })
    page.on('pageerror', error => errors.push(error.message))
    page.on('request', request => {
      if (/^https?:/.test(request.url())) external.push(request.url())
    })
    await page.goto(pathToFileURL(resolve(root, folder, 'review.html')).href)
    await expect(page.getByRole('heading', { name: '台词评分与复核记录', exact: true })).toBeVisible()
    await expect(page.getByText('保留原稿 · 未接受 · 未发布', { exact: true })).toBeVisible()
    await expect(page.locator('main')).toContainText('CONCLUSION_REASON_CONFLICT')
    await expect(page.locator('main')).toContainText('不适用：本场无台词')
    await expect(page.locator('.scene')).toHaveCount(4)
    await expect(page.locator('.finding')).toHaveCount(3)
    await expect(page.locator('.dialogue')).toHaveCount(15)
    await expect(page.locator('.score')).toHaveText(['5','5','5','5','5','5','4','5','4','5','5','5','5','5','5'])
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
    await page.screenshot({ path: resolve(out, `overview-${width}.png`) })
    await chmod(resolve(out, `overview-${width}.png`), 0o600)
    await page.screenshot({ path: resolve(out, `review-${width}.png`), fullPage: true })
    await chmod(resolve(out, `review-${width}.png`), 0o600)
    await page.close()
  }
  expect(errors).toEqual([])
  expect(external).toEqual([])
  expect(await hashes()).toEqual(before)
  await writeFile(resolve(out, 'receipt.json'), JSON.stringify({
    status: 'STATIC_QUALITY_REVIEW_BROWSER_PASS', model_calls: 0, viewport_widths: [1280, 390],
    page_errors: errors, external_requests: external, evidence_sha256_unchanged: before,
    preserved_agent_findings: 3, scenes: 4, dialogue_lines: 15, no_dialogue_scenes: 1, applied: false, published: false,
    scope: 'Standalone local HTML only; not workbench import or independent semantic/Windows acceptance',
  }, null, 2), { mode: 0o600, flag: 'wx' })
  console.log(JSON.stringify({ status: 'PASS', output: out, model_calls: 0 }))
} finally {
  await browser.close()
}

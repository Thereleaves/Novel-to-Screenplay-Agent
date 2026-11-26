// Offline static review-page acceptance. No application server or model provider.
import { chromium, expect } from '@playwright/test'
import { createHash } from 'node:crypto'
import { readFile, mkdir, writeFile, chmod } from 'node:fs/promises'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { resolve } from 'node:path'

const root = fileURLToPath(new URL('../../../', import.meta.url))
const folder = 'data/real_acceptance/presentation-reference-review-20261125'
const trial = 'data/real_acceptance/presentation-reference-diagnostic-20261125'
const files = [
  ...['scope-review.json', 'review.html', 'receipt.json'].map(n => `${folder}/${n}`),
  ...['manifest.json', 'result.json', 'raw-source.json', 'raw-candidate.json', 'budget.sqlite'].map(n => `${trial}/${n}`),
  'data/real_acceptance/fresh-workflow-20261125-relay-fix/chapters.sqlite',
]
const hashes = async () => Object.fromEntries(await Promise.all(files.map(async p =>
  [p, createHash('sha256').update(await readFile(resolve(root, p))).digest('hex')])) )
const before = await hashes()
const view = JSON.parse(await readFile(resolve(root, folder, 'scope-review.json'), 'utf8'))
expect(view.verified_report_sha256).toBe('a7f9914033d240aeee639bf7ae338044602201b6622b9e68050dfdb2abd22010')
expect(view.report.decision).toBe('KEEP_ORIGINAL')
const out = resolve(root, `data/real_acceptance/reference-review-browser-${Date.now()}`)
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
    await expect(page.getByRole('heading', { name: '同一候选：呈现范围诊断复核', exact: true })).toBeVisible()
    await expect(page.getByText('保留原稿 · 待复核 · 未发布', { exact: true })).toBeVisible()
    await expect(page.locator('main')).toContainText('DIALOGUE_REQUIREMENT_WITHOUT_BOUND_SPEECH_EVENT')
    await expect(page.locator('main')).toContainText('B0010 · ACTION')
    await expect(page.locator('.receipt')).toHaveCount(16)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
    await page.screenshot({ path: resolve(out, `review-${width}.png`), fullPage: true })
    await chmod(resolve(out, `review-${width}.png`), 0o600)
    await page.close()
  }
  expect(errors).toEqual([])
  expect(external).toEqual([])
  expect(await hashes()).toEqual(before)
  await writeFile(resolve(out, 'receipt.json'), JSON.stringify({
    status: 'STATIC_REFERENCE_REVIEW_BROWSER_PASS', model_calls: 0, viewport_widths: [1280, 390],
    page_errors: errors, external_requests: external, evidence_sha256_unchanged: before,
    preserved_source_review_flags: true, full_receipts: 16, applied: false, published: false,
    scope: 'Standalone local HTML only; not workbench import or independent semantic/Windows acceptance',
  }, null, 2), { mode: 0o600, flag: 'wx' })
  console.log(JSON.stringify({ status: 'PASS', output: out, model_calls: 0 }))
} finally {
  await browser.close()
}

// No answers or model calls: validate a static, private inspection bundle.
import assert from 'node:assert/strict'
import { mkdir, readFile, writeFile, chmod } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import path from 'node:path'
import { pathToFileURL } from 'node:url'
import { chromium } from 'playwright'

assert.equal(process.argv.length, 4, 'Expected input bundle and fresh browser output directory')
const directory = path.resolve(process.argv[2])
const output = path.resolve(process.argv[3])
assert.notEqual(directory, output, 'Keep browser evidence separate')
const sourceBytes = await readFile(path.join(directory, 'audit.json'))
const source = JSON.parse(sourceBytes)
assert.equal(source.policy, 'dialogue-change-audit-1')
assert.equal(source.model_calls, 0)
assert.equal(source.semantic_model_validation, 'NOT_RUN')
await mkdir(output, { mode: 0o700 }) // Exclusive, never replace an earlier result.
const browser = await chromium.launch({ headless: true })
const external = [], errors = []
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } })
  page.on('request', req => { if (/^https?:/.test(req.url())) external.push(req.url()) })
  page.on('pageerror', err => errors.push(err.message))
  await page.goto(pathToFileURL(path.join(directory, 'inspection.html')).href)
  assert.equal(await page.locator('script, form, input, select, button, iframe').count(), 0)
  assert.ok((await page.locator('body').textContent()).includes('非盲评包'))
  const sections = page.locator('section')
  assert.equal(await sections.count(), source.cases.length)
  let lines = 0
  for (const [index, item] of source.cases.entries()) {
    const section = sections.nth(index)
    assert.equal(await section.locator('h2').textContent(), item.case_id)
    const versions = section.locator('.versions')
    assert.equal(await versions.count(), item.audit.rows.length)
    for (const [j, row] of item.audit.rows.entries()) {
      const view = versions.nth(j)
      assert.equal(await view.locator('pre').nth(0).textContent(), row.before ?? '')
      assert.equal(await view.locator('pre').nth(1).textContent(), row.after ?? '')
      const additions = row.difference.segments.filter(p => p.kind !== 'equal').map(p => p.after)
      const deletions = row.difference.segments.filter(p => p.kind !== 'equal').map(p => p.before)
      assert.deepEqual(await view.locator('ins').allTextContents(), additions)
      assert.deepEqual(await view.locator('del').allTextContents(), deletions)
      lines++
    }
  }
  const historical = sections.filter({ has: page.getByRole('heading', { name: 'historical_punctuation_anchor', exact: true }) })
  if (await historical.count()) {
    assert.deepEqual((await historical.locator('ins').allTextContents()).filter(Boolean), ['的', '，'])
    assert.equal((await historical.textContent()).split('CONTRADICTED_BY_LITERAL_DIFF').length - 1, 2)
    await historical.getByRole('heading', { name: /0003/ }).scrollIntoViewIfNeeded()
  }
  await page.screenshot({ path: path.join(output, 'desktop.png') })
  await page.setViewportSize({ width: 390, height: 844 })
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1))
  if (await historical.count()) await historical.getByRole('heading', { name: /0003/ }).scrollIntoViewIfNeeded()
  await page.screenshot({ path: path.join(output, 'mobile.png') })
  assert.deepEqual(external, [])
  assert.deepEqual(errors, [])
  const result = { status: 'PASS', cases: source.cases.length, exact_line_pairs: lines,
    insertions_deletions_match_json: true, desktop_and_mobile: true, external_requests: 0,
    javascript_errors: 0, model_calls: 0, human_answers: 0, html_has_no_forms_or_scripts: true,
    source_audit_sha256: createHash('sha256').update(sourceBytes).digest('hex') }
  await writeFile(path.join(output, 'result.json'), JSON.stringify(result, null, 2), { flag: 'wx', mode: 0o600 })
  for (const name of ['desktop.png', 'mobile.png']) await chmod(path.join(output, name), 0o600)
  console.log(JSON.stringify(result))
} finally {
  await browser.close()
}

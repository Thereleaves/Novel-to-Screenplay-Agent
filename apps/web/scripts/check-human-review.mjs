// Offline form acceptance. ALL emitted answers are synthetic tests, never human evidence.
import { chromium } from 'playwright'
import { readFile, mkdir, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { pathToFileURL } from 'node:url'
import assert from 'node:assert/strict'

const directory = path.resolve(process.argv[2])
const output = path.resolve(process.argv[3])
const reviewerCount = Number(process.argv[4] || 2)
const caseCount = Number(process.argv[5] || 4)
assert.ok([2, 3].includes(reviewerCount), 'Expected 2 or 3 reviewer packets')
assert.ok(Number.isInteger(caseCount) && caseCount >= 1 && caseCount <= 20, 'Expected 1–20 cases')
const reviewers = Array.from({ length: reviewerCount }, (_, i) => `reviewer-${i + 1}`)
await mkdir(output, { mode: 0o700 }) // Refuse overwrite of previous acceptance.
const browser = await chromium.launch({ headless: true })
const network = [], errors = []
try {
  const page = await browser.newPage({ acceptDownloads: true })
  page.on('request', req => { if (/^https?:/.test(req.url())) network.push(req.url()) })
  page.on('pageerror', err => errors.push(err.message))
  const downloadJSON = async button => {
    const pending = page.waitForEvent('download')
    await page.getByRole('button', { name: button, exact: true }).click()
    const download = await pending
    return JSON.parse(await readFile(await download.path(), 'utf8'))
  }
  const uploadJSON = async value => page.locator('#import').setInputFiles({
    name: 'synthetic-test.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(value)),
  })
  for (const reviewer of reviewers) {
    await page.goto(pathToFileURL(path.join(directory, reviewer, 'review.html')).href)
    const packet = await page.locator('#packet-data').textContent().then(JSON.parse)
    assert.equal(packet.reviewer, reviewer)
    assert.equal(packet.cases.length, caseCount)
    if (packet.rubric.version === 'dialogue-quality-0.2') {
      const rubricText = await page.locator('#rubric').textContent()
      for (const text of Object.values(packet.rubric.dimension_boundaries)) assert.ok(rubricText.includes(text))
      for (const text of Object.values(packet.rubric.constraint_checks)) assert.ok(rubricText.includes(text))
      assert.ok(rubricText.includes(packet.rubric.reason_contract))
      assert.ok(rubricText.includes(packet.rubric.difference_contract))
    }
    assert.equal(await page.locator('select').evaluateAll(nodes => nodes.every(n => n.value === '')), true)
    assert.equal(await page.locator('#human-confirmed').isChecked(), false)
    await page.screenshot({ path: path.join(output, `${reviewer}-blank.png`) })
    await page.getByRole('button', { name: '下载完整回执', exact: true }).click()
    assert.equal(await page.locator('#review').evaluate(form => form.checkValidity()), false)
    const draft = await downloadJSON('下载草稿')
    assert.equal(draft.cases[0].variants.A.dimensions.naturalness.score, '')
    await page.locator('#reviewer-code').fill('TEST KEEP')
    await uploadJSON({ ...draft, packet_sha256: 'stale' })
    await page.getByRole('status').filter({ hasText: '拒绝导入' }).waitFor()
    assert.equal(await page.locator('#reviewer-code').inputValue(), 'TEST KEEP')
    await uploadJSON({ ...draft, reviewer: reviewer === 'reviewer-1' ? 'reviewer-2' : 'reviewer-1' })
    await page.getByRole('status').filter({ hasText: '拒绝导入' }).waitFor()
    assert.equal(await page.locator('#reviewer-code').inputValue(), 'TEST KEEP')
    await uploadJSON(draft)
    await page.getByRole('status').filter({ hasText: '已恢复' }).waitFor()
    assert.equal(await page.locator('#reviewer-code').inputValue(), '')
    const answer = { protocol: packet.protocol, packet_sha256: packet.packet_sha256,
      reviewer, reviewer_code: `SYNTHETIC-TEST-${reviewer}`, human_confirmed: true, prior_exposure: 'YES',
      cases: packet.cases.map(item => ({ item_id: item.item_id, preference: 'TIE', reason: 'Synthetic test, not human',
        variants: Object.fromEntries(['A', 'B'].map(label => [label, {
          dimensions: Object.fromEntries(Object.keys(packet.rubric.dimensions).map(name => [name, {
            score: item.unassessable_dimensions.includes(name) ? null : 3, reason: 'Synthetic test, not human',
          }])),
          constraints: Object.fromEntries(packet.rubric.hard_constraints.map(name => [name, {
            result: 'UNCERTAIN', reason: 'Synthetic test, not human',
          }])),
          citations: [{ line_id: item.variants[label].lines[0].line_id, quote: item.variants[label].lines[0].text }],
        }])),
      })),
    }
    await uploadJSON(answer)
    await page.getByRole('status').filter({ hasText: '已恢复' }).waitFor()
    const invalid = structuredClone(answer)
    invalid.cases[0].variants.A.dimensions.naturalness.score = true
    await uploadJSON(invalid)
    await page.getByRole('status').filter({ hasText: '拒绝导入' }).waitFor()
    assert.equal(await page.locator('#reviewer-code').inputValue(), answer.reviewer_code)
    const badQuote = structuredClone(answer)
    badQuote.cases[0].variants.A.citations[0].quote = 'not in this line'
    await uploadJSON(badQuote)
    await page.getByRole('status').filter({ hasText: '已恢复' }).waitFor()
    await page.getByRole('button', { name: '下载完整回执', exact: true }).click()
    await page.getByRole('status').filter({ hasText: '引用不是所选台词' }).waitFor()
    await uploadJSON(answer)
    await page.getByRole('status').filter({ hasText: '已恢复' }).waitFor()
    const received = await downloadJSON('下载完整回执')
    assert.deepEqual(received, answer)
    await writeFile(path.join(output, `${reviewer}-SYNTHETIC-TEST.json`), JSON.stringify(received, null, 2), { flag: 'wx' })
    await page.screenshot({ path: path.join(output, `${reviewer}.png`) })
  }
  assert.deepEqual(network, [])
  assert.deepEqual(errors, [])
  const result = { status: 'PASS', scope: 'Offline HTML controls and synthetic response roundtrip only',
    actual_human_responses: 0, cases_per_reviewer: caseCount, reviewers_tested: reviewerCount, external_requests: 0,
    blank_defaults: true, draft_roundtrip: true, stale_import_rejected: true,
    strict_score_import: true, invalid_citation_export_rejected: true, unchanged_after_rejected_import: true,
    wrong_reviewer_import_rejected: true,
    browser_errors: errors, windows_manually_tested: false }
  await writeFile(path.join(output, 'result.json'), JSON.stringify(result, null, 2), { flag: 'wx' })
  console.log(JSON.stringify(result))
} finally { await browser.close() }

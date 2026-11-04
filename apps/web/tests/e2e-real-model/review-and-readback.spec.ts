/** Explicit opt-in paid-model acceptance. No page.route, fake response or seeded output. */
import { test, expect, type Page, type TestInfo } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import type { components } from '../../src/api/generated-schema'
import { recordApiTraffic } from '../helpers/api-traffic'

type Results = components['schemas']['RunResultsResponse']
type Snapshot = components['schemas']['StoryStructure']
const workdir = fs.realpathSync(process.env.REAL_ACCEPTANCE_WORKDIR!)
const identity = JSON.parse(fs.readFileSync(path.join(workdir, 'identity.json'), 'utf8'))
const root = path.resolve(import.meta.dirname, '../../../..')
const samples: Record<string, string> = {
  dark_archive: 'dark_archive_20261103', dark_archive_browser: 'dark_archive_browser_20261103',
  sound_booth: 'sound_booth_20261103',
  archive_courtyard: 'archive_courtyard_20261103',
  tide_ledger: 'tide_ledger_20261104',
  shared_shopkeeper: 'shared_shopkeeper_20261104',
  uncertain_hour: 'uncertain_hour_20261104',
}
if (!samples[identity.sample]) throw new Error('Unregistered review fixture')
const fixture = path.join(root, 'notes/fixtures/original', samples[identity.sample])
const oracle = JSON.parse(fs.readFileSync(fixture + '.expected.json', 'utf8'))
const mode = process.env.REAL_ACCEPTANCE_MODE ?? 'review'
const api = 'http://127.0.0.1:18000'
let runPath = `/api/runs/${identity.run_id}`
let projectPath = `/projects/${identity.project_id}`
let query = `?run=${encodeURIComponent(identity.run_id)}`

function isPath(url: string, target: string) {
  return decodeURIComponent(new URL(url).pathname) === target
}
async function capture(page: Page, info: TestInfo, name: string) {
  const file = info.outputPath(name + '.png')
  await page.screenshot({ path: file, animations: 'disabled' })
  await info.attach(name, { path: file, contentType: 'image/png' })
}
async function readResults(page: Page, action: () => Promise<unknown>): Promise<Results> {
  const response = page.waitForResponse((res) => res.request().method() === 'GET'
    && isPath(res.url(), runPath + '/results'))
  await action()
  const result = await response
  expect(result.status()).toBe(200)
  return result.json()
}

test('fresh UNKNOWN review or read-only recovery uses real HTTP and durable results', async ({ page, request }, info) => {
  test.skip(['archive_courtyard', 'tide_ledger', 'shared_shopkeeper', 'uncertain_hour'].includes(identity.sample), 'Covered by dedicated readback specs')
  const traffic = recordApiTraffic(page)
  const pageErrors: string[] = []
  page.on('pageerror', (error) => pageErrors.push(error.message))
  info.annotations.push({ type: 'scope', description:
    'Real model/API/storage; automated fixed synthetic-author choice, not human review or Windows acceptance' })
  try {
    const health = await request.get(api + '/health')
    expect(health.ok(), 'Dedicated real acceptance server required; never skip').toBe(true)
    if (mode === 'upload') {
      expect(identity.sample).toBe('dark_archive_browser')
      expect(identity.project_id).toBeNull()
      expect(identity.run_id).toBeNull()
      await page.goto('/projects')
      await expect(page.getByText('暂无项目', { exact: true })).toBeVisible()
      await page.getByRole('button', { name: /创建项目$/ }).click()
      await page.getByLabel('项目名称').fill('真实浏览器上传·档案室')
      const [project] = await Promise.all([
        page.waitForResponse((res) => res.request().method() === 'POST'
          && isPath(res.url(), '/api/projects')),
        page.getByRole('dialog', { name: '创建项目' }).getByRole('button', { name: /^创\s*建$/ }).click(),
      ])
      expect(project.status()).toBe(201)
      identity.project_id = (await project.json()).id
      projectPath = `/projects/${identity.project_id}`
      await page.waitForURL('**' + projectPath + '/import')
      await page.locator('input[type=file]').setInputFiles(fixture + '.txt')
      await expect(page.getByPlaceholder('在此粘贴小说文本…')).toHaveValue(fs.readFileSync(fixture + '.txt', 'utf8'))
      await capture(page, info, 'uploaded-file-preview')
      const uploaded = page.waitForResponse((res) => res.request().method() === 'POST'
        && isPath(res.url(), '/api' + projectPath + '/sources'))
      const analyzed = page.waitForResponse((res) => res.request().method() === 'POST'
        && isPath(res.url(), '/api' + projectPath + '/runs/analyze'))
      await page.getByRole('button', { name: /开始解析$/ }).click()
      const source = await uploaded
      expect(source.status()).toBe(200)
      expect((await source.json()).source_hash).toBe(identity.source_sha256)
      const analysis = await analyzed
      expect(analysis.status()).toBe(201)
      identity.run_id = (await analysis.json()).run_id
      runPath = `/api/runs/${identity.run_id}`
      query = `?run=${encodeURIComponent(identity.run_id)}`
      await expect.poll(async () => (await (await request.get(api + runPath)).json()).status,
        { timeout: 90000, intervals: [500, 1000, 2000] }).toBe('WAITING_REVIEW')
      await expect(page).toHaveURL(new RegExp(projectPath + '/structure'))
    }
    const snapshotResponse = await request.get(api + runPath + '/structure')
    expect(snapshotResponse.status()).toBe(200)
    const snapshot = await snapshotResponse.json()
    expect(snapshot.run_status.project_id).toBe(identity.project_id)
    const structure = snapshot.structure as Snapshot
    const choice = oracle.review_assignments[0]
    expect(choice.basis).toBe('SYNTHETIC_AUTHOR_CHOICE_NOT_SOURCE_INFERENCE')
    const unknown = structure.dialogues.find((line) => line.text === choice.text)!
    const target = structure.characters.find((c) => c.canonical_name === choice.to_speaker)!
    expect(target).toBeTruthy()
    expect(unknown).toBeTruthy()

    if (mode !== 'readback') {
      expect(structure.scenes).toHaveLength(oracle.scene_count)
      expect(structure.characters.map((c) => c.canonical_name).sort()).toEqual([...oracle.characters].sort())
      expect(structure.dialogues.map((line) => line.text).sort()).toEqual(
        [...oracle.spoken_lines.map((line: { text: string }) => line.text), ...oracle.unknown_lines].sort())
      expect(snapshot.run_status).toMatchObject({ phase: 'REVIEW', status: 'WAITING_REVIEW' })
      expect(unknown).toMatchObject({ speaker_type: 'UNKNOWN', speaker_id: null, review_status: 'PENDING' })
      const blocked = await request.post(api + runPath + '/resume')
      expect(blocked.status()).toBe(409)
      expect((await blocked.json()).detail.code).toBe('REVIEWS_OUTSTANDING')
      await page.goto(projectPath + '/structure' + query)
      await expect(page.getByRole('button', { name: /继续生成$/ })).toBeDisabled()
      await page.getByRole('tab', { name: /评审 \(D2\)$/ }).click()
      await expect(page.getByText('Mock 模式', { exact: true })).toHaveCount(0)
      const card = page.locator('.review-item-card')
      await expect(card).toHaveCount(1)
      await expect(card.getByRole('button', { name: /确认$/ })).toBeDisabled()
      await expect(card.getByText('未知说话人不能直接确认，请先改派到具体角色')).toBeVisible()
      await capture(page, info, 'waiting-review')
      await card.getByRole('button', { name: /改派说话人$/ }).click()
      // Ant Design's readonly search input is covered by the selected label.
      // Click the visible selector/option, as a mouse user would, without force.
      await card.locator('.ant-select-selector').click()
      await page.locator('.ant-select-item-option').filter({ hasText: choice.to_speaker }).click()
      const receiptResponse = page.waitForResponse((res) => res.request().method() === 'POST'
        && isPath(res.url(), runPath + `/reviews/${unknown.id}/accept`))
      await card.getByRole('button', { name: /确认改派$/ }).click()
      const receipt = await receiptResponse
      expect(receipt.status()).toBe(200)
      await expect(page.getByText('所有评审项已处理完毕')).toBeVisible()
      const after = await (await request.get(api + runPath + '/structure')).json()
      expect(after.run_status).toMatchObject({ phase: 'ADAPT', status: 'PENDING' })
      expect(after.structure.dialogues.find((line: { id: string }) => line.id === unknown.id)).toEqual({
        ...unknown, speaker_type: 'CHARACTER', speaker_id: target.id, review_status: 'APPROVED',
      })
      const beforeResume = await (await request.get(api + runPath + '/results')).json()
      expect(beforeResume).toMatchObject({ screenplay: null, rolebooks: [], validation: null })
      const calls = JSON.parse(fs.readFileSync(path.join(workdir, 'browser-server-calls.json'), 'utf8'))
      expect(calls.provider_instances).toBe(mode === 'upload' ? 1 : 0)
      await page.getByRole('button', { name: /继续生成$/ }).click()
      const resumeResponse = page.waitForResponse((res) => res.request().method() === 'POST'
        && isPath(res.url(), runPath + '/resume'))
      await page.getByRole('button', { name: '继续执行', exact: true }).click()
      expect((await resumeResponse).status()).toBe(202)
      await expect.poll(async () => (await (await request.get(api + runPath)).json()).status,
        { timeout: 90000, intervals: [500, 1000, 2000] }).toBe('COMPLETED')
      await expect(page.locator('.ant-drawer').getByText('本轮执行完成')).toBeVisible({ timeout: 15000 })
      await page.locator('.ant-drawer').getByRole('button', { name: 'Close', exact: true }).click()
    } else {
      expect(snapshot.run_status.status).toBe('COMPLETED')
    }

    const before = await readResults(page, () => page.goto(projectPath + '/screenplay' + query))
    expect(before.run_status).toMatchObject({ run_id: identity.run_id, status: 'COMPLETED' })
    expect(before.screenplay?.type).toBe('screenplay')
    expect(before.rolebooks).toHaveLength(new Set(
      structure.dialogues.filter((line) => line.speaker_id).map((line) => line.speaker_id),
    ).size)
    expect(before.validation?.content).toMatchObject({ passed: true })
    const screenplay = before.screenplay!.content as components['schemas']['CanonicalScreenplay']
    const bound = screenplay.scenes[0].blocks.filter((block) => block.line_id === unknown.id)
    expect(bound).toHaveLength(1)
    expect(bound[0]).toMatchObject({ speaker_id: target.id, text: choice.text, confidence: unknown.confidence })
    await expect(page.getByText(choice.text, { exact: true }).first()).toBeVisible()
    const menuItem = page.locator('.screenplay-scene-menu .ant-menu-item').first()
    await expect(menuItem).toBeVisible()
    expect(await menuItem.evaluate((item) => {
      const box = item.getBoundingClientRect()
      return [...item.querySelectorAll('.ant-typography')].every((label) => {
        const text = label.getBoundingClientRect()
        return text.top >= box.top && text.bottom <= box.bottom
      })
    })).toBe(true)
    const after = await readResults(page, () => page.reload())
    expect(after).toEqual(before)
    await expect(page.getByText(choice.text, { exact: true }).first()).toBeVisible()
    await capture(page, info, 'screenplay-after-refresh')
    // Follow the generated line back to this uploaded file, not just a link count.
    const spansResponse = await request.get(api + `/api/projects/${identity.project_id}/sources/${snapshot.source_id}/spans`)
    expect(spansResponse.status()).toBe(200)
    const spans = ((await spansResponse.json()) as components['schemas']['SourceSpansResponse']).spans
    expect(bound[0].source_span_ids).toEqual(unknown.source_span_ids)
    await page.getByText(choice.text, { exact: true }).first().click()
    for (const id of bound[0].source_span_ids) {
      const span = spans.find((item) => item.id === id)!
      expect(span).toBeTruthy()
      expect(span.normalized_text).toContain(choice.text)
      const evidence = page.locator('.span-highlight').filter({ hasText: id })
      await expect(evidence).toContainText(span.normalized_text)
      await evidence.scrollIntoViewIfNeeded()
    }
    await capture(page, info, 'uploaded-source-evidence')
    // Downloads are local view-model files, not server artifact publication.
    await page.getByRole('button', { name: /导出剧本$/ }).click()
    for (const [label, ext] of [['Markdown', 'md'], ['Word（HTML .doc）', 'doc'], ['JSON', 'json']]) {
      await page.locator('label').filter({ has: page.getByRole('radio', { name: label, exact: true }) }).click()
      const [download] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: /下载/ }).click()])
      expect(download.suggestedFilename()).toMatch(new RegExp(`\\.${ext}$`))
      const saved = info.outputPath(`screenplay-export.${ext}`)
      await download.saveAs(saved)
      const content = fs.readFileSync(saved, 'utf8')
      expect(content).toContain(choice.text)
      expect(content).toContain(ext === 'md' ? identity.run_id.replaceAll('_', '\\_') : identity.run_id)
      expect(content).toContain('canonical artifact')
      if (ext === 'json') {
        const exported = JSON.parse(content)
        expect(exported.scenes[0].blocks.map((b: { text: string }) => b.text))
          .toEqual(screenplay.scenes[0].blocks.map((b) => b.text))
        expect(exported.export_context.validation.passed).toBe(true)
        expect(exported.export_context.validation.issues.map((i: { code: string }) => i.code))
          .toEqual((before.validation!.content as components['schemas']['ValidationReport']).issues.map((i) => i.issue_code))
      }
      await info.attach(`screenplay-export.${ext}`, { path: saved })
    }
    await page.getByRole('button', { name: /收起导出$/ }).click()
    await page.getByRole('button', { name: /运行状态$/ }).click()
    const report = before.validation!.content as components['schemas']['ValidationReport']
    for (const issue of report.issues) {
      await expect(page.locator('.ant-drawer').getByText(issue.message, { exact: true })).toBeVisible()
    }
    await capture(page, info, 'validation')
    await page.locator('.ant-drawer').getByRole('button', { name: 'Close', exact: true }).click()
    const books = await readResults(page, () => page.getByRole('menuitem', { name: '角色本' }).click())
    expect(books.rolebooks).toEqual(before.rolebooks)
    await page.getByRole('button', { name: new RegExp(choice.to_speaker) }).click()
    await expect(page.getByText(choice.text, { exact: true }).first()).toBeVisible()
    await capture(page, info, 'assigned-rolebook')
    await page.getByRole('button', { name: /导出角色本$/ }).click()
    await expect(page.getByRole('radio', { name: '角色本', exact: true })).toBeChecked()
    await page.locator('label').filter({ has: page.getByRole('radio', { name: 'JSON', exact: true }) }).click()
    const [bookDownload] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: /下载/ }).click()])
    const savedBook = info.outputPath('assigned-rolebook-export.json')
    await bookDownload.saveAs(savedBook)
    const exportedBook = JSON.parse(fs.readFileSync(savedBook, 'utf8'))
    expect(exportedBook.character_id).toBe(target.id)
    expect(exportedBook.character_name).toBe(choice.to_speaker)
    expect(exportedBook.lines.find((line: { line_id: string }) => line.line_id === unknown.id)?.text).toBe(choice.text)
    expect(exportedBook.export_context.run.runId).toBe(identity.run_id)
    await info.attach('assigned-rolebook-export.json', { path: savedBook })
    await capture(page, info, 'rolebook-export-panel')
    const other = structure.characters.find((character) => character.id !== target.id)!
    await page.getByRole('button', { name: new RegExp(other.canonical_name) }).click()
    await expect(page.getByRole('radio', { name: '角色本', exact: true })).toBeChecked()
    await page.locator('label').filter({ has: page.getByRole('radio', { name: 'JSON', exact: true }) }).click()
    const [otherDownload] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: /下载/ }).click()])
    const otherPath = info.outputPath('other-rolebook-export.json')
    await otherDownload.saveAs(otherPath)
    const otherBook = JSON.parse(fs.readFileSync(otherPath, 'utf8'))
    expect(otherBook.character_id).toBe(other.id)
    expect(otherBook.character_name).toBe(other.canonical_name)
    expect(otherBook.lines.some((line: { line_id: string }) => line.line_id === unknown.id)).toBe(false)
    await info.attach('other-rolebook-export.json', { path: otherPath })
    const refreshedBooks = await readResults(page, () => page.reload())
    expect(refreshedBooks).toEqual(before)
    await page.getByRole('button', { name: new RegExp(choice.to_speaker) }).click()
    await expect(page.getByText(choice.text, { exact: true }).first()).toBeVisible()
    expect(pageErrors).toEqual([])
    if (mode === 'readback') expect(traffic().filter((entry) => entry.method !== 'GET')).toEqual([])
    fs.writeFileSync(path.join(process.env.REAL_ACCEPTANCE_EVIDENCE_DIR!, 'results.json'), JSON.stringify(before, null, 2) + '\n', { flag: 'wx' })
  } finally {
    await info.attach('http-traffic.json', { body: Buffer.from(JSON.stringify(traffic(), null, 2)), contentType: 'application/json' })
    await info.attach('page-errors.json', { body: Buffer.from(JSON.stringify(pageErrors)), contentType: 'application/json' })
  }
})

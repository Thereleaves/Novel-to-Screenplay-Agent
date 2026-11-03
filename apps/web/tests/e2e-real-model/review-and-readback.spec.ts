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
const oracle = JSON.parse(fs.readFileSync(path.join(root,
  'notes/fixtures/original/dark_archive_20261103.expected.json'), 'utf8'))
const mode = process.env.REAL_ACCEPTANCE_MODE ?? 'review'
const api = 'http://127.0.0.1:18000'
const runPath = `/api/runs/${identity.run_id}`
const projectPath = `/projects/${identity.project_id}`
const query = `?run=${encodeURIComponent(identity.run_id)}`

function isPath(url: string, target: string) {
  return decodeURIComponent(new URL(url).pathname) === target
}
async function capture(page: Page, info: TestInfo, name: string) {
  const file = info.outputPath(name + '.png')
  await page.screenshot({ path: file, fullPage: true, animations: 'disabled' })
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
  const traffic = recordApiTraffic(page)
  const pageErrors: string[] = []
  page.on('pageerror', (error) => pageErrors.push(error.message))
  info.annotations.push({ type: 'scope', description:
    'Real model/API/storage; automated fixed synthetic-author choice, not human review or Windows acceptance' })
  try {
    const health = await request.get(api + '/health')
    expect(health.ok(), 'Dedicated real acceptance server required; never skip').toBe(true)
    const snapshotResponse = await request.get(api + runPath + '/structure')
    expect(snapshotResponse.status()).toBe(200)
    const snapshot = await snapshotResponse.json()
    expect(snapshot.run_status.project_id).toBe(identity.project_id)
    expect(identity.sample).toBe('dark_archive')
    const structure = snapshot.structure as Snapshot
    const choice = oracle.review_assignments[0]
    expect(choice.basis).toBe('SYNTHETIC_AUTHOR_CHOICE_NOT_SOURCE_INFERENCE')
    const unknown = structure.dialogues.find((line) => line.text === choice.text)!
    const target = structure.characters.find((c) => c.canonical_name === choice.to_speaker)!
    expect(target).toBeTruthy()
    expect(unknown).toBeTruthy()

    if (mode === 'review') {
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
      expect(calls.provider_instances).toBe(0)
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
    expect(before.rolebooks).toHaveLength(3)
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

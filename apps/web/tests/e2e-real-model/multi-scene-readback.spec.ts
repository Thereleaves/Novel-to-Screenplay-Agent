/** Read-only UI acceptance of persisted real-model two/four-scene output. */
import { test, expect } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import type { components } from '../../src/api/generated-schema'
import { recordApiTraffic } from '../helpers/api-traffic'

const workdir = fs.realpathSync(process.env.REAL_ACCEPTANCE_WORKDIR!)
const identity = JSON.parse(fs.readFileSync(path.join(workdir, 'identity.json'), 'utf8'))
type Results = components['schemas']['RunResultsResponse']

test('multi-scene real output survives selection, refresh and complete exports', async ({ page, request }, info) => {
  test.skip(!['archive_courtyard', 'tide_ledger'].includes(identity.sample), 'Requires frozen multi-scene fixture')
  const count = identity.sample === 'tide_ledger' ? 4 : 2
  const characterName = identity.sample === 'tide_ledger' ? '沈禾' : '林澈'
  expect(process.env.REAL_ACCEPTANCE_MODE).toBe('readback')
  const traffic = recordApiTraffic(page)
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  const api = 'http://127.0.0.1:18000'
  const runPath = `/api/runs/${identity.run_id}`
  const base = `/projects/${identity.project_id}`
  const query = `?run=${encodeURIComponent(identity.run_id)}`
  const saved = JSON.parse(fs.readFileSync(path.join(workdir, 'resume-results.json'), 'utf8')) as Results
  try {
    const response = await request.get(api + runPath + '/results')
    expect(response.status()).toBe(200)
    expect(await response.json()).toEqual(saved)
    const screenplay = saved.screenplay!.content as components['schemas']['CanonicalScreenplay']
    const report = saved.validation!.content as components['schemas']['ValidationReport']
    expect(screenplay.scenes).toHaveLength(count)
    expect(saved.rolebooks).toHaveLength(2)
    expect(report.passed).toBe(true)
    const snapshot = await (await request.get(api + runPath + '/structure')).json()
    await page.goto('/projects')
    await expect(page.getByText('从原文到剧本，每一步都有依据')).toBeVisible()
    const listing = await (await request.get(api + '/api/projects')).json()
    const project = listing.find((item: { id: string }) => item.id === identity.project_id)
    expect(project.status).toBe('SCREENPLAY_READY')
    expect(project.latest_run_id).toBe(identity.run_id)
    const card = page.locator('.ant-card').filter({ has: page.getByText(project.name, { exact: true }) })
    await expect(card.getByText('剧本就绪', { exact: true })).toBeVisible()
    await card.click()
    await expect(page).toHaveURL(new RegExp(`/screenplay\\?run=${encodeURIComponent(identity.run_id)}`))
    await expect(page.locator('.screenplay-scene-menu .ant-menu-item')).toHaveCount(count)
    // Fresh document discards Zustand state: no saved run URL is supplied.
    await page.goto('/projects')
    await page.locator('.ant-card').filter({ has: page.getByText(project.name, { exact: true }) }).click()
    await expect(page.locator('.screenplay-scene-menu .ant-menu-item')).toHaveCount(count)
    await page.getByRole('menuitem', { name: '项目首页' }).click()
    await expect(page).toHaveURL(/\/projects$/)
    await page.getByRole('button', { name: /展示指南/ }).click()
    await expect(page.getByRole('dialog', { name: '课程项目展示指南' })).toBeVisible()
    await expect(page.getByText(/连接真实后端也不等于正在调用真实模型/)).toBeVisible()
    await page.getByRole('dialog').screenshot({ path: info.outputPath('presentation-guide.png'), animations: 'disabled' })
    await page.getByRole('button', { name: '知道了' }).click()
    await page.goto(base + '/import' + query)
    await page.getByRole('button', { name: '填入双场样例' }).click()
    await expect(page.getByPlaceholder('在此粘贴小说文本…')).toHaveValue(/当晚，林澈和苏晚在庭院见面/)
    await page.goto(base + '/screenplay' + query)
    await expect(page.getByRole('button', { name: /局部重写/ })).toHaveCount(0)
    const menus = page.locator('.screenplay-scene-menu .ant-menu-item')
    await expect(menus).toHaveCount(count)
    for (let i = 0; i < count; i++) {
      await menus.nth(i).click()
      for (const block of screenplay.scenes[i].blocks) {
        await expect(page.getByText(block.text, { exact: true }).first()).toBeVisible()
      }
      const screenshot = info.outputPath(`scene-${i + 1}.png`)
      await page.screenshot({ path: screenshot, fullPage: true })
      await info.attach(`scene-${i + 1}`, { path: screenshot, contentType: 'image/png' })
    }
    await page.reload()
    await expect(menus).toHaveCount(count)
    await menus.nth(count - 1).click()
    await expect(page.getByText(identity.sample === 'tide_ledger'
      ? '接收人没来，先不要填写接收签名。' : '先等通知，还是不要拆。', { exact: true }).first()).toBeVisible()
    await page.getByRole('button', { name: /导出剧本$/ }).click()
    await page.locator('label').filter({ has: page.getByRole('radio', { name: 'JSON', exact: true }) }).click()
    const [download] = await Promise.all([
      page.waitForEvent('download'), page.getByRole('button', { name: /下载/ }).click(),
    ])
    const exportPath = info.outputPath('multi-scene-screenplay.json')
    await download.saveAs(exportPath)
    const exported = JSON.parse(fs.readFileSync(exportPath, 'utf8'))
    expect(exported.scenes.map((s: { blocks: { text: string }[] }) => s.blocks.map((b) => b.text)))
      .toEqual(screenplay.scenes.map((s) => s.blocks.map((b) => b.text)))
    expect(exported.export_context.validation.issues.map((i: { code: string }) => i.code))
      .toEqual(report.issues.map((i) => i.issue_code))
    await info.attach('multi-scene-export', { path: exportPath })
    await page.getByRole('menuitem', { name: '角色本' }).click()
    for (const artifact of saved.rolebooks) {
      const book = artifact.content as components['schemas']['Rolebook']
      expect(book.scenes.map((s) => s.core.scene_order)).toEqual(Array.from({ length: count }, (_, i) => i))
      const name = snapshot.structure.characters.find((c: { id: string }) => c.id === book.character_id).canonical_name
      await page.getByRole('button', { name: new RegExp(name) }).click()
      for (const scene of book.scenes) {
        for (const line of scene.core.lines) {
          await expect(page.getByText(line.text, { exact: true }).first()).toBeVisible()
        }
      }
    }
    await page.reload()
    await expect(page.getByRole('button', { name: new RegExp(characterName) })).toBeVisible()
    expect(await (await request.get(api + runPath + '/results')).json()).toEqual(saved)
    expect(errors).toEqual([])
    expect(traffic().filter((entry) => entry.method !== 'GET')).toEqual([])
  } finally {
    await info.attach('http-traffic.json', { body: Buffer.from(JSON.stringify(traffic(), null, 2)), contentType: 'application/json' })
    await info.attach('page-errors.json', { body: Buffer.from(JSON.stringify(errors)), contentType: 'application/json' })
  }
})

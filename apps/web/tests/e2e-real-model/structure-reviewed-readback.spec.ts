/** Real saved outputs only. No API writes, mock routes, or new model calls. */
import { test, expect } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import JSZip from 'jszip'
import type { components } from '../../src/api/generated-schema'
import { recordApiTraffic } from '../helpers/api-traffic'

const directory = fs.realpathSync(process.env.REAL_ACCEPTANCE_WORKDIR!)
const identity = JSON.parse(fs.readFileSync(path.join(directory, 'identity.json'), 'utf8'))

test('structure-reviewed real output survives homepage reentry and Word export', async ({ page, request }, info) => {
  test.skip(identity.sample !== 'shared_shopkeeper', 'Requires the real alias-conflict fixture')
  expect(process.env.REAL_ACCEPTANCE_MODE).toBe('readback')
  const traffic = recordApiTraffic(page)
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  const base = 'http://127.0.0.1:18000'
  const url = `/api/runs/${identity.run_id}`
  const saved = JSON.parse(fs.readFileSync(path.join(directory, 'resume-results.json'), 'utf8')) as components['schemas']['RunResultsResponse']
  expect(saved.run_status.status).toBe('COMPLETED')
  expect(saved.rolebooks).toHaveLength(2)
  const snapshot = await (await request.get(base + url + '/structure')).json()
  const owner = snapshot.structure.characters.find((c: { canonical_name: string }) => c.canonical_name === '林澈')
  const other = snapshot.structure.characters.find((c: { canonical_name: string }) => c.canonical_name === '苏晚')
  expect(owner.aliases).toContain('掌柜')
  expect(other.aliases).not.toContain('掌柜')
  try {
    const projects = await (await request.get(base + '/api/projects')).json()
    const project = projects.find((p: { id: string }) => p.id === identity.project_id)
    expect(project.latest_run_id).toBe(identity.run_id)
    expect(project.status).toBe('SCREENPLAY_READY')
    await page.goto('/projects')
    await page.locator('.ant-card').filter({ has: page.getByText(project.name, { exact: true }) }).click()
    await expect(page).toHaveURL(new RegExp(`/screenplay\\?run=${encodeURIComponent(identity.run_id)}`))
    for (const text of ['先把账册收好。', '我记住了。']) {
      await expect(page.getByText(text, { exact: true }).first()).toBeVisible()
    }
    await page.reload()
    await expect(page.getByText('先把账册收好。', { exact: true }).first()).toBeVisible()
    await page.screenshot({ path: info.outputPath('alias-result.png'), fullPage: true })
    await page.getByRole('button', { name: /导出剧本$/ }).click()
    await page.getByText('Word（.docx）', { exact: true }).click()
    const downloading = page.waitForEvent('download')
    await page.getByRole('button', { name: /下载/ }).click()
    const download = await downloading
    const exportPath = info.outputPath('alias-screenplay.docx')
    await download.saveAs(exportPath)
    const archive = await JSZip.loadAsync(fs.readFileSync(exportPath))
    const xml = await archive.file('word/document.xml')!.async('string')
    expect(xml).toContain('先把账册收好。')
    expect(xml).toContain(identity.run_id)
    await page.getByRole('menuitem', { name: '角色本' }).click()
    for (const [name, text] of [['林澈', '先把账册收好。'], ['苏晚', '我记住了。']]) {
      await page.getByRole('button', { name: new RegExp(name) }).click()
      await expect(page.getByText(text, { exact: true }).first()).toBeVisible()
    }
    expect(await (await request.get(base + url + '/results')).json()).toEqual(saved)
    expect(traffic().filter(item => item.method !== 'GET')).toEqual([])
    expect(errors).toEqual([])
  } finally {
    await info.attach('http-traffic.json', { body: Buffer.from(JSON.stringify(traffic())), contentType: 'application/json' })
    await info.attach('page-errors.json', { body: Buffer.from(JSON.stringify(errors)), contentType: 'application/json' })
  }
})

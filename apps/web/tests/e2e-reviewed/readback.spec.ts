import { expect, test } from '@playwright/test'
import { readFileSync } from 'node:fs'
import path from 'node:path'
import { createHash } from 'node:crypto'
import JSZip from 'jszip'

test('real frozen continuation: HTTP reading, all scenes/roles and actual downloads', async ({ page }, testInfo) => {
  const root = path.resolve(process.cwd(), '../..')
  const report = JSON.parse(readFileSync(process.env.REVIEWED_CANDIDATE_REPORT!, 'utf8'))
  const directory = path.join(root, report.evidence_directory)
  const verifyHashes = () => {
    for (const [name, expected] of Object.entries(report.frozen_sha256)) {
      expect(createHash('sha256').update(readFileSync(path.join(directory, name))).digest('hex')).toBe(expected)
    }
  }
  verifyHashes()
  const result = JSON.parse(readFileSync(path.join(directory, 'result.json'), 'utf8'))
  const inputs = JSON.parse(readFileSync(path.join(directory, 'inputs.json'), 'utf8'))
  const requests: string[] = []
  page.on('request', r => { if (r.url().includes('/experimental/chapters/')) requests.push(r.method()) })
  await page.goto('/chapter-generation')
  await page.getByLabel('访问令牌').fill(process.env.CHAPTER_EXPERIMENT_TOKEN!)
  await page.getByRole('button', { name: '读取生成候选' }).click()
  const article = page.locator('article')
  await expect(article).toContainText('沿用原运行 ID')
  await expect(article).toContainText('REVIEW_REQUIRED')
  for (const scene of result.candidate.screenplay.scenes) for (const block of scene.blocks) {
    await expect(article).toContainText(block.text)
  }
  async function download(name: string) {
    const pending = page.waitForEvent('download')
    await page.getByRole('button', { name }).click()
    const saved = await pending
    const content = readFileSync((await saved.path())!)
    await testInfo.attach(saved.suggestedFilename(), { body: content })
    return content
  }
  const json = JSON.parse((await download('下载完整候选 JSON')).toString())
  expect(json.candidate).toEqual(result.candidate)
  expect(json.run_id).toBe(inputs.state.run_id)
  expect(json.continuation_source.reviews).toHaveLength(5)
  expect(json.published).toBe(false)
  for (const book of [null, ...result.candidate.rolebooks]) {
    await page.getByLabel('阅读范围').selectOption(book?.character_id ?? '')
    const zip = await JSZip.loadAsync(await download('下载候选 Word'))
    const xml = await zip.file('word/document.xml')!.async('string')
    expect(xml).toContain('REVIEW_REQUIRED')
    expect(xml).toContain('未正式发布')
    if (!book) for (const scene of result.candidate.screenplay.scenes) for (const block of scene.blocks) {
      expect(xml).toContain(block.text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;'))
    }
    if (book) for (const scene of book.scenes) for (const line of scene.core.lines) {
      await expect(article).toContainText(line.text)
      expect(xml).toContain(line.text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;'))
    }
  }
  expect(requests).toEqual(['GET'])
  await page.reload()
  await expect(page.getByLabel('访问令牌')).toHaveValue('')
  await expect(page.locator('article')).toHaveCount(0)
  verifyHashes()
})

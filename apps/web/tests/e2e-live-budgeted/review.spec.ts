import { expect, test } from '@playwright/test'
import fs from 'node:fs/promises'
import JSZip from 'jszip'

test('frozen real analysis -> explicit browser beat review -> live generation -> export', async ({ page, request }) => {
  const health = await (await request.get('http://127.0.0.1:8001/health')).json()
  const headers = { 'X-Chapter-Token': process.env.CHAPTER_EXPERIMENT_TOKEN! }
  const url = `http://127.0.0.1:8001/experimental/chapters/${health.project_id}/${health.run_id}?source_sha256=${health.source_sha256}`
  await page.goto('/chapter-experiment')
  async function connect() {
    await page.getByLabel('项目 ID').fill(health.project_id)
    await page.getByLabel('运行 ID').fill(health.run_id)
    await page.getByLabel('原文 SHA256').fill(health.source_sha256)
    await page.getByLabel('访问令牌').fill(headers['X-Chapter-Token'])
    await page.getByRole('button', { name: '读取操作状态' }).click()
  }
  await connect()
  const d = health.decision
  await page.getByLabel('要点所属场景').selectOption(d.scene_id)
  await page.getByLabel('待修正要点').selectOption(String(d.beat_index))
  await page.getByLabel('替换原文段落').selectOption(d.span_id)
  await page.getByLabel('要点复核理由').fill(d.reason)
  await page.getByLabel('我已核对原文，确认替换此要点').check()
  await page.getByRole('button', { name: '保存要点复核（不调用模型）' }).click()
  await expect(page.getByText('本次操作已保存；未自动推进下一步。')).toBeVisible()
  const reviewed = await (await request.get(url, { headers })).json()
  expect(reviewed.snapshot.accepted_structure).toEqual(health.expected_structure)
  expect(reviewed.snapshot.scene_beat_reviews).toHaveLength(1)
  expect((await (await request.get('http://127.0.0.1:8001/health')).json()).budget).toEqual(health.budget)
  await page.reload(); await connect()
  await page.getByLabel('我同意本次模型分析可能产生费用').check()
  const response = page.waitForResponse(r => r.url().includes('/commands') && r.request().method() === 'POST', { timeout: 850000 })
  await page.getByRole('button', { name: '生成全部场景候选（短剧）' }).click()
  const generated = await (await response).json()
  expect(generated.status).toBe('SUCCEEDED')
  expect(generated.snapshot.error).toBeNull()
  await expect(page.getByText('候选已生成并保存；未正式发布。')).toBeVisible()
  const saved = await (await request.get(url, { headers })).json()
  expect(generated.snapshot.publication_allowed).toBe(false)
  const event = page.waitForEvent('download')
  await page.getByRole('button', { name: '下载完整候选 JSON' }).click()
  const download = await event
  const file = await download.path()
  expect(file).not.toBeNull()
  const exported = JSON.parse(await fs.readFile(file!, 'utf8'))
  expect(exported.candidate).toEqual(saved.generation_result.candidate)
  expect(exported.published).toBe(false)
  expect(exported.candidate.screenplay.scenes).toHaveLength(5)
  expect(exported.candidate.rolebooks).toHaveLength(3)
  for (const book of [null, ...exported.candidate.rolebooks]) {
    await page.getByLabel('阅读范围').selectOption(book?.character_id ?? '')
    const pending = page.waitForEvent('download')
    await page.getByRole('button', { name: '下载候选 Word' }).click()
    const word = await pending
    const zip = await JSZip.loadAsync(await fs.readFile((await word.path())!))
    const xml = await zip.file('word/document.xml')!.async('string')
    expect(xml).toContain('未正式发布')
    const texts: string[] = book
      ? book.scenes.flatMap((s: { core: { lines: { text: string }[] } }) => s.core.lines.map(l => l.text))
      : exported.candidate.screenplay.scenes.flatMap((s: { blocks: { text: string }[] }) => s.blocks.map(b => b.text))
    for (const text of texts) expect(xml).toContain(text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;'))
  }
  await page.reload(); await connect()
  await expect(page.getByText('候选已生成并保存；未正式发布。')).toBeVisible()
  const final = await (await request.get(url, { headers })).json()
  expect(final.snapshot).toEqual(generated.snapshot)
  const budget = (await (await request.get('http://127.0.0.1:8001/health')).json()).budget
  expect(budget.new_attempts).toBeGreaterThan(148)
  expect(budget.new_attempts).toBeLessThanOrEqual(156)
  expect(budget.accounted_cny).toBeLessThanOrEqual(10)
})

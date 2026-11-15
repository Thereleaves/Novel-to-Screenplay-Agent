import { expect, test } from '@playwright/test'
import JSZip from 'jszip'
import { readFile } from 'node:fs/promises'

test('synthetic human declaration: explicit confirm, immutable original, fresh rolebook, Word/JSON and reload', async ({ page, request }) => {
  const health = await (await request.get('http://127.0.0.1:8001/health')).json()
  const b = health.proposal_fixture, token = 'test-only-chapter-browser-token-not-production'
  const base = `http://127.0.0.1:8001/experimental/chapters/${b.project_id}/${b.run_id}`
  const query = `?source_sha256=${b.source_sha256}`, headers = { 'X-Chapter-Token': token }
  const original = await (await request.get(base + query, { headers })).json()
  const proposal = await (await request.get(base + '/proposal' + query, { headers })).json()
  async function connect() {
    await page.getByLabel('项目 ID').fill(b.project_id); await page.getByLabel('运行 ID').fill(b.run_id)
    await page.getByLabel('原文 SHA256').fill(b.source_sha256); await page.getByLabel('访问令牌').fill(token)
    await page.getByRole('button', { name: '读取操作状态' }).click()
    await page.getByRole('button', { name: '读取已保存提案' }).click()
    await page.getByRole('button', { name: '读取复核记录' }).click()
  }
  await page.goto('/chapter-experiment'); await connect()
  const panel = page.getByRole('region', { name: '人工提案决定' })
  const confirm = panel.getByRole('button', { name: '确认并生成独立候选版本' })
  await expect(confirm).toBeDisabled()
  await panel.getByLabel('复核者姓名').fill('SYNTHETIC BROWSER TEST — not a human reviewer')
  await panel.getByLabel('决定说明').fill('仅用于工程验收，不是真人内容签收')
  for (const checkbox of await panel.getByRole('checkbox').all()) await checkbox.check()
  await expect(confirm).toBeDisabled()
  for (const note of await panel.getByLabel('该项复核依据').all()) await note.fill('Synthetic test resolution; no content approval claim')
  await expect(confirm).toBeEnabled(); await confirm.click()
  await expect(panel.getByRole('status')).toContainText('已保存独立候选版本')
  const context = await (await request.get(base + '/proposal/review-context' + query, { headers })).json()
  const receipt = context.existing
  expect(receipt.published).toBe(false); expect(receipt.model_calls).toBe(0)
  expect(receipt.human_identity_verified).toBe(false)
  const edit = proposal.proposal.edits[0]
  const reading = panel.getByRole('region', { name: '候选阅读与导出' })
  const downloadJson = page.waitForEvent('download')
  await reading.getByRole('button', { name: '下载完整候选 JSON' }).click()
  const jsonDownload = await downloadJson
  const exported = JSON.parse(await readFile((await jsonDownload.path())!, 'utf8'))
  expect(exported.candidate).toEqual(receipt.candidate)
  expect(exported.reviewed_version.version_id).toBe(receipt.version_id)
  const role = receipt.candidate.rolebooks.find((book: { scenes: { core: { lines: { line_id: string }[] } }[] }) =>
    book.scenes.some(scene => scene.core.lines.some(line => line.line_id === edit.line_id)))
  await reading.getByLabel('阅读范围').selectOption(role.character_id)
  const downloadWord = page.waitForEvent('download')
  await reading.getByRole('button', { name: '下载候选 Word' }).click()
  const word = await downloadWord
  const zip = await JSZip.loadAsync(await readFile((await word.path())!))
  const xml = await zip.file('word/document.xml')!.async('string')
  expect(xml).toContain(edit.after); expect(xml).toContain(receipt.version_id)
  expect(xml).toContain('未做身份认证')
  expect(await (await request.get(base + query, { headers })).json()).toEqual(original)
  expect((await (await request.get('http://127.0.0.1:8001/health')).json()).calls).toEqual(health.calls)
  await page.reload(); await expect(page.getByLabel('访问令牌')).toHaveValue('')
  await connect()
  await expect(panel.getByRole('status')).toContainText('已保存独立候选版本')
  await expect(panel.getByRole('button', { name: '确认并生成独立候选版本' })).toHaveCount(0)
})

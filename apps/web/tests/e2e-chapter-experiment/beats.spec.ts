import { expect, test } from '@playwright/test'

test('source-bound beat review persists and explicitly continues to generation and export', async ({ page, request }) => {
  const health = await (await request.get('http://127.0.0.1:8001/health')).json()
  const b = health.beat_fixture, headers = { 'X-Chapter-Token': 'test-only-chapter-browser-token-not-production' }
  const base = `http://127.0.0.1:8001/experimental/chapters/${b.project_id}/${b.run_id}`
  const url = `${base}?source_sha256=${b.source_sha256}`
  const before = await (await request.get(url, { headers })).json()
  await page.goto('/chapter-experiment')
  async function connect() {
    await page.getByLabel('项目 ID').fill(b.project_id)
    await page.getByLabel('运行 ID').fill(b.run_id)
    await page.getByLabel('原文 SHA256').fill(b.source_sha256)
    await page.getByLabel('访问令牌').fill(headers['X-Chapter-Token'])
    await page.getByRole('button', { name: '读取操作状态' }).click()
  }
  await connect()
  await page.getByLabel('要点所属场景').selectOption('scene:book:0001')
  await page.getByLabel('待修正要点').selectOption('0')
  await expect(page.getByLabel('替换原文段落').locator('option[value="src:book:1:1"]')).toHaveCount(0)
  await page.getByLabel('替换原文段落').selectOption('src:book:0:0')
  await page.getByLabel('要点复核理由').fill('合成验收：仅替换为本场景原文')
  await expect(page.getByRole('button', { name: '保存要点复核（不调用模型）' })).toBeDisabled()
  await page.getByLabel('我已核对原文，确认替换此要点').check()
  await page.getByRole('button', { name: '保存要点复核（不调用模型）' }).click()
  await expect(page.getByText('本次操作已保存；未自动推进下一步。')).toBeVisible()
  const after = await (await request.get(url, { headers })).json()
  expect(after.revision).toBe(before.revision + 1)
  expect(after.snapshot.scene_beat_reviews).toHaveLength(1)
  expect(after.snapshot.accepted_structure.characters).toEqual(before.snapshot.accepted_structure.characters)
  expect(after.snapshot.accepted_structure.dialogues).toEqual(before.snapshot.accepted_structure.dialogues)
  expect((await (await request.get('http://127.0.0.1:8001/health')).json()).calls).toEqual(health.calls)
  const data = { request_id: 'stale-beat', source_sha256: b.source_sha256, expected_revision: before.revision,
    action: 'review_scene_beat', arguments: { decision: after.snapshot.scene_beat_reviews[0].decision } }
  expect((await request.post(base + '/commands', { headers, data })).status()).toBe(409)
  await page.reload(); await connect()
  await expect(page.getByText('场景要点复核记录')).toBeVisible()
  await page.getByLabel('我同意本次模型分析可能产生费用').check()
  await page.getByRole('button', { name: '生成全部场景候选（短剧）' }).click()
  await expect(page.getByText('候选已生成并保存；未正式发布。')).toBeVisible()
  await expect(page.getByRole('button', { name: '保存要点复核（不调用模型）' })).toHaveCount(0)
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: '下载完整候选 JSON' }).click()
  expect((await download).suggestedFilename()).toMatch(/\.json$/)
  const final = await (await request.get(url, { headers })).json()
  expect(final.snapshot.publication_allowed).toBe(false)
  await page.reload(); await connect()
  await expect(page.getByText('候选已生成并保存；未正式发布。')).toBeVisible()
})

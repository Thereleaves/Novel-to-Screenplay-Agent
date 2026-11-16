import { expect, test } from '@playwright/test'

test('explicit identity review: no model call, durable receipt, stale rejection and constrained mapping', async ({ page, request }) => {
  const health = await (await request.get('http://127.0.0.1:8001/health')).json()
  const b = health.identity_fixture, headers = { 'X-Chapter-Token': 'test-only-chapter-browser-token-not-production' }
  const base = `http://127.0.0.1:8001/experimental/chapters/${b.project_id}/${b.run_id}`
  const url = `${base}?source_sha256=${b.source_sha256}`
  const before = await (await request.get(url, { headers })).json()
  expect(before.snapshot.candidate.structure_core.structure.characters[0].canonical_name).toBe('老陈')
  expect(before.snapshot.accepted_structure.characters[0].canonical_name).toBe('陈岳')
  await page.goto('/chapter-experiment')
  async function connect() {
    await page.getByLabel('项目 ID').fill(b.project_id)
    await page.getByLabel('运行 ID').fill(b.run_id)
    await page.getByLabel('原文 SHA256').fill(b.source_sha256)
    await page.getByLabel('访问令牌').fill(headers['X-Chapter-Token'])
    await page.getByRole('button', { name: '读取操作状态' }).click()
  }
  await connect()
  await expect(page.getByRole('button', { name: '继续台词归属' })).toBeDisabled()
  await page.getByLabel('身份复核目标').selectOption('char:book:0001')
  await page.getByLabel('身份引用段落').selectOption('src:book:0:0')
  await expect(page.getByLabel('身份复核目标').locator('option:checked')).toContainText('陈岳')
  await page.getByLabel('身份逐字证据').fill('陈岳承认自己就是老陈。')
  await page.getByLabel('身份判断理由').fill('合成测试明确确认；不作为真实人物身份验证')
  await page.getByLabel('我已核对原文，确认两种称呼属于同一人物').check()
  await expect(page.getByRole('button', { name: '保存身份复核（不调用模型）' })).toBeDisabled()
  await page.getByLabel('身份逐字证据').fill('陈岳就是老陈。')
  await expect(page.getByLabel('我已核对原文，确认两种称呼属于同一人物')).not.toBeChecked()
  await page.getByLabel('我已核对原文，确认两种称呼属于同一人物').check()
  await page.getByRole('button', { name: '保存身份复核（不调用模型）' }).click()
  await expect(page.getByText('本次操作已保存；未自动推进下一步。')).toBeVisible()
  const after = await (await request.get(url, { headers })).json()
  expect(after.revision).toBe(before.revision + 1)
  expect(after.snapshot.entity_identity_reviews).toHaveLength(1)
  expect((await (await request.get('http://127.0.0.1:8001/health')).json()).calls).toEqual(health.calls)
  const stale = await request.post(base + '/commands', { headers, data: {
    request_id: 'stale-identity', source_sha256: b.source_sha256, expected_revision: before.revision,
    action: 'review_entity_identity', arguments: { decision: after.snapshot.entity_identity_reviews[0].receipt.decision },
  } })
  expect(stale.status()).toBe(409)
  await page.reload(); await connect()
  await expect(page.getByText('人物身份复核记录')).toBeVisible()
  await expect(page.getByRole('button', { name: '继续台词归属' })).toBeDisabled()
  await page.getByLabel('我同意本次模型分析可能产生费用').check()
  await page.getByRole('button', { name: '继续台词归属' }).click()
  const mapping = page.getByLabel('人物映射 char:book:0001')
  await expect(mapping).toHaveValue('')
  await expect(mapping.locator('option[value="__NEW__"]')).toHaveJSProperty('disabled', true)
  await page.getByRole('button', { name: /^确认当前归属 / }).click()
  await mapping.selectOption('char:book:0001')
  await page.getByRole('button', { name: '接受本章及人物映射' }).click()
  await expect(page.getByText('全部章节已接受；尚未生成或发布剧本。')).toBeVisible()
  const final = await (await request.get(url, { headers })).json()
  expect(final.snapshot.accepted_chapters).toBe(2)
  expect(final.snapshot.accepted_structure.characters).toHaveLength(1)
  expect(final.snapshot.accepted_structure.characters[0].canonical_name).toBe('陈岳')
  expect(final.snapshot.accepted_structure.characters[0].aliases).toEqual([])
  expect(final.snapshot.accepted_structure.dialogues).toHaveLength(2)
  expect(final.snapshot.accepted_structure.dialogues.every(
    (line: { speaker_id: string }) => line.speaker_id === 'char:book:0001',
  )).toBe(true)
  expect(final.snapshot.publication_allowed).toBe(false)
})

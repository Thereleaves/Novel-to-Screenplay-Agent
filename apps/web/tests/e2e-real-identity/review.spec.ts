import { expect, test } from '@playwright/test'

test('frozen real-model identity issue: explicit browser review and durable readback without provider', async ({ page, request }) => {
  const b = await (await request.get('http://127.0.0.1:8001/health')).json()
  expect(b.frozen_unchanged).toBe(true)
  const headers = { 'X-Chapter-Token': 'test-only-real-identity-browser-no-provider' }
  const base = `http://127.0.0.1:8001/experimental/chapters/${b.project_id}/${b.run_id}`
  const url = `${base}?source_sha256=${b.source_sha256}`
  const before = await (await request.get(url, { headers })).json()
  async function connect() {
    await page.getByLabel('项目 ID').fill(b.project_id)
    await page.getByLabel('运行 ID').fill(b.run_id)
    await page.getByLabel('原文 SHA256').fill(b.source_sha256)
    await page.getByLabel('访问令牌').fill(headers['X-Chapter-Token'])
    await page.getByRole('button', { name: '读取操作状态' }).click()
  }
  await page.goto('/chapter-experiment'); await connect()
  await expect(page.getByText(/当前称呼：老陈/)).toBeVisible()
  await expect(page.getByRole('button', { name: '继续台词归属' })).toBeDisabled()
  await page.getByLabel('身份复核目标').selectOption(b.target)
  await page.getByLabel('身份引用段落').selectOption(b.span)
  await page.getByLabel('身份逐字证据').fill(b.quote)
  await page.getByLabel('身份判断理由').fill('A 工程验收：原文明确同一身份；不是独立人工签收。')
  await page.getByLabel('我已核对原文，确认两种称呼属于同一人物').check()
  await page.getByRole('button', { name: '保存身份复核（不调用模型）' }).click()
  await expect(page.getByText('本次操作已保存；未自动推进下一步。')).toBeVisible()
  const after = await (await request.get(url, { headers })).json()
  expect(after.revision).toBe(before.revision + 1)
  expect(after.snapshot.entity_identity_reviews).toHaveLength(1)
  expect(after.snapshot.accepted_structure).toEqual(before.snapshot.accepted_structure)
  expect(after.snapshot.publication_allowed).toBe(false)
  const command = { request_id: 'stale-real-review', expected_revision: before.revision,
    source_sha256: b.source_sha256, action: 'review_entity_identity',
    arguments: { decision: after.snapshot.entity_identity_reviews[0].receipt.decision } }
  expect((await request.post(base + '/commands', { headers, data: command })).status()).toBe(409)
  // Paid paths are physically unavailable, even if a caller bypasses the UI.
  expect((await request.post(base + '/commands', { headers, data: { ...command,
    request_id: 'no-provider', expected_revision: after.revision, action: 'continue', arguments: {},
  } })).status()).toBe(503)
  await page.reload(); await connect()
  await expect(page.getByText('人物身份复核记录')).toBeVisible()
  await expect(page.getByRole('button', { name: '继续台词归属' })).toBeDisabled()
  expect((await (await request.get(url, { headers })).json()).revision).toBe(after.revision)
  const end = await (await request.get('http://127.0.0.1:8001/health')).json()
  expect(end.frozen_unchanged).toBe(true)
  expect(end.budget).toEqual(b.budget)
})

import { expect, test } from '@playwright/test'

test('saved scene survives failed generation; explicit browser retry only generates the remaining scene', async ({ page, request }) => {
  const health = await (await request.get('http://127.0.0.1:8001/health')).json()
  const binding = health.resume_fixture, token = 'test-only-chapter-browser-token-not-production'
  const headers = { 'X-Chapter-Token': token }
  const url = `http://127.0.0.1:8001/experimental/chapters/${binding.project_id}/${binding.run_id}?source_sha256=${binding.source_sha256}`
  const before = await (await request.get(url, { headers })).json()
  expect(before.generation_result.candidate).toBeNull()
  expect(before.generation_progress.cached_scene_count).toBe(1)
  await page.goto('/chapter-experiment')
  async function connect() {
    await page.getByLabel('项目 ID').fill(binding.project_id)
    await page.getByLabel('运行 ID').fill(binding.run_id)
    await page.getByLabel('原文 SHA256').fill(binding.source_sha256)
    await page.getByLabel('访问令牌').fill(token)
    await page.getByRole('button', { name: '读取操作状态' }).click()
  }
  await connect()
  await expect(page.getByText(/匹配当前配置的内部场景：1 \/ 2/)).toBeVisible()
  await expect(page.getByRole('button', { name: '下载候选 Word' })).toHaveCount(0)
  const generate = page.getByRole('button', { name: '生成全部场景候选（短剧）' })
  await expect(generate).toBeDisabled()
  await page.getByLabel('我同意本次模型分析可能产生费用').check()
  await expect(generate).toBeDisabled()
  await page.getByLabel('明确重试失败阶段').check()
  expect((await (await request.get('http://127.0.0.1:8001/health')).json()).calls).toEqual(health.calls)
  await generate.click()
  await expect(page.getByText('候选已生成并保存；未正式发布。可刷新后重新读取。')).toBeVisible()
  await expect(page.getByText(/匹配当前配置的内部场景：2 \/ 2/)).toBeVisible()
  const saved = await (await request.get(url, { headers })).json()
  expect(saved.generation_result.logical_calls).toBe(1)
  expect(saved.generation_result.candidate.screenplay.scenes).toHaveLength(2)
  expect(saved.snapshot.publication_allowed).toBe(false)
  const after = await (await request.get('http://127.0.0.1:8001/health')).json()
  expect(after.generation_calls.slice(health.generation_calls.length)).toEqual(['scene:book:0002'])
  expect(after.calls.length).toBe(health.calls.length + 1)
  await page.reload()
  await expect(page.getByLabel('访问令牌')).toHaveValue('')
  await connect()
  await expect(page.getByRole('button', { name: '下载候选 Word' })).toBeVisible()
  expect(await (await request.get(url, { headers })).json()).toEqual(saved)
  expect((await (await request.get('http://127.0.0.1:8001/health')).json()).calls).toEqual(after.calls)
})

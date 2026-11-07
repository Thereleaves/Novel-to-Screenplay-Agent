import { expect, test } from '@playwright/test'
import { readFile } from 'node:fs/promises'
import JSZip from 'jszip'

test('real HTTP and SQLite: import two chapters, review, restore page, reuse identity', async ({ page, request }) => {
  const token = 'test-only-chapter-browser-token-not-production'
  await page.goto('/chapter-experiment')
  await page.getByLabel('项目 ID').fill('book')
  await page.getByLabel('运行 ID').fill('run:browser')
  await page.getByLabel('访问令牌').fill(token)
  await page.getByLabel('小说原文').fill('第一章 书房\n\n苏晚说：“我记住了。”\n\n第二章 庭院\n\n苏晚说：“我记住了。”')
  await page.getByRole('button', { name: '保存原文（不调用模型）' }).click()
  await expect(page.getByRole('status')).toContainText('识别到 2 章')
  const source = await page.getByLabel('原文 SHA256').inputValue()
  for (let index = 0; index < 2; index++) {
    await page.getByRole('button', { name: '读取操作状态' }).click()
    await expect(page.getByRole('button', { name: '分析下一章' })).toBeDisabled()
    await page.getByLabel('我同意本次模型分析可能产生费用').check()
    await page.getByRole('button', { name: '分析下一章' }).click()
    const confirm = page.getByRole('button', { name: /^确认结构项 / })
    await expect(confirm).toBeEnabled()
    await expect(page.getByRole('button', { name: '继续台词归属' })).toBeDisabled()
    await confirm.click()
    await expect(confirm).toHaveCount(0)
    await page.getByLabel('我同意本次模型分析可能产生费用').check()
    await page.getByRole('button', { name: '继续台词归属' }).click()
    await expect(page.getByRole('button', { name: '接受本章及人物映射' })).toBeDisabled()
    await page.getByRole('button', { name: /^确认当前归属 / }).click()
    await expect(page.getByRole('button', { name: /^确认当前归属 / })).toHaveCount(0)
    await page.getByLabel('人物映射 char:book:0001').selectOption(index === 0 ? '__NEW__' : 'char:book:0001')
    await page.getByRole('button', { name: '接受本章及人物映射' }).click()
    await expect(page.getByText(`已接受 ${index + 1} / 2 章`, { exact: false })).toBeVisible()
    if (index === 0) {
      await page.reload()
      await expect(page.getByLabel('访问令牌')).toHaveValue('')
      await page.getByLabel('项目 ID').fill('book')
      await page.getByLabel('运行 ID').fill('run:browser')
      await page.getByLabel('原文 SHA256').fill(source)
      await page.getByLabel('访问令牌').fill(token)
    }
  }
  await expect(page.getByText('全部章节已接受；尚未生成或发布剧本。')).toBeVisible()
  const persisted = await request.get(`http://127.0.0.1:8001/experimental/chapters/book/run:browser?source_sha256=${source}`,
    { headers: { 'X-Chapter-Token': token } })
  expect(persisted.ok()).toBeTruthy()
  const data = await persisted.json()
  expect(data.snapshot.accepted_structure.characters).toHaveLength(1)
  expect(data.snapshot.accepted_structure.scenes).toHaveLength(2)
  expect(data.snapshot.publication_allowed).toBe(false)
  expect(data.source_spans.length).toBeGreaterThan(0)
  expect((await (await request.get('http://127.0.0.1:8001/health')).json()).calls)
    .toEqual(['EXTRACT_STRUCTURE', 'ATTRIBUTE_DIALOGUE', 'EXTRACT_STRUCTURE', 'ATTRIBUTE_DIALOGUE'])
  await expect(page.getByRole('button', { name: '生成全部场景候选（短剧）' })).toBeDisabled()
  await page.getByLabel('我同意本次模型分析可能产生费用').check()
  await page.getByRole('button', { name: '生成全部场景候选（短剧）' }).click()
  await expect(page.getByText('候选已生成并保存；未正式发布。可刷新后重新读取。')).toBeVisible()
  await page.reload()
  await page.getByLabel('项目 ID').fill('book')
  await page.getByLabel('运行 ID').fill('run:browser')
  await page.getByLabel('原文 SHA256').fill(source)
  await page.getByLabel('访问令牌').fill(token)
  await page.getByRole('button', { name: '读取操作状态' }).click()
  await expect(page.getByText('候选已生成并保存；未正式发布。可刷新后重新读取。')).toBeVisible()
  await expect(page.getByRole('button', { name: '生成全部场景候选（短剧）' })).toHaveCount(0)
  const generated = await (await request.get(`http://127.0.0.1:8001/experimental/chapters/book/run:browser?source_sha256=${source}`,
    { headers: { 'X-Chapter-Token': token } })).json()
  expect(generated.generation_result.candidate.screenplay.scenes).toHaveLength(2)
  expect(generated.generation_result.candidate.rolebooks).toHaveLength(1)
  const quality = page.getByRole('region', { name: '台词质量只读复核' })
  await expect(quality.getByText('尚未读取评分；不代表已评分或已通过。')).toBeVisible()
  await quality.getByRole('button', { name: '读取已保存评分' }).click()
  await expect(quality.getByRole('status')).toHaveText('未评分')
  await expect(quality.getByText('硬约束检查')).toHaveCount(0)
  const afterQuality = await (await request.get(`http://127.0.0.1:8001/experimental/chapters/book/run:browser?source_sha256=${source}`,
    { headers: { 'X-Chapter-Token': token } })).json()
  expect(afterQuality).toEqual(generated)
  expect((await (await request.get('http://127.0.0.1:8001/health')).json()).calls).toHaveLength(6)
  const reader = page.getByRole('region', { name: '候选阅读与导出' })
  await expect(reader.getByRole('heading', { name: '改编剧本（实验候选）' })).toBeVisible()
  for (const role of ['', 'char:book:0001']) {
    await page.getByLabel('阅读范围').selectOption(role)
    const downloading = page.waitForEvent('download')
    await page.getByRole('button', { name: '下载候选 Word' }).click()
    const file = await downloading
    expect(file.suggestedFilename()).toMatch(/\.docx$/)
    const zip = await JSZip.loadAsync(await readFile((await file.path())!))
    const xml = await zip.file('word/document.xml')!.async('string')
    expect(xml).toContain('我记住了。')
    expect(xml).toContain('第 2 场')
    expect(xml).toContain(source)
    expect(xml).toContain('不是正式发布产物')
  }
  const downloading = page.waitForEvent('download')
  await page.getByRole('button', { name: '下载完整候选 JSON' }).click()
  const file = await downloading
  const exported = JSON.parse(await readFile((await file.path())!, 'utf8'))
  expect(exported.published).toBe(false)
  expect(exported.candidate.screenplay.scenes).toHaveLength(2)
  expect((await (await request.get('http://127.0.0.1:8001/health')).json()).calls).toHaveLength(6)
})

test('a second client changing the revision disables stale browser review without model retry', async ({ page, request }) => {
  const token = 'test-only-chapter-browser-token-not-production'
  const base = 'http://127.0.0.1:8001/experimental/chapters/book/run:stale-browser'
  const headers = { 'X-Chapter-Token': token }
  const imported = await request.put(base + '/source-text', { headers,
    data: { request_id: 'seed', text: '苏晚说：“我记住了。”' } })
  expect(imported.ok()).toBeTruthy()
  const source = (await imported.json()).snapshot.source_sha256
  const beforeCalls = (await (await request.get('http://127.0.0.1:8001/health')).json()).calls.length
  await page.goto('/chapter-experiment')
  await page.getByLabel('项目 ID').fill('book')
  await page.getByLabel('运行 ID').fill('run:stale-browser')
  await page.getByLabel('访问令牌').fill(token)
  await page.getByLabel('原文 SHA256').fill(source)
  await page.getByRole('button', { name: '读取操作状态' }).click()
  await page.getByLabel('我同意本次模型分析可能产生费用').check()
  await page.getByRole('button', { name: '分析下一章' }).click()
  const confirm = page.getByRole('button', { name: /^确认结构项 / })
  await expect(confirm).toBeEnabled()
  const current = await (await request.get(base + `?source_sha256=${source}`, { headers })).json()
  const other = await request.post(base + '/commands', { headers, data: {
    request_id: 'other-client', expected_revision: current.revision, source_sha256: source,
    action: 'review_structure', arguments: { review_id: current.snapshot.candidate.pending_review_ids[0] },
  } })
  expect((await other.json()).status).toBe('SUCCEEDED')
  await confirm.click()
  await expect(page.getByText('版本、占用或请求冲突：请重新读取，禁止自动重试。')).toBeVisible()
  await expect(confirm).toHaveCount(0)
  await expect(page.getByRole('button', { name: '继续台词归属' })).toHaveCount(0)
  expect((await (await request.get('http://127.0.0.1:8001/health')).json()).calls.length).toBe(beforeCalls + 1)
  await page.getByRole('button', { name: '读取操作状态' }).click()
  await expect(page.getByRole('button', { name: '继续台词归属' })).toBeDisabled()
})

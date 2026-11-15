import { expect, test } from '@playwright/test'

test('normal entry: TXT copy, service failure, no fallback, close/reopen, DOCX isolation', async ({ page, request }) => {
  const health = await (await request.get('http://127.0.0.1:8001/health')).json()
  const formalWrites: string[] = [], imports: { request_id: string; text: string }[] = []
  await page.route(url => url.pathname.startsWith('/api/'), route => {
    if (route.request().method() !== 'GET') formalWrites.push(route.request().url())
    return route.fulfill({ json: [{ id: 'book', name: 'TEST_ONLY', target_format: 'short_drama',
      status: 'DRAFT', current_version: 1 }] })
  })
  await page.route('**/experimental/chapters/**', route => {
    imports.push(route.request().postDataJSON())
    return route.fulfill({ status: 503, json: { secret: 'never expose server body' } })
  })
  await page.goto('/projects/book/import')
  const text = '第一章 书房\n苏晚说：“我记住了。”'
  await page.locator('input[type=file]').setInputFiles({ name: 'novel.txt', mimeType: 'text/plain', buffer: Buffer.from(text) })
  await expect(page.getByPlaceholder('在此粘贴小说文本…')).toHaveValue(text)
  await page.getByRole('button', { name: '打开跨章工作区' }).click()
  await expect(page.getByLabel('小说原文')).toHaveValue(text)
  expect(imports).toEqual([])
  await page.getByLabel('访问令牌').fill('test-only-chapter-browser-token-not-production')
  await page.getByRole('button', { name: '保存原文（不调用模型）' }).click()
  await expect(page.getByRole('dialog').getByRole('alert')).not.toContainText('never expose')
  await expect(page.getByRole('dialog').getByRole('alert')).toContainText('原文保存未获确认')
  await page.getByRole('button', { name: /关闭工作区/ }).click()
  await expect(page.getByPlaceholder('在此粘贴小说文本…')).toHaveValue(text)
  await page.getByRole('button', { name: '继续本页跨章运行' }).click()
  await expect(page.getByLabel('访问令牌')).toHaveValue('')
  expect(imports).toHaveLength(1)
  await page.getByLabel('访问令牌').fill('test-only-chapter-browser-token-not-production')
  await page.getByRole('button', { name: '保存原文（不调用模型）' }).click()
  await expect(page.getByRole('dialog').getByRole('alert')).toBeVisible()
  expect(imports).toHaveLength(2)
  expect(imports[1]).toEqual(imports[0])
  expect(formalWrites).toEqual([])
  expect((await (await request.get('http://127.0.0.1:8001/health')).json()).calls).toEqual(health.calls)
  await page.reload()
  await page.locator('input[type=file]').setInputFiles({ name: 'novel.docx', mimeType: 'application/octet-stream', buffer: Buffer.from('PK') })
  await expect(page.getByRole('button', { name: '打开跨章工作区' })).toBeDisabled()
  await expect(page.getByPlaceholder('在此粘贴小说文本…')).toHaveValue('')
})

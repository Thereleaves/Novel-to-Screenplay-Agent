import { expect, test } from '@playwright/test'

test('experiment route is hidden by default or imports explicitly when enabled', async ({ page }) => {
  await page.goto('/chapter-experiment')
  if (process.env.VITE_CHAPTER_EXPERIMENT !== 'true') {
    await expect(page).toHaveURL(/\/projects$/)
    await expect(page.getByRole('heading', { name: '跨章实验：原文导入与诊断' })).toHaveCount(0)
    return
  }
  const source = 'a'.repeat(64)
  let imports = 0
  let modelCommands = 0
  await page.route('**/experimental/chapters/**', async route => {
    if (route.request().url().endsWith('/source-text')) {
      imports++
      expect(route.request().method()).toBe('PUT')
      expect(route.request().postDataJSON().text).toContain('第二章')
      await route.fulfill({ json: { revision: 1, snapshot: {
        project_id: 'book', run_id: 'run:book', source_sha256: source,
        chapter_count: 2, accepted_chapters: 0, publication_allowed: false,
      } } })
    } else if (route.request().url().includes('/diagnostic')) {
      await route.fulfill({ json: { project_id: 'book', run_id: 'run:book', source_sha256: source,
        revision: 1, accepted_chapters: 0, checkpoint_status: 'PENDING', execution_state: 'IDLE',
        worker_liveness: 'UNKNOWN', automatic_retry_allowed: false, active_request: null } })
    } else {
      modelCommands++
      await route.abort()
    }
  })
  await page.getByLabel('项目 ID').fill('book')
  await page.getByLabel('运行 ID').fill('run:book')
  await page.getByLabel('访问令牌').fill('test-only-token-not-for-production')
  await page.getByLabel('小说原文').fill('第一章 书房\n苏晚说：“我记住了。”\n第二章 庭院\n苏晚停下。')
  await page.getByRole('button', { name: '保存原文（不调用模型）' }).click()
  await expect(page.getByRole('status')).toContainText('识别到 2 章；未分析、未调用模型')
  await expect(page.getByLabel('原文 SHA256')).toHaveValue(source)
  await page.getByRole('button', { name: '读取状态' }).click()
  await expect(page.getByText('检查点状态：待执行')).toBeVisible()
  expect(imports).toBe(1)
  expect(modelCommands).toBe(0)
  expect(await page.evaluate(() => localStorage.length + sessionStorage.length)).toBe(0)
  await page.reload()
  await expect(page.getByLabel('访问令牌')).toHaveValue('')
})

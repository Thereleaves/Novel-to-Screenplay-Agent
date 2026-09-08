import { test, expect } from './fixtures'

// T03: 导入页 — 填充演示文本
test('T03 - 导入页填充演示文本并统计字符', async ({ page }) => {
  await page.goto('/')
  await page.click('[data-testid="nav-import"]')
  await expect(page).toHaveURL(/\/import/)

  await page.click('[data-testid="fill-demo-text"]')
  const textarea = page.locator('[data-testid="novel-textarea"]')
  await expect(textarea).not.toHaveValue('')

  const charCount = page.locator('[data-testid="char-count"]')
  await expect(charCount).not.toContainText(/^0$/)
})

// T04: 导入页 — 粘贴文本
test('T04 - 导入页手动粘贴文本', async ({ page }) => {
  await page.goto('/')
  await page.click('[data-testid="nav-import"]')
  await expect(page).toHaveURL(/\/import/)

  await page.fill('[data-testid="novel-textarea"]', '这是一段测试用的小说文本内容。')
  await expect(page.locator('[data-testid="char-count"]')).toContainText(/\d+/)
  await expect(page.locator('[data-testid="paragraph-count"]')).toContainText(/\d+/)
})

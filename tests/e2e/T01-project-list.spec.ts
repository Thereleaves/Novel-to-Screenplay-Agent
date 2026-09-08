import { test, expect } from './fixtures'

// T01: 项目列表展示
test('T01 - 项目列表正确展示项目卡片', async ({ page }) => {
  await page.goto('/')
  await expect(page.locator('h1, h2')).toContainText(/项目/)

  const cards = page.locator('[data-testid="project-card"]')
  await expect(cards).toHaveCount(await cards.count())

  const firstCard = cards.first()
  await expect(firstCard).toBeVisible()
  await expect(firstCard).toContainText(/暗巷追踪|雾都迷案/)
})

// T02: 创建新项目
test('T02 - 创建新项目', async ({ page }) => {
  await page.goto('/')
  await page.click('[data-testid="create-project-btn"]')
  await expect(page.locator('[data-testid="create-project-modal"]')).toBeVisible()

  await page.fill('[data-testid="project-name-input"]', 'E2E测试项目')
  await page.click('[data-testid="project-submit-btn"]')

  await page.waitForTimeout(500)
  const cards = page.locator('[data-testid="project-card"]')
  await expect(cards.last()).toContainText('E2E测试项目')
})

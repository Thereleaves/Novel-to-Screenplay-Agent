import { test, expect } from './fixtures'

// T05: 结构确认页 — 场景树展示
test('T05 - 结构确认页场景树展示', async ({ page }) => {
  await page.goto('/')
  await page.click('[data-testid="nav-structure"]')
  await expect(page).toHaveURL(/\/structure/)

  const sceneTree = page.locator('[data-testid="scene-tree"]')
  await expect(sceneTree).toBeVisible()

  const scenes = page.locator('[data-testid="scene-item"]')
  const count = await scenes.count()
  expect(count).toBeGreaterThan(0)

  const firstScene = scenes.first()
  await expect(firstScene).toContainText(/旧巷|死巷/)
})

// T06: 结构确认页 — Tab 切换
test('T06 - 结构确认页 Tab 切换', async ({ page }) => {
  await page.goto('/')
  await page.click('[data-testid="nav-structure"]')
  await expect(page).toHaveURL(/\/structure/)

  await page.click('[data-testid="tab-characters"]')
  await expect(page.locator('[data-testid="character-table"]')).toBeVisible()

  await page.click('[data-testid="tab-dialogues"]')
  await expect(page.locator('[data-testid="dialogue-table"]')).toBeVisible()

  await page.click('[data-testid="tab-review-queue"]')
  await expect(page.locator('[data-testid="review-queue"]')).toBeVisible()
})

// T07: 结构确认页 — 低置信度队列
test('T07 - 低置信度队列按置信度排序', async ({ page }) => {
  await page.goto('/')
  await page.click('[data-testid="nav-structure"]')
  await page.click('[data-testid="tab-review-queue"]')

  const items = page.locator('[data-testid="review-item"]')
  const count = await items.count()
  expect(count).toBeGreaterThan(0)

  const confidences = await items.locator('[data-testid="confidence-value"]').allTextContents()
  for (let i = 1; i < confidences.length; i++) {
    const prev = parseFloat(confidences[i - 1])
    const curr = parseFloat(confidences[i])
    expect(curr).toBeLessThanOrEqual(prev)
  }
})

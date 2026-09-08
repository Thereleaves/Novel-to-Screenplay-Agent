import { test, expect } from './fixtures'

// T08: 剧本页 — 场次目录和剧本块渲染
test('T08 - 剧本页场次目录和剧本块展示', async ({ page }) => {
  await page.goto('/')
  await page.click('[data-testid="nav-screenplay"]')
  await expect(page).toHaveURL(/\/screenplay/)

  const sceneList = page.locator('[data-testid="scene-list"]')
  await expect(sceneList).toBeVisible()

  const sceneItems = page.locator('[data-testid="scene-nav-item"]')
  const count = await sceneItems.count()
  expect(count).toBeGreaterThan(0)

  const blocks = page.locator('[data-testid="screenplay-block"]')
  const blockCount = await blocks.count()
  expect(blockCount).toBeGreaterThan(0)

  const heading = blocks.filter({ hasText: /第.*场/ })
  await expect(heading.first()).toBeVisible()
})

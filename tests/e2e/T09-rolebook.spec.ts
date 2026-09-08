import { test, expect } from './fixtures'

// T09: 角色本页 — 角色切换
test('T09 - 角色本页角色切换', async ({ page }) => {
  await page.goto('/')
  await page.click('[data-testid="nav-rolebook"]')
  await expect(page).toHaveURL(/\/rolebook/)

  const roleTabs = page.locator('[data-testid="role-tab"]')
  const count = await roleTabs.count()
  expect(count).toBeGreaterThanOrEqual(2)

  await roleTabs.nth(1).click()
  await expect(page.locator('[data-testid="rolebook-lines"]')).toBeVisible()

  const lines = page.locator('[data-testid="rolebook-line"]')
  const lineCount = await lines.count()
  expect(lineCount).toBeGreaterThan(0)
})

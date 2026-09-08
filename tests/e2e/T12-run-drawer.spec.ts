import { test, expect, openRunDrawer } from './fixtures'

// T12: 运行抽屉
test('T12 - 运行抽屉展示阶段进度和问题列表', async ({ page }) => {
  await page.goto('/')
  await openRunDrawer(page)

  const drawer = page.locator('[data-testid="run-drawer"]')
  await expect(drawer).toBeVisible()

  const stages = page.locator('[data-testid="stage-item"]')
  const stageCount = await stages.count()
  expect(stageCount).toBeGreaterThanOrEqual(8)

  const tokenUsage = page.locator('[data-testid="token-usage"]')
  await expect(tokenUsage).toBeVisible()

  const issues = page.locator('[data-testid="drawer-issue-item"]')
  const issueCount = await issues.count()
  expect(issueCount).toBeGreaterThan(0)
})

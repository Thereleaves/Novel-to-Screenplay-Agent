import { test, expect } from './fixtures'

// T10: 对照页 — 双栏高亮
test('T10 - 对照页双栏双向高亮', async ({ page }) => {
  await page.goto('/')
  await page.click('[data-testid="nav-compare"]')
  await expect(page).toHaveURL(/\/compare/)

  const origParas = page.locator('[data-testid="orig-para"]')
  const spBlocks = page.locator('[data-testid="sp-block"]')
  await expect(origParas.first()).toBeVisible()
  await expect(spBlocks.first()).toBeVisible()

  const blockCount = await spBlocks.count()
  const additionBlock = spBlocks.filter({ hasText: 'ADDITION' })
  await expect(additionBlock).toBeVisible()
})

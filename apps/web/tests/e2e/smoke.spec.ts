import { test, expect } from '@playwright/test'

test.describe('前端 smoke 测试', () => {
  test('项目页可正常加载', async ({ page }) => {
    await page.goto('/projects')
    await expect(page.locator('body')).toBeVisible()
    await expect(page.locator('h1').first()).toBeVisible()
  })

  test('可从项目页导航到导入页', async ({ page }) => {
    await page.goto('/projects')
    await page.locator('text=导入文本').click()
    await expect(page).toHaveURL(/\/import/)
    await expect(page.locator('h1').first()).toBeVisible()
  })

  test('可从导入页导航到结构确认页', async ({ page }) => {
    await page.goto('/import')
    await page.locator('text=结构确认').click()
    await expect(page).toHaveURL(/\/structure/)
    await expect(page.locator('h1').first()).toBeVisible()
  })
})

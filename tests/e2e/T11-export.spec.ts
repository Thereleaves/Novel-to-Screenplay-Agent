import { test, expect } from './fixtures'

// T11: 导出功能
test('T11 - 导出面板展开和格式切换', async ({ page }) => {
  await page.goto('/')
  await page.click('[data-testid="nav-compare"]')
  await expect(page).toHaveURL(/\/compare/)

  await page.click('[data-testid="export-toggle-btn"]')
  await expect(page.locator('[data-testid="export-panel"]')).toBeVisible()

  await page.click('[data-testid="export-fmt-docx"]')
  await expect(page.locator('[data-testid="export-fmt-docx"]')).toHaveClass(/active/)

  await page.click('[data-testid="export-fmt-json"]')
  await expect(page.locator('[data-testid="export-fmt-json"]')).toHaveClass(/active/)

  await page.click('[data-testid="export-fmt-markdown"]')
  await expect(page.locator('[data-testid="export-fmt-markdown"]')).toHaveClass(/active/)
})

test('T11b - 导出预览功能', async ({ page }) => {
  await page.goto('/')
  await page.click('[data-testid="nav-compare"]')

  await page.click('[data-testid="export-toggle-btn"]')
  await page.click('[data-testid="export-preview-btn"]')

  const preview = page.locator('[data-testid="export-preview-content"]')
  await expect(preview).toBeVisible()
  const text = await preview.textContent()
  expect(text!.length).toBeGreaterThan(0)
})

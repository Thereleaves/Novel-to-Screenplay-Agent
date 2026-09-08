import { test as base, expect, type Page } from '@playwright/test'

// Shared fixtures for E2E tests
export const test = base.extend<{
  page: Page
}({
  page: async ({ page }, use) => {
    // Navigate to home before each test
    await page.goto('/')
    await use(page)
  },
})

export { expect }

// Reusable helpers
export async function navigateToImport(page: Page) {
  await page.click('[data-testid="nav-import"]')
  await expect(page).toHaveURL(/\/import/)
}

export async function navigateToStructure(page: Page) {
  await page.click('[data-testid="nav-structure"]')
  await expect(page).toHaveURL(/\/structure/)
}

export async function navigateToScreenplay(page: Page) {
  await page.click('[data-testid="nav-screenplay"]')
  await expect(page).toHaveURL(/\/screenplay/)
}

export async function navigateToRolebook(page: Page) {
  await page.click('[data-testid="nav-rolebook"]')
  await expect(page).toHaveURL(/\/rolebook/)
}

export async function navigateToCompare(page: Page) {
  await page.click('[data-testid="nav-compare"]')
  await expect(page).toHaveURL(/\/compare/)
}

export async function openRunDrawer(page: Page) {
  await page.click('[data-testid="run-drawer-toggle"]')
  await expect(page.locator('[data-testid="run-drawer"]')).toBeVisible()
}

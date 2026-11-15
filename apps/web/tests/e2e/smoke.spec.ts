import { test, expect } from '@playwright/test'
import { recordApiTraffic } from '../helpers/api-traffic'

test.describe('前端 smoke 测试', () => {
  test.beforeEach(async ({ page }) => {
    await page.route('**/api/projects', (route) => route.fulfill({
      contentType: 'application/json',
      body: JSON.stringify([{
        id: 'proj_smoke', name: '合成 smoke 项目', target_format: 'short_drama',
        status: 'DRAFT', current_version: 1,
      }]),
    }))
  })
  test('项目页可正常加载', async ({ page }) => {
    await page.goto('/projects')
    await expect(page.locator('body')).toBeVisible()
    await expect(page.locator('h1').first()).toBeVisible()
  })

  test('可从项目页导航到导入页', async ({ page }) => {
    await page.goto('/projects')
    await page.getByText('合成 smoke 项目', { exact: true }).click()
    await expect(page).toHaveURL(/\/import/)
    await expect(page.locator('h1').first()).toBeVisible()
    await expect(page.getByRole('button', { name: '打开跨章工作区' })).toHaveCount(0)
  })

  test('可从导入页导航到结构确认页', async ({ page }) => {
    const traffic = recordApiTraffic(page)
    await page.goto('/import')
    await page.goto('/projects/proj_smoke/import')
    await page.getByRole('menuitem', { name: '结构确认' }).click()
    await expect(page).toHaveURL(/\/structure/)
    // Navigation alone does not create a run or structure artifact.
    await expect(page.getByText('当前暂无可确认的结构', { exact: true })).toBeVisible()
    await expect(page.getByText('请从项目首页打开已有运行，或导入文本开始分析。')).toBeVisible()
    expect(traffic().filter((request) => request.method !== 'GET')).toEqual([])
  })
})

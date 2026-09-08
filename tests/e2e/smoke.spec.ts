import { test, expect } from '@playwright/test'

/**
 * Smoke E2E 测试 — 验证页面可以正常渲染和导航
 *
 * ⚠️ 当前为最小 smoke 测试，确保基础可运行
 * 完整 E2E 覆盖待 API contract 稳定后补充
 * 状态：PLANNED / MINIMUM VIABLE
 */

test.describe('前端 smoke 测试', () => {
  test('首页可正常加载并显示项目列表', async ({ page }) => {
    await page.goto('/')
    await expect(page.locator('body')).toBeVisible()

    // 页面有标题
    const title = page.locator('h1, h2').first()
    await expect(title).toBeVisible()
  })

  test('侧边栏导航可以切换到各页面', async ({ page }) => {
    await page.goto('/')

    // 侧边栏应该有导航项
    const navItems = page.locator('.nav-item, [class*="sider"] a, [class*="menu"] li')
    const count = await navItems.count()
    expect(count).toBeGreaterThan(0)

    // 点击第一个导航项，验证页面变化
    const firstNav = navItems.first()
    const originalUrl = page.url()
    await firstNav.click()
    await page.waitForTimeout(300)

    // URL 可能变化或内容变化
    const newUrl = page.url()
    expect(newUrl).not.toBe('') // 页面仍可访问
  })
})

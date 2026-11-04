import { test, expect } from '@playwright/test'
import { readFile } from 'node:fs/promises'
import JSZip from 'jszip'

for (const alias of [true, false]) {
  test(`${alias ? 'alias conflict' : 'low confidence'} review survives reload and reaches published results`, async ({ page, request }) => {
    const api = 'http://127.0.0.1:18000'
    const count = async () => (await (await request.get(api + '/api/_structure_review_test/calls')).json()).calls.length
    const before = await count()
    const project = await (await request.post(api + '/api/projects', { data: { name: `结构复核-${alias}` } })).json()
    const upload = await request.post(api + `/api/projects/${project.id}/sources`, {
      multipart: { text: `${alias ? '掌柜' : '林澈'}说：“你来了。”` },
    })
    expect(upload.ok()).toBeTruthy()
    const run = await (await request.post(api + `/api/projects/${project.id}/runs/analyze`)).json()
    const runPath = `/api/runs/${run.run_id}`
    await expect.poll(async () => (await (await request.get(api + runPath)).json()).status).toBe('WAITING_REVIEW')
    expect(await count()).toBe(before + 1)
    expect((await request.post(api + runPath + '/resume')).status()).toBe(409)
    await page.goto(`/projects/${project.id}/structure?run=${encodeURIComponent(run.run_id)}`)
    await expect(page.getByText('角色与别名复核', { exact: true })).toBeVisible()
    await expect(page.getByRole('button', { name: '继续台词分析', exact: true })).toBeDisabled()
    if (alias) {
      await page.getByRole('combobox', { name: '别名 掌柜 的归属角色' }).click()
      await page.locator('.ant-select-item-option').filter({ hasText: '林澈' }).click()
      await page.getByRole('button', { name: '保存别名归属', exact: true }).click()
    } else {
      await page.getByRole('button', { name: '确认该结构项', exact: true }).click()
    }
    await expect(page.getByRole('button', { name: '继续台词分析', exact: true })).toBeEnabled()
    expect(await count()).toBe(before + 1)
    await page.reload()
    await expect(page.getByRole('button', { name: '继续台词分析', exact: true })).toBeEnabled()
    expect((await request.post(api + runPath + '/resume')).status()).toBe(409)
    await page.getByRole('button', { name: '继续台词分析', exact: true }).click()
    await expect(page.getByRole('button', { name: /继续生成$/ })).toBeEnabled()
    expect(await count()).toBe(before + 2)
    await page.getByRole('button', { name: /继续生成$/ }).click()
    await page.getByRole('button', { name: '继续执行', exact: true }).click()
    await expect.poll(async () => (await (await request.get(api + runPath)).json()).status).toBe('COMPLETED')
    expect(await count()).toBe(before + 3)
    const results = await (await request.get(api + runPath + '/results')).json()
    expect(results.screenplay.content.scenes).toHaveLength(1)
    expect(results.rolebooks).toHaveLength(1)
    expect(results.validation.content.passed).toBe(true)
    await page.goto('/projects')
    await page.locator('.ant-card').filter({ has: page.getByText(project.name, { exact: true }) }).click()
    await expect(page.getByText('你来了。', { exact: true })).toBeVisible()
    await page.getByRole('button', { name: /导出剧本/ }).click()
    await page.getByText('Word（.docx）', { exact: true }).click()
    const downloaded = page.waitForEvent('download')
    await page.getByRole('button', { name: /下载/ }).click()
    const download = await downloaded
    expect(download.suggestedFilename()).toMatch(/\.docx$/)
    const archive = await JSZip.loadAsync(await readFile((await download.path())!))
    expect(archive.file('[Content_Types].xml')).not.toBeNull()
    const document = await archive.file('word/document.xml')!.async('string')
    expect(document).toContain('你来了。')
    expect(document).toContain(run.run_id)
    await page.getByRole('menuitem', { name: /角色本/ }).click()
    await page.getByRole('button', { name: /导出角色本/ }).click()
    await page.getByText('Word（.docx）', { exact: true }).click()
    const roleDownloaded = page.waitForEvent('download')
    await page.getByRole('button', { name: /下载/ }).click()
    const roleDownload = await roleDownloaded
    expect(roleDownload.suggestedFilename()).toMatch(/^rolebook_.*\.docx$/)
    const roleZip = await JSZip.loadAsync(await readFile((await roleDownload.path())!))
    const roleXml = await roleZip.file('word/document.xml')!.async('string')
    expect(roleXml).toContain('你来了。')
    expect(roleXml).toContain('角色本')
    expect(await count()).toBe(before + 3)
  })
}

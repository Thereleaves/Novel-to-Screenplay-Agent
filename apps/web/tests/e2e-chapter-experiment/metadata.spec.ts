import { expect, test } from '@playwright/test'

test('explicit continuation metadata survives refresh and generation without review/model bypass', async ({ page, request }) => {
  const token = 'test-only-chapter-browser-token-not-production', run = 'run:metadata-browser'
  const text = ['白天，书房。苏晚说：“我记住了。”' + '灯亮着。'.repeat(800),
    '续场，苏晚仍在书房说：“我记住了。”' + '窗开着。'.repeat(800)].join('\n\n')
  const headers = { 'X-Chapter-Token': token }
  const api = `http://127.0.0.1:8001/experimental/chapters/book/${run}`
  const calls = async () => (await (await request.get('http://127.0.0.1:8001/health')).json()).calls
  const initial = await calls()
  await page.goto('/chapter-experiment')
  await page.getByLabel('项目 ID').fill('book'); await page.getByLabel('运行 ID').fill(run)
  await page.getByLabel('访问令牌').fill(token); await page.getByLabel('小说原文').fill(text)
  await page.getByLabel('按段落拆分长章').check()
  await page.getByRole('button', { name: '保存原文（不调用模型）' }).click()
  await expect(page.getByRole('status')).toContainText('分为 2 个处理单元')
  const source = await page.getByLabel('原文 SHA256').inputValue()
  for (let index = 0; index < 2; index++) {
    await page.getByRole('button', { name: '读取操作状态' }).click()
    await page.getByLabel('我同意本次模型分析可能产生费用').check()
    await page.getByRole('button', { name: '分析下一单元' }).click()
    await page.getByRole('button', { name: /^确认结构项 / }).click()
    await page.getByLabel('我同意本次模型分析可能产生费用').check()
    await page.getByRole('button', { name: '继续台词归属' }).click()
    await expect(page.getByRole('button', { name: '保存场景信息复核（不调用模型）' })).toBeDisabled()
    await page.getByRole('button', { name: /^确认当前归属 / }).click()
    if (index === 1) {
      const before = await (await request.get(`${api}?source_sha256=${source}`, { headers })).json()
      const sceneId = before.snapshot.candidate.story_structure.scenes[0].id
      expect(before.snapshot.candidate.story_structure.scenes[0].time_of_day).toBe('UNKNOWN')
      const beforeCalls = await calls()
      await page.getByLabel('修订场景').selectOption(sceneId)
      await expect(page.getByLabel('修订后的时间')).toHaveValue('')
      await page.getByLabel('修订后的时间').selectOption('DAY')
      await page.getByLabel('明确作为同章紧邻前段的续场（不是按地点自动继承）').check()
      await page.getByLabel('复核证据段').selectOption(before.source_spans[0].id)
      await page.getByLabel('逐字证据摘录').fill('白天，书房。')
      await page.getByLabel('修订或保留未知的理由').fill('同一房间紧邻续场，人工核对没有时间转换。')
      await expect(page.getByRole('button', { name: '保存场景信息复核（不调用模型）' })).toBeDisabled()
      await page.getByLabel('我已核对原文；若为续场，已检查中间没有时间或地点转换').check()
      await page.getByRole('button', { name: '保存场景信息复核（不调用模型）' }).click()
      await expect(page.getByText('场景信息复核记录', { exact: true })).toBeVisible()
      expect(await calls()).toEqual(beforeCalls)
      const saved = await (await request.get(`${api}?source_sha256=${source}`, { headers })).json()
      expect(saved.snapshot.candidate.story_structure.scenes[0].time_of_day).toBe('DAY')
      expect(saved.snapshot.candidate.structure_core.structure.scenes[0].time_of_day).toBe('UNKNOWN')
      const stale = await request.post(`${api}/commands`, { headers, data: {
        request_id: 'stale-metadata', source_sha256: source, expected_revision: before.revision,
        action: 'review_scene_metadata', arguments: { decision: saved.snapshot.scene_metadata_reviews[0].decision },
      } })
      expect(stale.status()).toBe(409)
      await page.reload()
      await page.getByLabel('项目 ID').fill('book'); await page.getByLabel('运行 ID').fill(run)
      await page.getByLabel('原文 SHA256').fill(source); await page.getByLabel('访问令牌').fill(token)
      await page.getByRole('button', { name: '读取操作状态' }).click()
      await page.getByText('场景信息复核记录', { exact: true }).click()
      await expect(page.getByText(/同一房间紧邻续场，人工核对没有时间转换。/)).toBeVisible()
      await expect(page.getByLabel('修订场景')).toHaveValue('')
      expect(await calls()).toEqual(beforeCalls)
    }
    await page.getByLabel('人物映射 char:book:0001').selectOption(index ? 'char:book:0001' : '__NEW__')
    await page.getByRole('button', { name: '接受本单元及人物映射' }).click()
  }
  await expect(page.getByRole('button', { name: '保存场景信息复核（不调用模型）' })).toHaveCount(0)
  await page.getByLabel('我同意本次模型分析可能产生费用').check()
  await page.getByRole('button', { name: '生成全部场景候选（短剧）' }).click()
  await expect(page.getByRole('button', { name: '下载候选 Word' })).toBeVisible()
  const saved = await (await request.get(`${api}?source_sha256=${source}`, { headers })).json()
  expect(saved.snapshot.scene_metadata_reviews).toHaveLength(1)
  expect(saved.generation_result.candidate.screenplay.scenes[1].blocks[0].text).toContain('DAY')
  expect(saved.source_spans.map((s: { original_text: string }) => s.original_text).join('\n\n')).toBe(text)
  expect(saved.snapshot.publication_allowed).toBe(false)
  expect((await calls()).length).toBe(initial.length + 6)
})

import { expect, test } from '@playwright/test'
import { readFile } from 'node:fs/promises'
import JSZip from 'jszip'

test('normal import entry + real HTTP/SQLite: two chapters, review, restore, generate and export', async ({ page, request }) => {
  const token = 'test-only-chapter-browser-token-not-production'
  const text = '第一章 书房\n\n苏晚说：“我记住了。”\n\n第二章 庭院\n\n苏晚说：“我记住了。”'
  const formalWrites: string[] = [], experimentRequests: string[] = []
  const beforeCalls = (await (await request.get('http://127.0.0.1:8001/health')).json()).calls.length
  await page.route(url => url.pathname.startsWith('/api/'), async route => {
    if (route.request().method() !== 'GET') formalWrites.push(route.request().url())
    if (new URL(route.request().url()).pathname === '/api/projects') return route.fulfill({ json: [{
      id: 'book', name: '合成跨章入口项目', target_format: 'short_drama', status: 'DRAFT', current_version: 1,
    }] })
    return route.fulfill({ status: 404, json: { detail: 'TEST_ONLY: unexpected formal API' } })
  })
  page.on('request', request => {
    if (request.url().includes('/experimental/chapters/')) experimentRequests.push(request.url())
  })
  await page.goto('/projects')
  await page.getByText('合成跨章入口项目', { exact: true }).click()
  await page.getByPlaceholder('在此粘贴小说文本…').fill(text)
  await page.getByRole('button', { name: '打开跨章工作区' }).click()
  await expect(page.getByLabel('项目 ID')).toHaveValue('book')
  await expect(page.getByLabel('项目 ID')).toHaveAttribute('readonly', '')
  await expect(page.getByLabel('小说原文')).toHaveValue(text)
  expect(experimentRequests).toEqual([])
  await page.getByLabel('运行 ID').fill('run:browser')
  await page.getByLabel('访问令牌').fill(token)
  await page.getByRole('button', { name: '保存原文（不调用模型）' }).click()
  await expect(page.getByRole('status')).toContainText('识别到 2 章')
  const source = await page.getByLabel('原文 SHA256').inputValue()
  for (let index = 0; index < 2; index++) {
    await page.getByRole('button', { name: '读取操作状态' }).click()
    await expect(page.getByRole('button', { name: '分析下一章' })).toBeDisabled()
    await page.getByLabel('我同意本次模型分析可能产生费用').check()
    await page.getByRole('button', { name: '分析下一章' }).click()
    const confirm = page.getByRole('button', { name: /^确认结构项 / })
    await expect(confirm).toBeEnabled()
    await expect(page.getByRole('button', { name: '继续台词归属' })).toBeDisabled()
    await confirm.click()
    await expect(confirm).toHaveCount(0)
    await page.getByLabel('我同意本次模型分析可能产生费用').check()
    await page.getByRole('button', { name: '继续台词归属' }).click()
    await expect(page.getByRole('button', { name: '接受本章及人物映射' })).toBeDisabled()
    await page.getByRole('button', { name: /^确认当前归属 / }).click()
    await expect(page.getByRole('button', { name: /^确认当前归属 / })).toHaveCount(0)
    await page.getByLabel('人物映射 char:book:0001').selectOption(index === 0 ? '__NEW__' : 'char:book:0001')
    await page.getByRole('button', { name: '接受本章及人物映射' }).click()
    await expect(page.getByText(`已接受 ${index + 1} / 2 章`, { exact: false })).toBeVisible()
    if (index === 0) {
      await page.reload()
      await page.getByRole('button', { name: '打开跨章工作区' }).click()
      await expect(page.getByLabel('访问令牌')).toHaveValue('')
      await page.getByLabel('运行 ID').fill('run:browser')
      await page.getByLabel('原文 SHA256').fill(source)
      await page.getByLabel('访问令牌').fill(token)
    }
  }
  await expect(page.getByText('全部章节已接受；尚未生成或发布剧本。')).toBeVisible()
  const persisted = await request.get(`http://127.0.0.1:8001/experimental/chapters/book/run:browser?source_sha256=${source}`,
    { headers: { 'X-Chapter-Token': token } })
  expect(persisted.ok()).toBeTruthy()
  const data = await persisted.json()
  expect(data.snapshot.accepted_structure.characters).toHaveLength(1)
  expect(data.snapshot.accepted_structure.scenes).toHaveLength(2)
  expect(data.snapshot.publication_allowed).toBe(false)
  expect(data.source_spans.length).toBeGreaterThan(0)
  expect((await (await request.get('http://127.0.0.1:8001/health')).json()).calls)
    .toHaveLength(beforeCalls + 4)
  await expect(page.getByRole('button', { name: '生成全部场景候选（短剧）' })).toBeDisabled()
  await page.getByLabel('我同意本次模型分析可能产生费用').check()
  await page.getByRole('button', { name: '生成全部场景候选（短剧）' }).click()
  await expect(page.getByText('候选已生成并保存；未正式发布。可刷新后重新读取。')).toBeVisible()
  await page.getByRole('button', { name: /关闭工作区/ }).click()
  await page.getByRole('button', { name: '继续本页跨章运行' }).click()
  await expect(page.getByLabel('运行 ID')).toHaveValue('run:browser')
  await expect(page.getByLabel('原文 SHA256')).toHaveValue(source)
  await expect(page.getByLabel('访问令牌')).toHaveValue('')
  await page.getByLabel('访问令牌').fill(token)
  await page.getByRole('button', { name: '读取操作状态' }).click()
  await expect(page.getByText('候选已生成并保存；未正式发布。可刷新后重新读取。')).toBeVisible()
  await expect(page.getByRole('button', { name: '生成全部场景候选（短剧）' })).toHaveCount(0)
  const generated = await (await request.get(`http://127.0.0.1:8001/experimental/chapters/book/run:browser?source_sha256=${source}`,
    { headers: { 'X-Chapter-Token': token } })).json()
  expect(generated.generation_result.candidate.screenplay.scenes).toHaveLength(2)
  expect(generated.generation_result.candidate.rolebooks).toHaveLength(1)
  const quality = page.getByRole('region', { name: '台词质量只读复核' })
  await expect(quality.getByText('尚未读取评分；不代表已评分或已通过。')).toBeVisible()
  await quality.getByRole('button', { name: '读取已保存评分' }).click()
  await expect(quality.getByRole('status')).toHaveText('未评分')
  await expect(quality.getByText('硬约束检查')).toHaveCount(0)
  const afterQuality = await (await request.get(`http://127.0.0.1:8001/experimental/chapters/book/run:browser?source_sha256=${source}`,
    { headers: { 'X-Chapter-Token': token } })).json()
  expect(afterQuality).toEqual(generated)
  expect((await (await request.get('http://127.0.0.1:8001/health')).json()).calls).toHaveLength(beforeCalls + 6)
  const reader = page.getByRole('region', { name: '候选阅读与导出' })
  await expect(reader.getByRole('heading', { name: '改编剧本（实验候选）' })).toBeVisible()
  for (const role of ['', 'char:book:0001']) {
    await page.getByLabel('阅读范围').selectOption(role)
    const downloading = page.waitForEvent('download')
    await page.getByRole('button', { name: '下载候选 Word' }).click()
    const file = await downloading
    expect(file.suggestedFilename()).toMatch(/\.docx$/)
    const zip = await JSZip.loadAsync(await readFile((await file.path())!))
    const xml = await zip.file('word/document.xml')!.async('string')
    expect(xml).toContain('我记住了。')
    expect(xml).toContain('第 2 场')
    expect(xml).toContain(source)
    expect(xml).toContain('不是正式发布产物')
  }
  const downloading = page.waitForEvent('download')
  await page.getByRole('button', { name: '下载完整候选 JSON' }).click()
  const file = await downloading
  const exported = JSON.parse(await readFile((await file.path())!, 'utf8'))
  expect(exported.published).toBe(false)
  expect(exported.candidate.screenplay.scenes).toHaveLength(2)
  // Synthetic local diagnostic: must not upload, call the provider, or alter candidate state.
  const requestsBeforeImport = experimentRequests.length
  const scene = exported.candidate.screenplay.scenes[0]
  const speakers = new Map<string, string>()
  const lines = scene.blocks.filter((b: { block_type: string }) => b.block_type === 'DIALOGUE')
    .map((b: { speaker_id: string; text: string }, i: number) => {
      if (!speakers.has(b.speaker_id)) speakers.set(b.speaker_id, `P${speakers.size + 1}`)
      return { line_id: `L${String(i + 1).padStart(4, '0')}`, speaker: speakers.get(b.speaker_id), text: b.text }
    })
  const entry = { identity: { run_id: 'run:browser', artifact_id: exported.candidate.screenplay.id, scene_id: scene.id }, payload: { lines } }
  const local = { kind: 'OFFLINE_READ_ONLY_DIALOGUE_REVIEW', read_only: true, model_calls: 0,
    decision: 'KEEP_ORIGINAL', applied: false, published: false, semantic_fidelity_certified: false,
    quality_improvement_established: false, provenance: { report: 'synthetic-browser-test' },
    cases: [{ case_id: '<script>test</script>', candidates: { original: entry, proposed: entry } }] }
  await page.getByLabel('选择离线诊断 JSON').setInputFiles({ name: 'review.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(local)) })
  await expect(page.getByText(/候选身份及台词匹配：原稿、改稿/)).toBeVisible()
  const localRegion = page.getByRole('region', { name: '离线台词诊断来源核对' })
  await expect(localRegion.locator('button, a, script')).toHaveCount(0)
  const single = { ...local, cases: undefined, kind: 'OFFLINE_SINGLE_CANDIDATE_DIAGNOSTIC_REVIEW',
    candidate: { ...entry, identity: { ...entry.identity, source_scene_id: scene.source_scene_id },
      original_line_identity: scene.blocks.filter((b: { block_type: string }) => b.block_type === 'DIALOGUE')
        .map((b: { line_id: string; speaker_id: string; text: string }) => ({ line_id: b.line_id, speaker_id: b.speaker_id, text: b.text })) },
    source: {}, diagnostic: { kind: 'SAVED_CHAPTER_SINGLE_SCENE_DIAGNOSTIC_V1', screenplay_scene_id: scene.id,
      source_scene_id: scene.source_scene_id, published: false, applied: false, automatic_publication_allowed: false, decision: 'KEEP_ORIGINAL' } }
  await page.getByLabel('选择离线诊断 JSON').setInputFiles({ name: 'review.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(single)) })
  await expect(page.getByText('单候选诊断（不是原稿/改稿比较）')).toBeVisible()
  await expect(page.getByText(/候选身份及台词匹配：已保存候选/)).toBeVisible()
  single.candidate.original_line_identity[0].speaker_id = 'other-person'
  await page.getByLabel('选择离线诊断 JSON').setInputFiles({ name: 'review.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(single)) })
  await expect(page.getByText(/不属于当前候选或台词不一致/)).toBeVisible()
  entry.identity.run_id = 'other-run'
  await page.getByLabel('选择离线诊断 JSON').setInputFiles({ name: 'review.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(local)) })
  await expect(page.getByText(/不属于当前候选或台词不一致/)).toBeVisible()
  expect(experimentRequests.length).toBe(requestsBeforeImport)
  expect((await (await request.get('http://127.0.0.1:8001/health')).json()).calls).toHaveLength(beforeCalls + 6)
  expect(formalWrites).toEqual([])
  expect(page.url()).not.toContain('run:browser')
  expect(await page.evaluate(() => JSON.stringify([window.history.state, { ...localStorage }, { ...sessionStorage }]))).not.toContain(token)
})

test('a second client changing the revision disables stale browser review without model retry', async ({ page, request }) => {
  const token = 'test-only-chapter-browser-token-not-production'
  const base = 'http://127.0.0.1:8001/experimental/chapters/book/run:stale-browser'
  const headers = { 'X-Chapter-Token': token }
  const imported = await request.put(base + '/source-text', { headers,
    data: { request_id: 'seed', text: '苏晚说：“我记住了。”' } })
  expect(imported.ok()).toBeTruthy()
  const source = (await imported.json()).snapshot.source_sha256
  const beforeCalls = (await (await request.get('http://127.0.0.1:8001/health')).json()).calls.length
  await page.goto('/chapter-experiment')
  await page.getByLabel('项目 ID').fill('book')
  await page.getByLabel('运行 ID').fill('run:stale-browser')
  await page.getByLabel('访问令牌').fill(token)
  await page.getByLabel('原文 SHA256').fill(source)
  await page.getByRole('button', { name: '读取操作状态' }).click()
  await page.getByLabel('我同意本次模型分析可能产生费用').check()
  await page.getByRole('button', { name: '分析下一章' }).click()
  const confirm = page.getByRole('button', { name: /^确认结构项 / })
  await expect(confirm).toBeEnabled()
  const current = await (await request.get(base + `?source_sha256=${source}`, { headers })).json()
  const other = await request.post(base + '/commands', { headers, data: {
    request_id: 'other-client', expected_revision: current.revision, source_sha256: source,
    action: 'review_structure', arguments: { review_id: current.snapshot.candidate.pending_review_ids[0] },
  } })
  expect((await other.json()).status).toBe('SUCCEEDED')
  await confirm.click()
  await expect(page.getByText('版本、占用或请求冲突：请重新读取，禁止自动重试。')).toBeVisible()
  await expect(confirm).toHaveCount(0)
  await expect(page.getByRole('button', { name: '继续台词归属' })).toHaveCount(0)
  expect((await (await request.get('http://127.0.0.1:8001/health')).json()).calls.length).toBe(beforeCalls + 1)
  await page.getByRole('button', { name: '读取操作状态' }).click()
  await expect(page.getByRole('button', { name: '继续台词归属' })).toBeDisabled()
})

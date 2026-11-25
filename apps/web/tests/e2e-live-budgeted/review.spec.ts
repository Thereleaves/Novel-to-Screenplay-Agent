import { expect, test } from '@playwright/test'
import fs from 'node:fs/promises'
import path from 'node:path'
import { createHash } from 'node:crypto'
import JSZip from 'jszip'

test('frozen real analysis -> explicit browser beat review -> live generation -> export', async ({ page, request }) => {
  const health = await (await request.get('http://127.0.0.1:8001/health')).json()
  const trial = process.env.LIVE_BUDGETED_TRIAL ?? 'v013'
  const successor = trial === 'v014' || trial === 'v015'
  const evidenceDir = successor ? path.resolve(process.cwd(), `../../data/real_acceptance/borrowed-${trial}-browser-20261117`) : null
  if (successor) {
    expect(health.prompt_version).toBe(trial === 'v015' ? 'v0.1.15' : 'v0.1.14')
    expect(health.content_contract).toBe(trial === 'v015' ? 'screenplay-content-v6-registered-participant-alias'
      : 'screenplay-content-v5-registered-recipient-alias')
    expect(health.starting_attempts).toBe(trial === 'v015' ? 159 : 154)
    expect(health.max_total_attempts).toBe(trial === 'v015' ? 167 : 162)
    expect(health.budget.accounted_cny).toBe(trial === 'v015' ? 4.745868 : 4.586386)
  }
  const exports: { file: string, sha256: string }[] = []
  async function retain(file: string, content: Buffer) {
    if (evidenceDir) {
      const directory = path.join(evidenceDir, 'exports')
      await fs.mkdir(directory, { recursive: true, mode: 0o700 })
      await fs.writeFile(path.join(directory, file), content, { flag: 'wx', mode: 0o600 })
    }
    exports.push({ file, sha256: createHash('sha256').update(content).digest('hex') })
  }
  const headers = { 'X-Chapter-Token': process.env.CHAPTER_EXPERIMENT_TOKEN! }
  const url = `http://127.0.0.1:8001/experimental/chapters/${health.project_id}/${health.run_id}?source_sha256=${health.source_sha256}`
  await page.goto('/chapter-experiment')
  async function connect() {
    await page.getByLabel('项目 ID').fill(health.project_id)
    await page.getByLabel('运行 ID').fill(health.run_id)
    await page.getByLabel('原文 SHA256').fill(health.source_sha256)
    await page.getByLabel('访问令牌').fill(headers['X-Chapter-Token'])
    await page.getByRole('button', { name: '读取操作状态' }).click()
  }
  await connect()
  const d = health.decision
  await page.getByLabel('要点所属场景').selectOption(d.scene_id)
  await page.getByLabel('待修正要点').selectOption(String(d.beat_index))
  await page.getByLabel('替换原文段落').selectOption(d.span_id)
  await page.getByLabel('要点复核理由').fill(d.reason)
  await page.getByLabel('我已核对原文，确认替换此要点').check()
  await page.getByRole('button', { name: '保存要点复核（不调用模型）' }).click()
  await expect(page.getByText('本次操作已保存；未自动推进下一步。')).toBeVisible()
  const reviewed = await (await request.get(url, { headers })).json()
  expect(reviewed.snapshot.accepted_structure).toEqual(health.expected_structure)
  expect(reviewed.snapshot.scene_beat_reviews).toHaveLength(1)
  expect((await (await request.get('http://127.0.0.1:8001/health')).json()).budget).toEqual(health.budget)
  await page.reload(); await connect()
  await page.getByLabel('我同意本次模型分析可能产生费用').check()
  const response = page.waitForResponse(r => r.url().includes('/commands') && r.request().method() === 'POST', { timeout: 850000 })
  await page.getByRole('button', { name: '生成全部场景候选（短剧）' }).click()
  const generated = await (await response).json()
  expect(generated.status).toBe('SUCCEEDED')
  expect(generated.snapshot.error).toBeNull()
  await expect(page.getByText('候选已生成并保存；未正式发布。')).toBeVisible()
  const saved = await (await request.get(url, { headers })).json()
  expect(generated.snapshot.publication_allowed).toBe(false)
  const event = page.waitForEvent('download')
  await page.getByRole('button', { name: '下载完整候选 JSON' }).click()
  const download = await event
  const file = await download.path()
  expect(file).not.toBeNull()
  const jsonBytes = await fs.readFile(file!)
  const exported = JSON.parse(jsonBytes.toString('utf8'))
  expect(exported.candidate).toEqual(saved.generation_result.candidate)
  expect(exported.published).toBe(false)
  expect(exported.candidate.screenplay.scenes).toHaveLength(5)
  expect(exported.candidate.rolebooks).toHaveLength(3)
  await retain('candidate.json', jsonBytes)
  for (const [index, book] of [null, ...exported.candidate.rolebooks].entries()) {
    await page.getByLabel('阅读范围').selectOption(book?.character_id ?? '')
    const pending = page.waitForEvent('download')
    await page.getByRole('button', { name: '下载候选 Word' }).click()
    const word = await pending
    const bytes = await fs.readFile((await word.path())!)
    const zip = await JSZip.loadAsync(bytes)
    const xml = await zip.file('word/document.xml')!.async('string')
    expect(xml).toContain('未正式发布')
    const texts: string[] = book
      ? book.scenes.flatMap((s: { core: { lines: { text: string }[] } }) => s.core.lines.map(l => l.text))
      : exported.candidate.screenplay.scenes.flatMap((s: { blocks: { text: string }[] }) => s.blocks.map(b => b.text))
    for (const text of texts) expect(xml).toContain(text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;'))
    await retain(index === 0 ? 'screenplay.docx' : `rolebook-${index}.docx`, bytes)
  }
  await page.reload(); await connect()
  await expect(page.getByText('候选已生成并保存；未正式发布。')).toBeVisible()
  const final = await (await request.get(url, { headers })).json()
  expect(final.snapshot).toEqual(generated.snapshot)
  const budget = (await (await request.get('http://127.0.0.1:8001/health')).json()).budget
  expect(budget.new_attempts).toBeGreaterThanOrEqual(health.starting_attempts + 5)
  expect(budget.new_attempts).toBeLessThanOrEqual(health.max_total_attempts)
  expect(budget.accounted_cny).toBeLessThanOrEqual(10)
  if (evidenceDir) await fs.writeFile(path.join(evidenceDir, 'browser-receipt.json'), JSON.stringify({
    status: 'PASS_BROWSER_GENERATION_READBACK_AND_EXPORTS', prompt_version: health.prompt_version,
    source_sha256: health.source_sha256, revision: final.revision, scenes: 5, rolebooks: 3,
    exports, budget, published: false, human_signoff: false, windows_word_layout_verified: false,
  }, null, 2), { flag: 'wx', mode: 0o600 })
})

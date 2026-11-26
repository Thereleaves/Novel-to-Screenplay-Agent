// Real Chromium against the actual component in an isolated Vite harness.
// No backend, provider or application API simulation: this tests browser UI/export only.
import { chromium, expect } from '@playwright/test'
import { createServer } from 'vite'
import { readFile, mkdir, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createHash } from 'node:crypto'
import JSZip from 'jszip'

const root = fileURLToPath(new URL('../../../', import.meta.url))
const base = resolve(root, 'data/real_acceptance/literary-kong-yiji-cast-review-20261126')
const files = ['reading-state-v2.json', 'performance-state-v1.json', 'budget.sqlite', 'chapters.sqlite']
const hashes = async () => Object.fromEntries(await Promise.all(files.map(async name => [name,
  createHash('sha256').update(await readFile(resolve(base, name))).digest('hex')])) )
const before = await hashes()
const state = JSON.parse(await readFile(resolve(base, files[0]), 'utf8'))
const performance = JSON.parse(await readFile(resolve(base, files[1]), 'utf8'))
const out = resolve(root, `data/real_acceptance/performance-web-${Date.now()}`)
await mkdir(out, { mode: 0o700 })
const vite = await createServer({ server: { host: '127.0.0.1', port: 0 }, plugins: [{
  name: 'isolated-performance-acceptance',
  configureServer(server) {
    server.middlewares.use('/__acceptance_state', (req, res) => {
      if (req.method !== 'GET') { res.statusCode = 405; res.end(); return }
      res.setHeader('Content-Type', 'application/json'); res.end(JSON.stringify(state))
    })
    server.middlewares.use('/__acceptance', async (_req, res) => {
      const html = await server.transformIndexHtml('/__acceptance', '<html><body><div id="root"></div><script type="module" src="/virtual-performance-entry.jsx"></script></body></html>')
      res.setHeader('Content-Type', 'text/html'); res.end(html)
    })
  },
  resolveId(id) { if (id === '/virtual-performance-entry.jsx') return '\0performance-entry.jsx' },
  load(id) { if (id === '\0performance-entry.jsx') return `
    import React from 'react'; import {createRoot} from 'react-dom/client';
    import View from '/src/components/ChapterCandidateView.tsx';
    const state = await (await fetch('/__acceptance_state')).json();
    createRoot(document.getElementById('root')).render(React.createElement(View, {state}));` },
}] })
let browser
const errors = [], blocked = [], checks = []
try {
  await vite.listen()
  const origin = `http://127.0.0.1:${vite.httpServer.address().port}`
  browser = await chromium.launch({ headless: true })
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } })
  page.on('pageerror', error => errors.push(error.message))
  await page.route('**/*', route => {
    const request = route.request()
    if (new URL(request.url()).origin !== origin || request.method() !== 'GET') {
      blocked.push({ url: request.url(), method: request.method() }); return route.abort()
    }
    return route.continue()
  })
  const paragraphs = async bytes => {
    const zip = await JSZip.loadAsync(bytes)
    const xml = await zip.file('word/document.xml').async('string')
    return page.evaluate(xml => {
      const doc = new DOMParser().parseFromString(xml, 'application/xml')
      const ns = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
      return [...doc.getElementsByTagNameNS(ns, 'p')].map(p =>
        [...p.getElementsByTagNameNS(ns, 't')].map(t => t.textContent).join(''))
    }, xml)
  }
  const download = async (button, name) => {
    const pending = page.waitForEvent('download')
    await page.getByText(button, { exact: true }).click()
    const item = await pending
    expect(await item.failure()).toBeNull()
    await item.saveAs(resolve(out, name))
    return { bytes: await readFile(resolve(out, name)), name: item.suggestedFilename() }
  }
  const upload = value => page.getByLabel('导入表演稿复核 JSON').setInputFiles({
    name: 'review.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(value)),
  })
  await page.goto(`${origin}/__acceptance`)
  await expect(page.getByLabel('稿件模式')).toHaveValue('reading')
  await page.getByLabel('稿件模式').selectOption('performance')
  await expect(page.getByRole('alert')).toContainText('禁止导出')
  await expect(page.getByText('下载候选 Word', { exact: true })).toBeDisabled()
  checks.push('missing_review_blocks_word')
  for (const damage of ['revision', 'source', 'quote']) {
    const invalid = structuredClone(performance.performance_review)
    if (damage === 'revision') invalid.revision++
    if (damage === 'source') invalid.source_sha256 = '0'.repeat(64)
    if (damage === 'quote') invalid.actions[0].citations[0].quote = '这不是原文'
    await upload(invalid)
    await expect(page.getByRole('status')).toContainText('禁止导出')
    await expect(page.getByLabel('稿件模式')).toHaveValue('reading')
    checks.push(`reject_${damage}`)
  }
  // Other fields in a full file must not replace the actual candidate.
  await upload({ ...performance, generation_result: 'untrusted replacement' })
  await expect(page.getByLabel('稿件模式')).toHaveValue('performance')
  for (const [id, name] of [['', '孔乙己-表演稿.docx'],
    ['char:literary-kong-yiji:0001', '孔乙己-角色表演稿.docx'],
    ['char:literary-kong-yiji:0002', '小伙计-角色表演稿.docx']]) {
    await page.getByLabel('阅读范围').selectOption(id)
    const result = await download('下载候选 Word', name)
    expect(result.name).toContain('表演稿')
    expect(await paragraphs(result.bytes)).toEqual(await paragraphs(await readFile(resolve(base, 'word-performance-v1', name))))
    checks.push(`accepted_docx_paragraphs_match:${name}`)
  }
  const json = await download('下载完整候选 JSON', 'candidate.json')
  const { candidateJson } = await vite.ssrLoadModule('/src/utils/chapterCandidate.ts')
  expect(JSON.parse(json.bytes.toString())).toEqual(JSON.parse(candidateJson(state)))
  checks.push('json_remains_original')
  await page.getByLabel('稿件模式').selectOption('reading')
  await page.getByLabel('阅读范围').selectOption('')
  const reading = await download('下载候选 Word', 'reading.docx')
  expect(reading.name).toContain('阅读稿')
  expect(await paragraphs(reading.bytes)).toEqual(await paragraphs(await readFile(resolve(base, 'word-reading-v2/孔乙己-剧本阅读稿.docx'))))
  checks.push('reading_unchanged')
  await page.getByLabel('稿件模式').selectOption('performance')
  await page.screenshot({ path: resolve(out, 'desktop.png'), fullPage: true })
  await page.setViewportSize({ width: 390, height: 844 })
  await expect(page.getByLabel('稿件模式')).toBeVisible()
  await page.screenshot({ path: resolve(out, 'mobile.png'), fullPage: true })
  await page.getByText('清除本地表演复核', { exact: true }).click()
  await page.getByLabel('稿件模式').selectOption('performance')
  await expect(page.getByText('下载候选 Word', { exact: true })).toBeDisabled()
  await upload(performance.performance_review)
  await expect(page.getByLabel('稿件模式')).toHaveValue('performance')
  await page.reload()
  await expect(page.getByLabel('稿件模式')).toHaveValue('reading')
  await page.getByLabel('稿件模式').selectOption('performance')
  await expect(page.getByText('下载候选 Word', { exact: true })).toBeDisabled()
  checks.push('clear_and_refresh_remove_import')
  expect(errors).toEqual([]); expect(blocked).toEqual([])
  expect(await hashes()).toEqual(before)
  await writeFile(resolve(out, 'receipt.json'), JSON.stringify({ status: 'PASS', checks,
    scope: 'Real Chromium + actual component in isolated Vite harness; not backend E2E or Windows visual certification',
    model_calls: 0, server_writes: 0, page_errors: errors, blocked_requests: blocked,
    original_sha256_unchanged: before }, null, 2), { flag: 'wx', mode: 0o600 })
  console.log(JSON.stringify({ status: 'PASS', output: out, checks }))
} finally { await browser?.close(); await vite.close() }

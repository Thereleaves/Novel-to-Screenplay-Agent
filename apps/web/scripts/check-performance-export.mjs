// Real Chromium against the actual component in an isolated Vite harness.
// No backend, provider or application API simulation: this tests browser UI/export only.
import { chromium, expect } from '@playwright/test'
import { createServer } from 'vite'
import { readFile, mkdir, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createHash } from 'node:crypto'
import JSZip from 'jszip'
import { spawn } from 'node:child_process'
import { randomBytes } from 'node:crypto'
import { createServer as createNetServer } from 'node:net'

const root = fileURLToPath(new URL('../../../', import.meta.url))
const base = resolve(root, 'data/real_acceptance/literary-kong-yiji-cast-review-20261126')
const files = ['reading-state-v2.json', 'performance-state-v1.json', 'budget.sqlite', 'chapters.sqlite']
const hashes = async () => Object.fromEntries(await Promise.all(files.map(async name => [name,
  createHash('sha256').update(await readFile(resolve(base, name))).digest('hex')])) )
const before = await hashes()
let state = JSON.parse(await readFile(resolve(base, files[0]), 'utf8'))
const backendMode = process.argv.includes('--backend')
if (backendMode && !process.env.PYTHON) throw new Error('Explicit project PYTHON required')
const token = randomBytes(32).toString('hex')
let backend
const performance = JSON.parse(await readFile(resolve(base, files[1]), 'utf8'))
const out = resolve(root, `data/real_acceptance/performance-web-${Date.now()}`)
await mkdir(out, { mode: 0o700 })
const vite = await createServer({ define: { 'import.meta.env.VITE_CHAPTER_EXPERIMENT': '"true"' },
  server: { host: '127.0.0.1', port: 0, proxy: backendMode ? {
    '/experimental/chapters': { target: 'http://127.0.0.1:8001', changeOrigin: true },
  } : {} }, plugins: [{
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
  if (backendMode) {
    // Refuse to connect to or terminate an unrelated service already using this port.
    const probe = createNetServer()
    await new Promise((ok, fail) => { probe.once('error', fail); probe.listen(8001, '127.0.0.1', ok) })
    await new Promise(ok => probe.close(ok))
    backend = spawn(process.env.PYTHON, ['-m', 'scripts.serve_chapter_readback', '--execute', '--workdir', base], {
      cwd: root, env: { ...process.env, CHAPTER_EXPERIMENT_TOKEN: token }, stdio: ['ignore', 'ignore', 'inherit'],
    })
    const path = `/experimental/chapters/${encodeURIComponent(state.snapshot.project_id)}/${encodeURIComponent(state.snapshot.run_id)}`
    const url = `http://127.0.0.1:8001${path}?source_sha256=${state.snapshot.source_sha256}`
    let response
    for (let i = 0; i < 100; i++) {
      if (backend.exitCode !== null) throw new Error('Read-only backend exited')
      try { response = await fetch(url, { headers: { 'X-Chapter-Token': token } }); break } catch { /* startup */ }
      await new Promise(ok => setTimeout(ok, 100))
    }
    expect(response?.status).toBe(200)
    const actual = await response.json()
    expect(actual.generation_result).toEqual(state.generation_result)
    expect(actual.revision).toBe(state.revision)
    state = actual
    expect((await fetch(url)).status).toBe(401)
    expect((await fetch(`http://127.0.0.1:8001${path}/commands`, {
      method: 'POST', headers: { 'X-Chapter-Token': token, 'Content-Type': 'application/json' }, body: '{}',
    })).status).toBe(403)
    checks.push('real_database_readback', 'unauthorized_401', 'writes_403')
  }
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
  const connect = async () => {
    await page.getByLabel('项目 ID', { exact: true }).fill(state.snapshot.project_id)
    await page.getByLabel('运行 ID', { exact: true }).fill(state.snapshot.run_id)
    await page.getByLabel('原文 SHA256', { exact: true }).fill(state.snapshot.source_sha256)
    await page.getByLabel('访问令牌', { exact: true }).fill(token)
    await page.getByRole('button', { name: '读取操作状态', exact: true }).click()
  }
  await page.goto(`${origin}/${backendMode ? 'chapter-experiment' : '__acceptance'}`)
  if (backendMode) await connect()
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
    await expect(page.getByRole('region', { name: '候选阅读与导出' }).getByRole('status')).toContainText('禁止导出')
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
    const content = await paragraphs(result.bytes)
    const accepted = await paragraphs(await readFile(resolve(base, 'word-performance-v1', name)))
    const body = rows => rows.slice(0, rows.indexOf('附录：表演改编说明'))
    // DB has no local reading_review attachment; never inject it into backend responses.
    expect(backendMode ? body(content) : content).toEqual(backendMode ? body(accepted) : accepted)
    expect(content.some(p => p.includes('SOURCE_ORDER_PARTIAL'))).toBe(true)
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
  const { chapterCandidateDocx } = await vite.ssrLoadModule('/src/utils/chapterCandidateDocx.ts')
  const expectedReading = backendMode ? Buffer.from(await (await chapterCandidateDocx(state)).arrayBuffer())
    : await readFile(resolve(base, 'word-reading-v2/孔乙己-剧本阅读稿.docx'))
  expect(await paragraphs(reading.bytes)).toEqual(await paragraphs(expectedReading))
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
  if (backendMode) await connect()
  await expect(page.getByLabel('稿件模式')).toHaveValue('reading')
  await page.getByLabel('稿件模式').selectOption('performance')
  await expect(page.getByText('下载候选 Word', { exact: true })).toBeDisabled()
  checks.push('clear_and_refresh_remove_import')
  expect(errors).toEqual([]); expect(blocked).toEqual([])
  expect(await hashes()).toEqual(before)
  await writeFile(resolve(out, 'receipt.json'), JSON.stringify({ status: 'PASS', checks,
    scope: backendMode ? 'Actual application route + real read-only API + saved database; not new generation or Windows certification'
      : 'Real Chromium + actual component in isolated Vite harness; not backend E2E or Windows visual certification',
    model_calls: 0, server_writes: 0, page_errors: errors, blocked_requests: blocked,
    original_sha256_unchanged: before }, null, 2), { flag: 'wx', mode: 0o600 })
  console.log(JSON.stringify({ status: 'PASS', output: out, checks }))
} finally {
  await browser?.close(); await vite.close()
  if (backend && backend.exitCode === null) await new Promise(ok => { backend.once('exit', ok); backend.kill('SIGTERM') })
}

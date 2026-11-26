// Bounded, offline browser acceptance of the fresh 2026-11-25 real candidate and its separate scope note.
// Requires PYTHON pointing to the project environment; no model provider is configured.
import { spawn } from 'node:child_process'
import process from 'node:process'
import { createHash, randomBytes } from 'node:crypto'
import { readFile, mkdir, writeFile, chmod } from 'node:fs/promises'
import { createServer } from 'node:net'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import { chromium, expect } from '@playwright/test'
import JSZip from 'jszip'

const root = fileURLToPath(new URL('../../../', import.meta.url))
const db = 'data/real_acceptance/fresh-workflow-20261125-relay-fix/chapters.sqlite'
const trialDir = 'data/real_acceptance/fresh-quality-20261125'
const files = [db, ...['manifest.json','result.json','raw-1.json','raw-2.json','raw-3.json','budget.sqlite']
  .map(n => `${trialDir}/${n}`), 'data/real_acceptance/fresh-quality-review-20261125/review.json']
const hashes = async () => Object.fromEntries(await Promise.all(files.map(async path =>
  [path, createHash('sha256').update(await readFile(resolve(root, path))).digest('hex')])) )
const before = await hashes()
expect(before[db]).toBe('e933155138f008b3a7417b1e2795d4f95511258b315e68395cfc618311749793')

if (!process.env.PYTHON) throw new Error('Set PYTHON to the project Python executable')
for (const port of [8001, 15174]) {
  await new Promise((ok, fail) => {
    const server = createServer()
    server.once('error', fail)
    server.listen(port, '127.0.0.1', () => server.close(ok))
  })
}
const out = resolve(root, `data/real_acceptance/quality-workbench-browser-${Date.now()}`)
await mkdir(out, { mode: 0o700 })
const token = randomBytes(32).toString('hex')
const children = []
let browser
const start = (command, args, options) => {
  const child = spawn(command, args, { stdio: 'ignore', ...options })
  child.on('error', () => {})
  children.push(child)
  return child
}
async function ready(url, child) {
  for (let i = 0; i < 100; i++) {
    if (child.exitCode !== null || child.signalCode !== null) throw new Error('Server exited before ready')
    try { await fetch(url); return } catch { /* bounded startup retry */ }
    await new Promise(ok => setTimeout(ok, 200))
  }
  throw new Error('Server startup timeout')
}
try {
  const api = start(process.env.PYTHON, ['-m', 'scripts.serve_fresh_quality', '--execute', '--port', '8001',
    ...(process.argv.includes('--saved-readback') ? ['--saved-readback'] : [])],
    { cwd: root, env: { ...process.env, CHAPTER_ACCESS_TOKEN: token } })
  await ready('http://127.0.0.1:8001/', api)
  const web = start(process.execPath, ['node_modules/vite/bin/vite.js', '--host', '127.0.0.1', '--port', '15174', '--strictPort'],
    { cwd: resolve(root, 'apps/web'), env: { ...process.env, VITE_CHAPTER_EXPERIMENT: 'true' } })
  await ready('http://127.0.0.1:15174/', web)
  browser = await chromium.launch({ headless: true })
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } })
  const requests = [], writes = [], errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.route('**/*', route => {
    const request = route.request(), url = new URL(request.url())
    if (url.pathname.startsWith('/experimental/')) requests.push(request.method())
    if (!['GET', 'HEAD'].includes(request.method())) writes.push(request.method())
    if (url.hostname !== '127.0.0.1' || !['GET', 'HEAD'].includes(request.method())) return route.abort()
    if (url.pathname.startsWith('/api/')) return route.fulfill({ status: 200, json: [] })
    return route.continue()
  })
  await page.goto('http://127.0.0.1:15174/chapter-experiment')
  for (const [label, value] of [ ['项目 ID', 'fresh-archive'],
    ['运行 ID', 'run:fresh-archive:20261117'],
    ['原文 SHA256', '89eb2e2e5c3e94df41aeec100fad189f043af23146b05cb8169cafbdd9eebc19'],
    ['访问令牌', token]]) await page.getByLabel(label, { exact: true }).fill(value)
  const stateResponse = page.waitForResponse(response => {
    const path = new URL(response.url()).pathname
    return path.startsWith('/experimental/chapters/') && !path.endsWith('/diagnostic')
  })
  await page.getByRole('button', { name: '读取操作状态', exact: true }).click()
  const state = await (await stateResponse).json()
  expect(state.revision).toBe(8)
  expect(state.generation_result.candidate.screenplay.scenes).toHaveLength(4)
  // Real browser downloads from the read-only candidate; never replace frozen exports.
  const reading = page.getByRole('region', { name: '候选阅读与导出' })
  const exported = []
  for (const [role, filename] of [['', 'screenplay.docx'],
    ...state.generation_result.candidate.rolebooks.map((book, i) => [book.character_id, `rolebook-${i + 1}.docx`])]) {
    await reading.getByLabel('阅读范围').selectOption(role)
    const pending = page.waitForEvent('download')
    await reading.getByRole('button', { name: '下载候选 Word', exact: true }).click()
    const download = await pending, path = resolve(out, filename)
    await download.saveAs(path)
    await chmod(path, 0o600)
    const bytes = await readFile(path), zip = await JSZip.loadAsync(bytes)
    const xml = await zip.file('word/document.xml').async('string')
    expect(xml).toContain('校验摘要')
    expect(xml).toContain('技术明细')
    expect(xml).toContain('原始说明：')
    expect(xml).toContain('SOURCE_ORDER_PARTIAL')
    if (!role) {
      expect(xml).toContain('江岚（对沈禾）')
      expect(xml).not.toContain('江岚对沈禾说：')
    }
    const lines = state.generation_result.candidate.screenplay.scenes.flatMap(s => s.blocks)
      .filter(b => b.block_type === 'DIALOGUE' && (!role || b.speaker_id === role))
    for (const line of lines) expect(xml).toContain(line.text)
    exported.push({ file: filename, sha256: createHash('sha256').update(bytes).digest('hex') })
  }
  await reading.getByLabel('阅读范围').selectOption('')
  const region = page.getByRole('region', { name: '台词质量只读复核' })
  const responsePromise = page.waitForResponse(r => new URL(r.url()).pathname.endsWith('/quality'))
  await region.getByRole('button', { name: '读取已保存评分' }).click()
  const response = await responsePromise
  expect(response.status()).toBe(200)
  const quality = await response.json()
  expect(quality.reports).toHaveLength(3)
  expect(quality.no_dialogue_scene_ids).toHaveLength(1)
  expect(quality.unassessed_scene_ids).toEqual([])
  expect(quality.review_findings.flatMap(r => r.findings)).toHaveLength(3)
  await expect(region).toContainText('已读取所有场景评分，仍需人工复核')
  await expect(region).toContainText('scene:fresh-archive:0002')
  await expect(region).toContainText('虽将原文叙述转为对白')
  await expect(region).toContainText('该理由事实错误')
  await expect(region.getByRole('region', { name: '绑定的复核异议' })).toHaveCount(2)
  await expect(region.getByRole('heading', { name: /^场景：/ })).toHaveCount(3)
  await expect(region.locator('button')).toHaveCount(1)
  for (const width of [1280, 390]) {
    await page.setViewportSize({ width, height: 900 })
    await region.scrollIntoViewIfNeeded()
    await page.screenshot({ path: resolve(out, `quality-${width}.png`) })
    await chmod(resolve(out, `quality-${width}.png`), 0o600)
  }
  await page.getByLabel('运行 ID', { exact: true }).fill('other-run')
  await expect(region.getByText('虽将原文叙述转为对白', { exact: true })).toHaveCount(0)
  expect(writes).toEqual([])
  expect(errors).toEqual([])
  expect(await hashes()).toEqual(before)
  await writeFile(resolve(out, 'receipt.json'), JSON.stringify({
    status: 'REAL_QUALITY_WORKBENCH_BROWSER_PASS', model_calls: 0,
    verification_mode: process.argv.includes('--saved-readback') ? 'saved-readback' : 'frozen-replay',
    project_navigation_only_stub: true, real_quality_http: true, run_change_clears_report: true,
    scored_scenes: 3, no_dialogue_scenes: 1, agent_findings: 3, candidate_revision: state.revision,
    browser_writes: writes, page_errors: errors, evidence_sha256_unchanged: before,
    reading_copy_exports: exported,
    applied: false, published: false, quality_accepted: false,
    limits: ['Automated Chromium; not Windows or human semantic acceptance'],
  }, null, 2), { mode: 0o600, flag: 'wx' })
  console.log(JSON.stringify({ status: 'PASS', output: out }))

} finally {
  await browser?.close()
  for (const child of children.reverse()) {
    if (child.exitCode !== null || child.signalCode !== null) continue
    child.kill('SIGTERM')
    await new Promise(ok => {
      const timer = setTimeout(() => { child.kill('SIGKILL'); ok() }, 3000)
      child.once('exit', () => { clearTimeout(timer); ok() })
    })
  }
  expect(await hashes()).toEqual(before)
}

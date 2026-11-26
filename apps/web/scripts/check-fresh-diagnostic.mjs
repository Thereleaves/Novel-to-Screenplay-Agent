// Bounded, offline browser acceptance of the fresh 2026-11-25 real candidate and its separate scope note.
// Requires PYTHON pointing to the project environment; no model provider is configured.
import { spawn } from 'node:child_process'
import process from 'node:process'
import { Buffer } from 'node:buffer'
import { createHash, randomBytes } from 'node:crypto'
import { readFile, mkdir, writeFile, chmod } from 'node:fs/promises'
import { createServer } from 'node:net'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { resolve } from 'node:path'
import { chromium, expect } from '@playwright/test'

const root = fileURLToPath(new URL('../../../', import.meta.url))
const db = 'data/real_acceptance/fresh-workflow-20261125-relay-fix/chapters.sqlite'
const report = 'data/real_acceptance/fresh-candidate-scope-view-20261125/review.json'
const evidence = ['budget.sqlite', 'raw-source.json', 'manifest.json', 'raw-candidate.json', 'result.json']
  .map(name => `data/real_acceptance/fresh-candidate-diagnostic-20261125/${name}`)
const scopeFiles = ['scope.json', 'review.html', 'receipt.json'].map(name => `data/real_acceptance/fresh-candidate-scope-view-20261125/${name}`)
const files = [db, report, ...evidence, ...scopeFiles]
const hashes = async () => Object.fromEntries(await Promise.all(files.map(async path =>
  [path, createHash('sha256').update(await readFile(resolve(root, path))).digest('hex')])) )
const before = await hashes()
expect(before[db]).toBe('e933155138f008b3a7417b1e2795d4f95511258b315e68395cfc618311749793')
expect(before[report]).toBe('416661180678eb57b70d6531391091b14b8460de9853b9353f2e714e8caac767')
if (!process.env.PYTHON) throw new Error('Set PYTHON to the project Python executable')
for (const port of [8001, 15174]) {
  await new Promise((ok, fail) => {
    const server = createServer()
    server.once('error', fail)
    server.listen(port, '127.0.0.1', () => server.close(ok))
  })
}
const out = resolve(root, `data/real_acceptance/fresh-diagnostic-browser-${Date.now()}`)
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
  const api = start(process.env.PYTHON, ['-c', `
import os
from pathlib import Path
import uvicorn
from apps.api.chapter_experiment import create_chapter_experiment_app
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
app = create_chapter_experiment_app(enabled=True,
    store=ChapterCheckpointStore(Path(${JSON.stringify(db)}), read_only=True),
    access_token=os.environ['ACCEPTANCE_TOKEN'])
uvicorn.run(app, host='127.0.0.1', port=8001, access_log=False, log_level='error')
`], { cwd: root, env: { ...process.env, ACCEPTANCE_TOKEN: token } })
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
  const region = page.getByRole('region', { name: '离线台词诊断来源核对' })
  await expect(region).toBeVisible()
  const count = requests.length
  await region.getByLabel('选择离线诊断 JSON').setInputFiles(resolve(root, report))
  await expect(region).toContainText('单候选诊断（不是原稿/改稿比较）')
  await expect(region).toContainText('候选身份及台词匹配：已保存候选；原文与规则未核验')
  // Native <summary> has the accessibility role button; it only expands evidence.
  await expect(region.locator('button, a, input[type="submit"]')).toHaveCount(0)
  await region.locator('summary').click()
  await expect(region).toContainText('REQUIRED')
  for (const width of [1280, 390]) {
    await page.setViewportSize({ width, height: 900 })
    await region.screenshot({ path: resolve(out, `diagnostic-${width}.png`) })
    await chmod(resolve(out, `diagnostic-${width}.png`), 0o600)
  }
  const changed = JSON.parse(await readFile(resolve(root, report), 'utf8'))
  changed.candidate.original_line_identity[0].speaker_id = 'mismatched-speaker'
  await region.getByLabel('选择离线诊断 JSON').setInputFiles({ name: 'changed.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(changed)) })
  await expect(region).toContainText('不属于当前候选或台词不一致，不能作为当前候选结论')
  await region.getByLabel('选择离线诊断 JSON').setInputFiles(resolve(root, report))
  await expect(region).toContainText('候选身份及台词匹配：已保存候选')
  expect(requests.length).toBe(count)
  await page.getByLabel('运行 ID', { exact: true }).fill('run:other')
  await expect(page.getByText('文件声明来源：', { exact: false })).toHaveCount(0)
  const scopePage = await browser.newPage()
  scopePage.on('pageerror', error => errors.push(error.message))
  await scopePage.goto(pathToFileURL(resolve(root, scopeFiles[1])).href)
  await expect(scopePage.getByRole('heading', { name: '先核对诊断范围，再决定是否改稿' })).toBeVisible()
  await expect(scopePage.getByText('保留原稿，不自动改写。', { exact: true })).toBeVisible()
  await expect(scopePage.getByRole('heading', { name: '原始模型诊断（未改判）' })).toBeVisible()
  for (const width of [1280, 390]) {
    await scopePage.setViewportSize({ width, height: 900 })
    expect(await scopePage.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true)
    await scopePage.screenshot({ path: resolve(out, `scope-${width}.png`), fullPage: true })
    await chmod(resolve(out, `scope-${width}.png`), 0o600)
  }
  expect(writes).toEqual([])
  expect(errors).toEqual([])
  expect(await hashes()).toEqual(before)
  await writeFile(resolve(out, 'receipt.json'), JSON.stringify({
    status: 'REAL_CANDIDATE_LOCAL_DIAGNOSTIC_BROWSER_PASS', model_calls: 0,
    project_navigation_only_stub: true, scope_note_visible: true, raw_blocker_preserved: true,
    read_only_database: true, candidate_revision: state.revision, candidate_scenes: 4,
    imported_without_network: true, mismatched_speaker_rejected: true,
    run_change_clears_report: true, browser_writes: writes, page_errors: errors,
    evidence_sha256_unchanged: before, applied: false, published: false, quality_accepted: false,
    limits: ['Automated Chromium only; not Windows Word or human semantic acceptance',
      'Raw BLOCKED unchanged; action coverage note does not waive gates or certify semantics'],
  }, null, 2) + '\n', { mode: 0o600 })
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

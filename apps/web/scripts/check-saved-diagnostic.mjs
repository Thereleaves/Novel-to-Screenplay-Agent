// Bounded, offline browser acceptance of the frozen 2026-11-14 real candidate.
// Requires PYTHON pointing to the project environment; no model provider is configured.
import { spawn } from 'node:child_process'
import process from 'node:process'
import { Buffer } from 'node:buffer'
import { createHash, randomBytes } from 'node:crypto'
import { readFile, mkdir, writeFile, chmod } from 'node:fs/promises'
import { createServer } from 'node:net'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import { chromium, expect } from '@playwright/test'

const root = fileURLToPath(new URL('../../../', import.meta.url))
const db = 'data/real_acceptance/narrative-context-v03-20261111-01/chapters.sqlite'
const report = 'data/real_acceptance/chapter-diagnostic-view-20261114-02/review.json'
const evidence = ['budget.sqlite', 'raw-source.json', 'manifest.json', 'raw-candidate.json', 'result.json']
  .map(name => `data/real_acceptance/chapter-obligation-live-20261114-01/${name}`)
const files = [db, report, ...evidence]
const hashes = async () => Object.fromEntries(await Promise.all(files.map(async path =>
  [path, createHash('sha256').update(await readFile(resolve(root, path))).digest('hex')])) )
const before = await hashes()
expect(before[db]).toBe('8d88da9c4d1ff17a44a3e204b39a9ded2dad31a4d3d426c7ba3b0ffc9d6f45c1')
expect(before[report]).toBe('98fb442ac55b6d0e53bb1eb9871a110b76bfa0681ab886ab7c73def4221148a1')
if (!process.env.PYTHON) throw new Error('Set PYTHON to the project Python executable')
for (const port of [8001, 15174]) {
  await new Promise((ok, fail) => {
    const server = createServer()
    server.once('error', fail)
    server.listen(port, '127.0.0.1', () => server.close(ok))
  })
}
const out = resolve(root, `data/real_acceptance/chapter-browser-joint-${Date.now()}`)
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
  for (const [label, value] of [ ['项目 ID', 'real-borrowed-light'],
    ['运行 ID', 'run:real-borrowed-light:context-v03'],
    ['原文 SHA256', 'b26f9673cbb47634c2ce9717f0d9d566671f329eaa95a39fe06320899213ec9f'],
    ['访问令牌', token]]) await page.getByLabel(label, { exact: true }).fill(value)
  const stateResponse = page.waitForResponse(response => {
    const path = new URL(response.url()).pathname
    return path.startsWith('/experimental/chapters/') && !path.endsWith('/diagnostic')
  })
  await page.getByRole('button', { name: '读取操作状态', exact: true }).click()
  const state = await (await stateResponse).json()
  expect(state.revision).toBe(8)
  expect(state.generation_result.candidate.screenplay.scenes).toHaveLength(6)
  const region = page.getByRole('region', { name: '离线台词诊断来源核对' })
  await expect(region).toBeVisible()
  const count = requests.length
  await region.getByLabel('选择离线诊断 JSON').setInputFiles(resolve(root, report))
  await expect(region).toContainText('单候选诊断（不是原稿/改稿比较）')
  await expect(region).toContainText('候选身份及台词匹配：已保存候选；原文与规则未核验')
  // Native <summary> has the accessibility role button; it only expands evidence.
  await expect(region.locator('button, a, input[type="submit"]')).toHaveCount(0)
  await region.locator('summary').click()
  await expect(region).toContainText('NOT_REQUIRED')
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
  expect(writes).toEqual([])
  expect(errors).toEqual([])
  expect(await hashes()).toEqual(before)
  await writeFile(resolve(out, 'receipt.json'), JSON.stringify({
    status: 'REAL_CANDIDATE_LOCAL_DIAGNOSTIC_BROWSER_PASS', model_calls: 0,
    read_only_database: true, candidate_revision: state.revision, candidate_scenes: 6,
    imported_without_network: true, mismatched_speaker_rejected: true,
    run_change_clears_report: true, browser_writes: writes, page_errors: errors,
    evidence_sha256_unchanged: before, applied: false, published: false, quality_accepted: false,
    limits: ['Automated Chromium only; not Windows Word or human semantic acceptance',
      'Imported file authenticity/source/rules not certified; historical FAIL_HEADING_SETTING unchanged'],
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

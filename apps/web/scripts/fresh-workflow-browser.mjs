// Explicit, one-command-at-a-time browser driver for the fixed fresh-story trial.
// stdin JSON chooses each action; no automatic analysis/review loop or model retry.
import { spawn } from 'node:child_process'
import { randomBytes, randomUUID, createHash } from 'node:crypto'
import { readFile, writeFile, mkdir } from 'node:fs/promises'
import { createServer } from 'node:net'
import path from 'node:path'
import process from 'node:process'
import { Buffer } from 'node:buffer'
import { createInterface } from 'node:readline'
import { fileURLToPath } from 'node:url'
import { chromium, expect } from '@playwright/test'
import JSZip from 'jszip'

const root = fileURLToPath(new URL('../../../', import.meta.url))
const successor = process.argv.includes('--after-relay-fix')
const out = path.join(root, `data/real_acceptance/fresh-workflow-20261125${successor ? '-relay-fix' : ''}`)
if (process.env.FRESH_WORKFLOW_EXECUTE !== '1' || !process.env.PYTHON)
  throw new Error('Explicit FRESH_WORKFLOW_EXECUTE=1 and project PYTHON required')
const token = randomBytes(32).toString('hex')
const children = [], errors = []
let browser, backend, page, health
const headers = { 'X-Chapter-Token': token }
const save = async (name, value) => writeFile(path.join(out, name),
  JSON.stringify(value, null, 2), { flag: 'wx', mode: 0o600 })
const start = (command, args, options = {}) => {
  const child = spawn(command, args, { cwd: root, stdio: ['ignore', 'ignore', 'inherit'], ...options })
  children.push(child)
  return child
}
async function ready(url, child) {
  for (let i = 0; i < 150; i++) {
    if (child.exitCode !== null || child.signalCode !== null) throw new Error('Server exited')
    try { const r = await fetch(url); if (r.ok) return } catch { /* Startup only. */ }
    await new Promise(ok => setTimeout(ok, 200))
  }
  throw new Error('Server startup timeout')
}
async function stop(child) {
  if (child.exitCode !== null || child.signalCode !== null) return
  await new Promise(resolve => { child.once('exit', resolve); child.kill('SIGTERM') })
}
async function startBackend(resume) {
  backend = start(process.env.PYTHON, ['-m', 'scripts.serve_fresh_workflow', '--execute',
    ...(successor ? ['--after-relay-fix'] : []),
    ...(resume ? ['--resume-existing'] : [])], { env: { ...process.env, CHAPTER_EXPERIMENT_TOKEN: token } })
  await ready('http://127.0.0.1:8001/health', backend)
  health = await (await fetch('http://127.0.0.1:8001/health')).json()
}
const stateUrl = () => `http://127.0.0.1:8001/experimental/chapters/${health.project_id}/${health.run_id}?source_sha256=${health.source_sha256}`
async function readState() {
  const response = await fetch(stateUrl(), { headers })
  expect(response.ok).toBeTruthy()
  return response.json()
}
async function connect() {
  await page.goto(`http://127.0.0.1:15174/projects/${health.project_id}/import`)
  await page.getByRole('button', { name: '打开跨章工作区' }).click()
  await page.getByLabel('运行 ID').fill(health.run_id)
  await page.getByLabel('访问令牌').fill(token)
  await page.getByLabel('原文 SHA256').fill(health.source_sha256)
  await page.getByRole('button', { name: '读取操作状态' }).click()
  await expect(page.getByRole('button', { name: '读取操作状态' })).toBeEnabled()
}
async function snapshot(label) {
  const state = await readState()
  const current = await (await fetch('http://127.0.0.1:8001/health')).json()
  const file = `browser-${label}-${randomUUID()}.json`
  await save(file, { state, health: current, errors })
  const controls = await page.locator('section[aria-label="跨章实验工作区"] button').evaluateAll(
    nodes => nodes.map(n => ({ label: n.textContent, disabled: n.disabled })))
  console.log(JSON.stringify({ file, revision: state.revision, status: state.snapshot.status,
    accepted: state.snapshot.accepted_chapters, candidate: state.snapshot.candidate,
    budget: current.budget, controls, errors }))
  return state
}
async function exportFiles() {
  const saved = await readState()
  const directory = path.join(out, 'exports')
  await mkdir(directory, { mode: 0o700 })
  const files = []
  async function download(button, name) {
    const pending = page.waitForEvent('download')
    await page.getByRole('button', { name: button, exact: true }).click()
    const result = await pending
    const bytes = await readFile(await result.path())
    await writeFile(path.join(directory, name), bytes, { flag: 'wx', mode: 0o600 })
    files.push({ file: name, sha256: createHash('sha256').update(bytes).digest('hex') })
    return bytes
  }
  const candidate = JSON.parse((await download('下载完整候选 JSON', 'candidate.json')).toString('utf8'))
  expect(candidate.candidate).toEqual(saved.generation_result.candidate)
  expect(candidate.published).toBe(false)
  const books = candidate.candidate.rolebooks
  for (const [index, book] of [null, ...books].entries()) {
    await page.getByLabel('阅读范围').selectOption(book?.character_id ?? '')
    const bytes = await download('下载候选 Word', index ? `rolebook-${index}.docx` : 'screenplay.docx')
    const zip = await JSZip.loadAsync(bytes)
    const xml = await zip.file('word/document.xml').async('string')
    expect(xml).toContain('未正式发布')
    const texts = book ? book.scenes.flatMap(s => s.core.lines.map(l => l.text))
      : candidate.candidate.screenplay.scenes.flatMap(s => s.blocks.map(b => b.text))
    for (const text of texts) expect(xml).toContain(text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;'))
  }
  await save('export-receipt.json', { files, revision: saved.revision,
    scenes: candidate.candidate.screenplay.scenes.length, rolebooks: books.length,
    published: false, windows_word_layout_verified: false })
}

try {
  for (const port of [8000, 8001, 15174]) await new Promise((ok, fail) => {
    const server = createServer(); server.once('error', fail)
    server.listen(port, '127.0.0.1', () => server.close(ok))
  })
  await startBackend(process.argv.includes('--resume-existing'))
  // Real project API and SQLite, isolated metadata only. No mocked API routes.
  const formal = start(process.env.PYTHON, ['-c', `
from apps.api.config import settings
from packages.storage.db import init_db, get_session
from packages.storage.models import Project
init_db(settings.database_url)
with get_session() as db:
    if db.get(Project, 'fresh-archive') is None:
        db.add(Project(id='fresh-archive', name='新三章真实流程验收', target_format='short_drama'))
        db.commit()
import uvicorn
uvicorn.run('apps.api.main:app', host='127.0.0.1', port=8000, access_log=False, log_level='error')
`], { env: { ...process.env, DEEPSEEK_API_KEY: '',
    DATABASE_URL: `sqlite:///${path.join(out, 'formal.sqlite')}`, PROJECT_DATA_DIR: path.join(out, 'formal-projects') } })
  await ready('http://127.0.0.1:8000/api/projects', formal)
  const web = start(process.execPath, ['node_modules/vite/bin/vite.js', '--host', '127.0.0.1', '--port', '15174', '--strictPort'],
    { cwd: path.join(root, 'apps/web'), env: { ...process.env, VITE_CHAPTER_EXPERIMENT: 'true' } })
  await ready('http://127.0.0.1:15174', web)
  browser = await chromium.launch({ headless: true })
  page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  page.setDefaultTimeout(15000)
  page.on('pageerror', error => errors.push(error.message))
  console.log(JSON.stringify({ status: 'READY_NO_MODEL_CALLS', health }))
  const input = createInterface({ input: process.stdin })
  for await (const line of input) {
    const op = JSON.parse(line)
    if (op.action === 'close') { input.close(); process.stdin.pause(); break }
    if (op.action === 'import') {
      await page.goto(`http://127.0.0.1:15174/projects/${health.project_id}/import`)
      const text = await readFile(path.join(root, 'notes/fixtures/original/fresh_archive_20261117.txt'), 'utf8')
      await page.locator('input[type=file]').setInputFiles({ name: 'fresh_archive_20261117.txt', mimeType: 'text/plain', buffer: Buffer.from(text) })
      await expect(page.getByPlaceholder('在此粘贴小说文本…')).toHaveValue(text)
      await page.getByRole('button', { name: '打开跨章工作区' }).click()
      await page.getByLabel('运行 ID').fill(health.run_id)
      await page.getByLabel('访问令牌').fill(token)
      await page.getByLabel('按段落拆分长章').check()
      await page.getByRole('button', { name: '保存原文（不调用模型）' }).click()
      await expect(page.getByRole('status')).toContainText('识别到 3 章')
      await expect(page.getByLabel('原文 SHA256')).toHaveValue(health.source_sha256)
      await page.getByRole('button', { name: '读取操作状态' }).click()
    } else if (op.action === 'connect') {
      await connect()
    } else if (op.action === 'restart') {
      const before = await readState()
      const oldHealth = await (await fetch('http://127.0.0.1:8001/health')).json()
      await stop(backend); await startBackend(true)
      expect(health.server_epoch).not.toBe(oldHealth.server_epoch)
      expect(health.budget).toEqual(oldHealth.budget)
      expect(await readState()).toEqual(before)
      await connect()
      await save(`restart-${randomUUID()}.json`, { before_epoch: oldHealth.server_epoch,
        after_epoch: health.server_epoch, revision: before.revision, budget: health.budget,
        saved_state_identical: true, new_model_calls: 0 })
    } else if (op.action === 'export') {
      await exportFiles()
    } else if (op.action === 'click') {
      for (const [label, value] of Object.entries(op.select ?? {})) await page.getByLabel(label, { exact: true }).selectOption(value)
      for (const [label, value] of Object.entries(op.fill ?? {})) {
        if (label === '访问令牌') throw new Error('Credential field excluded')
        await page.getByLabel(label, { exact: true }).fill(value)
      }
      for (const label of op.check ?? []) await page.getByLabel(label, { exact: true }).check()
      const pending = page.waitForResponse(r => r.url().endsWith('/commands') && r.request().method() === 'POST', { timeout: 850000 })
      await page.getByRole('button', { name: op.button, exact: true }).click()
      const response = await pending
      const result = await response.json()
      await save(`browser-command-${randomUUID()}.json`, { op, result, http_status: response.status() })
      expect(response.ok()).toBeTruthy()
      expect(result.status).toBe('SUCCEEDED')
      expect(result.snapshot.error).toBeNull()
      await expect(page.getByRole('button', { name: '读取操作状态' })).toBeEnabled()
    } else throw new Error('Unknown explicit action')
    await snapshot(op.action)
  }
} catch (error) {
  console.error(error)
  try { await save('browser-stop.json', { reason: String(error), errors }) } catch { /* Preserve existing. */ }
  try { await save('STOP.json', { reason: 'BROWSER_ACCEPTANCE_STOPPED' }) } catch { /* Preserve existing. */ }
  process.exitCode = 1
} finally {
  if (browser) await browser.close()
  for (const child of [...children].reverse()) await stop(child)
}

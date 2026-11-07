// Read-only real-result browser verification. No model calls or server writes.
import { chromium } from 'playwright'
import { readFile, mkdir, writeFile } from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'
import JSZip from 'jszip'

const workdir = path.resolve(process.argv[2])
const tier = process.argv[3]
if (tier && !['small', 'medium'].includes(tier)) throw new Error('Unsupported saved acceptance tier')
const token = process.env.CHAPTER_EXPERIMENT_TOKEN
if (!token || token.length < 32) throw new Error('Access token required')
const evidenceName = tier === 'medium' ? 'medium-continuation-generate-medium-8192.json'
  : tier === 'small' ? 'small-continuation-generate-small.json' : 'continuation-generate-two-chapters.json'
const evidence = JSON.parse(await readFile(path.join(workdir, evidenceName), 'utf8'))
assert.equal(evidence.status, 'SUCCEEDED')
const snapshot = evidence.result.snapshot
const candidate = evidence.generation_result.candidate
const output = path.join(workdir, tier ? `${tier}-browser-readback` : 'browser-readback')
await mkdir(output, { mode: 0o700 }) // Refuse overwrite of earlier evidence.
const browser = await chromium.launch({ headless: true })
try {
  const page = await browser.newPage({ acceptDownloads: true })
  const base = `http://127.0.0.1:8001/experimental/chapters/${encodeURIComponent(snapshot.project_id)}/${encodeURIComponent(snapshot.run_id)}`
  const denied = await page.request.post(base + '/commands', { headers: { 'X-Chapter-Token': token }, data: {} })
  assert.equal(denied.status(), 403)
  const connect = async () => {
    await page.getByLabel('项目 ID').fill(snapshot.project_id)
    await page.getByLabel('运行 ID').fill(snapshot.run_id)
    await page.getByLabel('原文 SHA256').fill(snapshot.source_sha256)
    await page.getByLabel('访问令牌').fill(token)
    await page.getByRole('button', { name: '读取操作状态' }).click()
    await page.getByRole('heading', { name: '改编剧本（实验候选）' }).waitFor()
  }
  await page.goto('http://127.0.0.1:15174/chapter-experiment')
  await connect()
  await page.reload()
  assert.equal(await page.getByLabel('访问令牌').inputValue(), '')
  await connect()
  const files = []
  for (const role of ['', ...candidate.rolebooks.map(book => book.character_id)]) {
    await page.getByLabel('阅读范围').selectOption(role)
    const downloading = page.waitForEvent('download')
    await page.getByRole('button', { name: '下载候选 Word' }).click()
    const download = await downloading
    const name = role ? `rolebook-${candidate.rolebooks.findIndex(b => b.character_id === role) + 1}.docx` : 'screenplay.docx'
    await download.saveAs(path.join(output, name))
    const zip = await JSZip.loadAsync(await readFile(path.join(output, name)))
    const xml = await zip.file('word/document.xml').async('string')
    assert.ok(xml.includes(snapshot.source_sha256))
    assert.ok(xml.includes('不是正式发布产物'))
    assert.ok(xml.includes('SOURCE_ORDER_PARTIAL'))
    const lines = role ? candidate.rolebooks.find(b => b.character_id === role).scenes.flatMap(s => s.core.lines)
      : candidate.screenplay.scenes.flatMap(s => s.blocks)
    const escapeXml = text => text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
    for (const line of lines) assert.ok(xml.includes(escapeXml(line.text)), 'Export omitted sample text')
    files.push(name)
  }
  const downloading = page.waitForEvent('download')
  await page.getByRole('button', { name: '下载完整候选 JSON' }).click()
  await (await downloading).saveAs(path.join(output, 'candidate.json'))
  const exported = JSON.parse(await readFile(path.join(output, 'candidate.json'), 'utf8'))
  assert.equal(exported.published, false)
  assert.deepEqual(exported.candidate, candidate)
  const read = await page.request.get(base + '?source_sha256=' + snapshot.source_sha256,
    { headers: { 'X-Chapter-Token': token } })
  assert.equal(read.status(), 200)
  assert.equal((await read.json()).revision, evidence.result.revision)
  const result = { status: 'PASS', real_saved_candidate: true, server_read_only: true,
    refreshed_readback: true, checkpoint_revision: evidence.result.revision,
    scene_count: candidate.screenplay.scenes.length, rolebook_count: candidate.rolebooks.length,
    files: [...files, 'candidate.json'], word_layout_in_windows: 'NOT_TESTED', human_content_signoff: false }
  await writeFile(path.join(output, 'result.json'), JSON.stringify(result, null, 2), { flag: 'wx' })
  console.log(JSON.stringify(result))
} finally {
  await browser.close()
}

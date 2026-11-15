// Read-only real-result browser verification. No model calls or server writes.
import { chromium } from 'playwright'
import { readFile, mkdir, writeFile, chmod } from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'
import JSZip from 'jszip'

const workdir = path.resolve(process.argv[2])
const tier = process.argv[3]
if (tier && !['small', 'medium', 'segmented', 'narrative'].includes(tier)) throw new Error('Unsupported saved acceptance tier')
const split = tier === 'segmented' || tier === 'narrative'
const token = process.env.CHAPTER_EXPERIMENT_TOKEN
if (!token || token.length < 32) throw new Error('Access token required')
const evidenceName = split ? 'step-generate.json'
  : tier === 'medium' ? 'medium-continuation-generate-medium-8192.json'
  : tier === 'small' ? 'small-continuation-generate-small.json' : 'continuation-generate-two-chapters.json'
const evidence = JSON.parse(await readFile(path.join(workdir, evidenceName), 'utf8'))
assert.equal(evidence.status, 'SUCCEEDED')
const snapshot = evidence.result.snapshot
const candidate = (split ? evidence.inspection.generation_result : evidence.generation_result).candidate
if (split) {
  assert.equal(evidence.inspection.generation_oracle.status, 'PASS')
  assert.equal(snapshot.analysis_units.accepted_units, snapshot.analysis_units.units.length)
  assert.equal(snapshot.analysis_units.units.length, tier === 'narrative' ? 3 : 4)
  assert.equal(snapshot.chapter_count, 1)
}
const output = path.join(workdir, tier ? `${tier}-browser-readback` : 'browser-readback')
await mkdir(output, { mode: 0o700 }) // Refuse overwrite of earlier evidence.
const browser = await chromium.launch({ headless: true })
const nonLocal = [], errors = []
try {
  const page = await browser.newPage({ acceptDownloads: true })
  page.on('pageerror', e => errors.push(e.message))
  await page.route('**/*', route => {
    if (!['http://127.0.0.1:15174', 'http://127.0.0.1:8001'].includes(new URL(route.request().url()).origin)) {
      nonLocal.push(route.request().url()); return route.abort()
    }
    return route.continue()
  })
  const base = `http://127.0.0.1:8001/experimental/chapters/${encodeURIComponent(snapshot.project_id)}/${encodeURIComponent(snapshot.run_id)}`
  assert.equal((await page.request.get(base + '?source_sha256=' + snapshot.source_sha256)).status(), 401)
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
  const nameOf = id => snapshot.accepted_structure.characters.find(c => c.id === id)?.canonical_name ?? id
  for (const role of ['', ...candidate.rolebooks.map(book => book.character_id)]) {
    await page.getByLabel('阅读范围').selectOption(role)
    const paragraphs = await page.locator('article > *').allTextContents()
    const expected = [role ? `${nameOf(role)} 角色本（实验候选）` : '改编剧本（实验候选）',
      '未正式发布；自动校验通过不代表完整语义保真。']
    if (!role) {
      for (const [index, scene] of candidate.screenplay.scenes.entries()) {
        expected.push(`第 ${index + 1} 场`)
        for (const block of scene.blocks) {
          if (block.block_type === 'DIALOGUE') expected.push(nameOf(block.speaker_id))
          expected.push(block.text)
        }
      }
    } else {
      for (const entry of candidate.rolebooks.find(b => b.character_id === role).scenes) {
        const index = candidate.screenplay.scenes.findIndex(s => s.id === entry.core.scene_id)
        expected.push(`第 ${index + 1} 场`)
        const heading = candidate.screenplay.scenes[index].blocks.find(b => b.block_type === 'SCENE_HEADING')
        if (heading) expected.push(heading.text)
        for (const [key, label] of [['scene_summary', '场景摘要'], ['objective', '目标'], ['emotion', '情绪']]) {
          if (entry.enrichment?.[key]) expected.push(`${label}：${entry.enrichment[key]}`)
        }
        for (const line of entry.core.lines) {
          if (line.cue_anchor) expected.push(`提示：${line.cue_anchor.text}`)
          expected.push(line.text)
        }
      }
    }
    assert.deepEqual(paragraphs.slice(0, paragraphs.indexOf('附录：候选来源与校验报告')), expected)
    const downloading = page.waitForEvent('download')
    await page.getByRole('button', { name: '下载候选 Word' }).click()
    const download = await downloading
    const name = role ? `rolebook-${candidate.rolebooks.findIndex(b => b.character_id === role) + 1}.docx` : 'screenplay.docx'
    await download.saveAs(path.join(output, name))
    await chmod(path.join(output, name), 0o600)
    const zip = await JSZip.loadAsync(await readFile(path.join(output, name)))
    const xml = await zip.file('word/document.xml').async('string')
    assert.ok(xml.includes(snapshot.source_sha256))
    assert.ok(xml.includes('不是正式发布产物'))
    const wordParagraphs = await page.evaluate(xml => {
      const doc = new DOMParser().parseFromString(xml, 'application/xml')
      if (doc.querySelector('parsererror')) throw new Error('Invalid Word XML')
      return [...doc.getElementsByTagName('w:p')].map(p => [...p.getElementsByTagName('*')]
        .filter(n => n.tagName === 'w:t' || n.tagName === 'w:br')
        .map(n => n.tagName === 'w:br' ? '\n' : n.textContent).join(''))
    }, xml)
    assert.deepEqual(wordParagraphs, paragraphs, 'Exact paragraph order/repetition required')
    for (const issue of candidate.validation.issues) assert.ok(xml.includes(issue.issue_code))
    const lines = role ? candidate.rolebooks.find(b => b.character_id === role).scenes.flatMap(s => s.core.lines)
      : candidate.screenplay.scenes.flatMap(s => s.blocks)
    const escapeXml = text => text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
    for (const line of lines) assert.ok(xml.includes(escapeXml(line.text)), 'Export omitted sample text')
    files.push(name)
  }
  const downloading = page.waitForEvent('download')
  await page.getByRole('button', { name: '下载完整候选 JSON' }).click()
  await (await downloading).saveAs(path.join(output, 'candidate.json'))
  await chmod(path.join(output, 'candidate.json'), 0o600)
  const exported = JSON.parse(await readFile(path.join(output, 'candidate.json'), 'utf8'))
  assert.equal(exported.published, false)
  assert.deepEqual(exported.candidate, candidate)
  assert.equal(exported.run_id, snapshot.run_id)
  assert.equal(exported.source_sha256, snapshot.source_sha256)
  assert.equal(exported.checkpoint_revision, evidence.result.revision)
  assert.ok(!JSON.stringify(exported).includes(token))
  const read = await page.request.get(base + '?source_sha256=' + snapshot.source_sha256,
    { headers: { 'X-Chapter-Token': token } })
  assert.equal(read.status(), 200)
  assert.equal((await read.json()).revision, evidence.result.revision)
  assert.deepEqual(errors, [])
  assert.deepEqual(nonLocal, [])
  const result = { status: 'PASS', real_saved_candidate: true, server_read_only: true,
    scope: 'Readback and export fidelity only; not content approval', content_quality_verified: false,
    refreshed_readback: true, checkpoint_revision: evidence.result.revision,
    word_paragraph_order_and_repetition: 'EXACT_UI_AND_SAVED_CANDIDATE_MATCH',
    external_browser_requests: nonLocal.length, model_calls: 0,
    scene_count: candidate.screenplay.scenes.length, rolebook_count: candidate.rolebooks.length,
    files: [...files, 'candidate.json'], word_layout_in_windows: 'NOT_TESTED', human_content_signoff: false }
  await writeFile(path.join(output, 'result.json'), JSON.stringify(result, null, 2), { flag: 'wx', mode: 0o600 })
  console.log(JSON.stringify(result))
} finally {
  await browser.close()
}

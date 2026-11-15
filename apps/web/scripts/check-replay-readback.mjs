// Actual browser + readonly HTTP + DOCX/JSON, with frozen real responses; zero model calls.
import { chromium } from 'playwright'
import { readFile, mkdir, writeFile, chmod } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import path from 'node:path'
import assert from 'node:assert/strict'
import JSZip from 'jszip'

const root = path.resolve('../..')
const reportPath = path.resolve(process.argv[2])
const output = path.resolve(process.argv[3])
const kind = process.env.READBACK_KIND || 'replay'
assert.ok(['replay', 'generation'].includes(kind), 'Unknown readback kind')
const generated = kind === 'generation'
const token = process.env.CHAPTER_EXPERIMENT_TOKEN
if (!token || token.length < 32) throw new Error('Access token required')
const sha = bytes => createHash('sha256').update(bytes).digest('hex')
const reportBytes = await readFile(reportPath)
const report = JSON.parse(reportBytes)
const evidenceDir = path.resolve(root, report.evidence_directory)
for (const [name, hash] of Object.entries(report.frozen_sha256)) {
  assert.equal(sha(await readFile(path.join(evidenceDir, name))), hash)
}
const original = JSON.parse(await readFile(path.join(evidenceDir, 'result.json'), 'utf8'))
const inputs = JSON.parse(await readFile(path.join(evidenceDir, 'inputs.json'), 'utf8'))
const candidate = original.candidate
assert.equal(original.outcome, 'READY_CANDIDATE')
await mkdir(output, { mode: 0o700 }) // Exclusive: never overwrite an earlier result.
const browser = await chromium.launch({ headless: true })
const files = [], failures = [], nonLocal = []
try {
  const context = await browser.newContext({ acceptDownloads: true, viewport: { width: 1280, height: 900 } })
  await context.route('**/*', route => {
    if (!['http://127.0.0.1:15174', 'http://127.0.0.1:8001'].includes(new URL(route.request().url()).origin)) {
      nonLocal.push(route.request().url()); return route.abort()
    }
    return route.continue()
  })
  const page = await context.newPage()
  page.on('pageerror', e => failures.push(e.message))
  const endpoint = `http://127.0.0.1:8001/experimental/chapters/${kind}-view`
  assert.equal((await page.request.get(endpoint)).status(), 401)
  assert.equal((await page.request.post(endpoint, { headers: { 'X-Chapter-Token': token }, data: {} })).status(), 403)
  const response = await page.request.get(endpoint, { headers: { 'X-Chapter-Token': token } })
  assert.equal(response.status(), 200)
  assert.equal(response.headers()['cache-control'], 'no-store')
  const view = await response.json()
  assert.deepEqual(view.generation_result, original)
  const provenance = generated ? view.generation_source : view.replay_source
  assert.equal(provenance.report_sha256, sha(reportBytes))
  assert.equal(provenance.result_sha256, report.frozen_sha256['result.json'])
  assert.equal(provenance.inputs_sha256, report.frozen_sha256['inputs.json'])
  assert.equal(provenance.model_calls, 0)
  assert.equal(provenance.checkpoint_persisted, false)
  assert.equal(provenance.human_signoff, false)
  assert.equal(view.snapshot.status, generated ? 'SAVED_GENERATION' : 'OFFLINE_REPLAY')
  if (generated) {
    assert.equal(view.replay_source, undefined)
    assert.equal(provenance.kind, 'ONLINE_GENERATION_FILE')
    assert.equal(provenance.generation_run_id, inputs.state.run_id)
    assert.equal(provenance.parent_run_id, inputs.old_run_id)
    const receipt = JSON.parse(await readFile(path.join(evidenceDir, 'receipt.json'), 'utf8'))
    assert.equal(provenance.original_http_requests, receipt.provider_calls.length)
  }
  const connect = async () => {
    await page.getByLabel('访问令牌').fill(token)
    await page.getByRole('button', { name: generated ? '读取生成候选' : '读取重放候选', exact: true }).click()
    await page.getByRole('heading', { name: '改编剧本（实验候选）', exact: true }).waitFor()
  }
  await page.goto(`http://127.0.0.1:15174/chapter-${kind}`)
  await connect()
  await page.reload()
  assert.equal(await page.getByLabel('访问令牌').inputValue(), '')
  assert.equal(await page.locator('article').count(), 0)
  await connect()
  assert.equal(await page.getByRole('button', { name: '生成', exact: true }).count(), 0)
  assert.equal(await page.getByRole('button', { name: '确认', exact: true }).count(), 0)
  assert.equal(await page.getByRole('button', { name: '发布', exact: true }).count(), 0)
  const nameOf = id => inputs.structure.characters.find(c => c.id === id)?.canonical_name ?? id
  for (const role of ['', ...candidate.rolebooks.map(b => b.character_id)]) {
    await page.getByLabel('阅读范围').selectOption(role)
    const paragraphs = await page.locator('article > *').allTextContents()
    const expected = [role ? `${nameOf(role)} 角色本（实验候选）` : '改编剧本（实验候选）',
      '未正式发布；自动校验通过不代表完整语义保真。',
      generated ? '来源：真实在线生成的保存文件；复用已接受结构，未获真人内容签收。读取不调用模型。'
        : '来源：真实模型响应的离线重放；不是一次新的在线生成成功，未获真人内容签收。']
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
        expected.push(candidate.screenplay.scenes[index].blocks.find(b => b.block_type === 'SCENE_HEADING').text)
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
    if (generated) {
      assert.ok(paragraphs.includes(`在线生成运行：${inputs.state.run_id}；结果：READY_CANDIDATE（未发布）`))
      assert.ok(!paragraphs.some(t => t.includes('原结果：FAILED') || t.includes('离线重放')))
    } else assert.ok(paragraphs.some(t => t.includes('原结果：FAILED（失败记录未改写）')))
    assert.ok(paragraphs.includes(`${generated ? '生成' : '重放'}结果文件 SHA256：${provenance.result_sha256}`))
    const downloading = page.waitForEvent('download')
    await page.getByRole('button', { name: '下载候选 Word', exact: true }).click()
    const download = await downloading
    assert.ok(download.suggestedFilename().includes(`${kind}_view1`))
    const filename = role ? `rolebook-${candidate.rolebooks.findIndex(b => b.character_id === role) + 1}.docx` : 'screenplay.docx'
    await download.saveAs(path.join(output, filename)); await chmod(path.join(output, filename), 0o600)
    const zip = await JSZip.loadAsync(await readFile(path.join(output, filename)))
    assert.ok(zip.file('[Content_Types].xml'))
    const xml = await zip.file('word/document.xml').async('string')
    const wordParagraphs = await page.evaluate(xml => {
      const doc = new DOMParser().parseFromString(xml, 'application/xml')
      if (doc.querySelector('parsererror')) throw new Error('Invalid Word XML')
      return [...doc.getElementsByTagName('w:p')].map(p => [...p.getElementsByTagName('*')]
        .filter(n => n.tagName === 'w:t' || n.tagName === 'w:br')
        .map(n => n.tagName === 'w:br' ? '\n' : n.textContent).join(''))
    }, xml)
    assert.deepEqual(wordParagraphs, paragraphs, 'Word must retain every paragraph in exact UI order, including repeated dialogue')
    for (const [severity, label, code] of [['WARNING', '警告', 'SOURCE_ORDER_PARTIAL'], ['INFO', '说明', 'SOURCE_ORDER_SCOPE_LIMITED']]) {
      assert.equal(wordParagraphs.filter(t => t === `${label} · ${code}`).length,
        candidate.validation.issues.filter(i => i.issue_code === code && i.severity === severity).length)
    }
    files.push(filename)
    if (!role) {
      await page.getByRole('heading', { name: '改编剧本（实验候选）', exact: true }).scrollIntoViewIfNeeded()
      await page.screenshot({ path: path.join(output, 'screenplay-page.png') })
      await chmod(path.join(output, 'screenplay-page.png'), 0o600)
      files.push('screenplay-page.png')
    }
  }
  const downloading = page.waitForEvent('download')
  await page.getByRole('button', { name: '下载完整候选 JSON', exact: true }).click()
  await (await downloading).saveAs(path.join(output, 'candidate.json'))
  await chmod(path.join(output, 'candidate.json'), 0o600)
  const exported = JSON.parse(await readFile(path.join(output, 'candidate.json'), 'utf8'))
  assert.deepEqual(exported.candidate, candidate)
  assert.deepEqual(generated ? exported.generation_source : exported.replay_source, provenance)
  assert.equal(generated ? exported.replay_source : exported.generation_source, undefined)
  assert.equal(exported.source_sha256, view.snapshot.source_sha256)
  assert.equal(exported.kind, generated ? 'ONLINE_GENERATION_FILE_READING_COPY' : 'OFFLINE_REPLAY_CANDIDATE_READING_COPY')
  assert.equal(exported.checkpoint_revision, undefined)
  assert.equal(exported.published, false)
  assert.ok(!JSON.stringify(exported).includes(token))
  files.push('candidate.json')
  assert.deepEqual(nonLocal, []); assert.deepEqual(failures, [])
  for (const [name, hash] of Object.entries(report.frozen_sha256)) {
    assert.equal(sha(await readFile(path.join(evidenceDir, name))), hash)
  }
  const result = { status: 'PASS', scope: `${kind} file readback and export fidelity; not new model calls or human signoff`,
    report_sha256: sha(reportBytes), ...(generated ? { generation_source: provenance } : { replay_source: provenance }), refreshed_readback: true,
    screenplay_scenes: candidate.screenplay.scenes.length, rolebooks: candidate.rolebooks.length,
    source_sha256: view.snapshot.source_sha256, authenticated_read: true, writes_denied: true,
    word_paragraph_order_and_repetition: 'EXACT_UI_MATCH_ALL_FILES', word_file_count: candidate.rolebooks.length + 1,
    json_candidate_and_provenance: 'EXACT_MATCH', external_requests: nonLocal.length,
    model_calls: 0, published: false, human_signoff: false, windows_word_layout: 'NOT_TESTED',
    files: Object.fromEntries(await Promise.all(files.map(async f => [f, sha(await readFile(path.join(output, f)))]))) }
  await writeFile(path.join(output, 'result.json'), JSON.stringify(result, null, 2), { flag: 'wx', mode: 0o600 })
  console.log(JSON.stringify(result))
} finally {
  await browser.close()
}

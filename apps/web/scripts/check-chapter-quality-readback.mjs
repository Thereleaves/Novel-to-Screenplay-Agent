// Explicit saved real report; no model calls, no publication, no token in evidence.
import { chromium } from 'playwright'
import { readFile, mkdir, writeFile } from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'

const directory = path.resolve(process.argv[2])
const bundle = JSON.parse(await readFile(path.join(directory, 'quality-bundle.json'), 'utf8'))
const token = process.env.CHAPTER_EXPERIMENT_TOKEN
if (!token || token.length < 32) throw Error('Explicit access token required')
const proposalDirectory = process.argv[3] ? path.resolve(process.argv[3]) : null
const assessmentDirectory = process.argv[4] ? path.resolve(process.argv[4]) : null
if (assessmentDirectory && !proposalDirectory) throw Error('Paired assessment requires a proposal directory')
const output = process.argv[5] ? path.resolve(process.argv[5])
  : path.join(assessmentDirectory ?? proposalDirectory ?? directory, 'browser-readback')
await mkdir(output, { mode: 0o700 }) // Never overwrite earlier evidence.
const browser = await chromium.launch({ headless: true })
try {
  const page = await browser.newPage()
  const base = `http://127.0.0.1:8001/experimental/chapters/${encodeURIComponent(bundle.project_id)}/${encodeURIComponent(bundle.run_id)}`
  const headers = { 'X-Chapter-Token': token }
  const read = async () => {
    const response = await page.request.get(`${base}?source_sha256=${bundle.source_sha256}`, { headers })
    assert.equal(response.status(), 200)
    return response.json()
  }
  const before = await read()
  assert.equal(before.revision, bundle.revision)
  const literalChecks = []
  // This acceptance fixture has complete, unique IDs. Fail if the fixture drifts;
  // malformed/absent/cross-scene sources are covered separately in unit tests.
  const checkLiteral = async (parent, label, sceneId, lines, screenshot) => {
    const source = before.snapshot.accepted_structure.dialogues
    assert.equal(new Set(source.map(line => line.id)).size, source.length)
    const originals = source.filter(line => line.scene_id === sceneId)
    assert.ok(originals.length)
    assert.deepEqual(lines.map(line => line.line_id).sort(), originals.map(line => line.id).sort())
    const region = parent.getByRole('region', { name: `${label}字面对照` })
    const rows = region.locator('tbody tr')
    assert.equal(await rows.count(), originals.length)
    let same = 0
    for (const [index, original] of originals.entries()) {
      const line = lines.find(item => item.line_id === original.id)
      assert.equal(line.speaker_id, original.speaker_id)
      if (line.text === original.text) same++
      const cells = rows.nth(index).getByRole('cell')
      assert.equal(await cells.nth(0).textContent(), original.id)
      assert.equal(await cells.nth(1).textContent(), original.text)
      assert.equal(await cells.nth(2).textContent(), line.text)
      const status = await cells.nth(3).textContent()
      assert.ok(status.includes(line.text === original.text ? '逐字相同' : '文字变化'))
      assert.ok(status.includes('说话人 ID 相同'))
    }
    const changed = originals.length - same
    const rendered = await region.innerText()
    assert.ok(rendered.includes(`逐字相同 ${same}；文字变化 ${changed}；整场缺失 0；无法确定 0`))
    assert.ok(rendered.includes('不检查顺序、因果、语义或质量'))
    assert.equal(await region.getByRole('button').count(), 0)
    if (screenshot) await region.screenshot({ path: path.join(output, screenshot) })
    literalChecks.push({ label, scene_id: sceneId, same, changed, missing: 0, unknown: 0, speaker_changes: 0 })
  }
  const qualityResponse = await page.request.get(`${base}/quality?source_sha256=${bundle.source_sha256}`, { headers })
  assert.equal(qualityResponse.status(), 200)
  assert.deepEqual((await qualityResponse.json()).reports, bundle.reports)
  await page.goto('http://127.0.0.1:15174/chapter-experiment')
  await page.getByLabel('项目 ID').fill(bundle.project_id)
  await page.getByLabel('运行 ID').fill(bundle.run_id)
  await page.getByLabel('原文 SHA256').fill(bundle.source_sha256)
  await page.getByLabel('访问令牌').fill(token)
  await page.getByRole('button', { name: '读取操作状态' }).click()
  const panel = page.getByRole('region', { name: '台词质量只读复核' })
  await panel.getByRole('button', { name: '读取已保存评分' }).click()
  await panel.getByRole('status').waitFor()
  assert.equal(await panel.getByRole('status').textContent(), '部分场景已评分，仍需人工复核')
  const content = await panel.innerText()
  for (const report of bundle.reports) {
    const article = panel.getByRole('article').filter({ has: page.getByRole('heading', { name: `场景：${report.scene_id}`, exact: true }) })
    const candidate = before.generation_result.candidate.screenplay.scenes.find(scene => scene.source_scene_id === report.scene_id)
    await checkLiteral(article, '保存原稿', report.scene_id, candidate.blocks.filter(block => block.block_type === 'DIALOGUE'))
    assert.ok(content.includes(report.scene_id))
    assert.ok(content.includes(`评分提示词版本：${report.prompt_version}`))
    assert.ok(content.includes('引用校验不证明解释正确'))
    if (report.prompt_version === 'dialogue-quality-0.1.2') assert.ok(content.includes('历史报告：评分器操作限制'))
    for (const item of Object.values(report.assessment.constraints)) assert.ok(content.includes(item.reason))
    for (const item of Object.values(report.assessment.dimensions)) {
      assert.ok(content.includes(item.reason))
      assert.ok(content.includes(item.suggestion))
      for (const evidence of item.evidence) assert.ok(content.includes(evidence.quote))
    }
  }
  assert.ok(content.indexOf('硬约束检查') < content.indexOf('分项评分与未审建议'))
  assert.equal(await panel.getByRole('button').count(), 1)
  assert.deepEqual(await read(), before)
  assert.equal((await page.request.post(base + '/commands', { headers, data: {} })).status(), 403)
  await panel.screenshot({ path: path.join(output, 'quality-panel.png') })
  if (proposalDirectory) {
    const saved = JSON.parse(await readFile(path.join(proposalDirectory, 'proposal.json'), 'utf8'))
    assert.deepEqual(saved.binding, Object.fromEntries(Object.entries(bundle).filter(([key]) => key !== 'reports')))
    const proposalPanel = page.getByRole('region', { name: '隔离提案对照' })
    await proposalPanel.getByRole('button', { name: '读取已保存提案' }).click()
    await proposalPanel.getByRole('status').waitFor()
    const text = await proposalPanel.innerText()
    await checkLiteral(proposalPanel, '原稿', saved.proposal.scene_id, saved.proposal.original_lines, 'original-literal.png')
    await checkLiteral(proposalPanel, '提案', saved.proposal.scene_id, saved.proposal.proposed_lines, 'proposed-literal.png')
    if (saved.proposal.status === 'NO_CHANGE') assert.ok(text.includes('本次提案未建议修改，原稿保持不变。'))
    else for (const edit of saved.proposal.edits) {
      assert.ok(text.includes(edit.before) && text.includes(edit.after) && text.includes(edit.reason))
    }
    assert.equal(await proposalPanel.getByRole('button').count(), 1)
    if (assessmentDirectory) {
      const pair = JSON.parse(await readFile(path.join(assessmentDirectory, 'proposal-assessment.json'), 'utf8'))
      const response = await page.request.get(`${base}/proposal?source_sha256=${bundle.source_sha256}`, { headers })
      assert.equal(response.status(), 200)
      const readback = await response.json()
      assert.equal(saved.proposal.status, 'PROPOSED')
      assert.equal(readback.proposed_text_assessment, 'ASSESSED_MODEL_OPINION')
      assert.deepEqual(readback.proposal, saved.proposal)
      assert.deepEqual(readback.assessment, pair)
      assert.deepEqual(pair.binding, saved.binding)
      assert.equal(pair.proposal_sha256, saved.proposal.proposal_sha256)
      assert.notEqual(pair.original_report.input_sha256, pair.proposed_report.input_sha256)
      assert.equal(readback.applied, false)
      assert.equal(readback.model_calls, 0)
      assert.equal(readback.automatic_publication_allowed, false)
      const reports = proposalPanel.getByRole('region', { name: '原稿与提案评审' })
      assert.ok((await reports.innerText()).includes('未建立裁判独立性'))
      const dimensionLabels = { naturalness: '自然度', character_consistency: '人物一致性',
        context_fit: '情境适配', performability: '可表演性', economy_and_rhythm: '简洁与节奏' }
      for (const [label, report, file] of [['原稿评审', pair.original_report, 'original-assessment.png'],
        ['提案评审', pair.proposed_report, 'proposed-assessment.png']]) {
        const article = reports.getByRole('article', { name: label })
        const rendered = await article.innerText()
        assert.ok(rendered.includes(`评分提示词版本：${report.prompt_version}`))
        assert.ok(rendered.includes('引用校验不证明解释正确'))
        if (report.prompt_version === 'dialogue-quality-0.1.2') assert.ok(rendered.includes('历史报告：评分器操作限制'))
        assert.ok(rendered.indexOf('硬约束检查') < rendered.indexOf('分项评分与未审建议'))
        for (const [name, item] of Object.entries(report.assessment.constraints)) {
          const verdict = item.result === 'PASS' ? '模型判定通过' : item.result === 'FAIL' ? '发现问题（FAIL）' : '无法确定（UNCERTAIN）'
          assert.ok(rendered.includes(`${name}：${verdict}`) && rendered.includes(item.reason))
          for (const evidence of item.evidence) assert.ok(rendered.includes(evidence.quote))
        }
        for (const [name, item] of Object.entries(report.assessment.dimensions)) {
          assert.ok(rendered.includes(`${dimensionLabels[name]}：${item.score === null ? '依据不足，未评分' : `${item.score} / 5`}`))
          assert.ok(rendered.includes(item.reason) && rendered.includes(item.suggestion))
          for (const evidence of item.evidence) assert.ok(rendered.includes(evidence.quote))
        }
        await article.screenshot({ path: path.join(output, file) })
      }
    }
    assert.deepEqual(await read(), before)
    await proposalPanel.screenshot({ path: path.join(output, 'proposal-panel.png') })
  }
  await page.reload()
  assert.equal(await page.getByLabel('访问令牌').inputValue(), '')
  const result = { status: 'PASS', real_saved_report: true, revision: bundle.revision,
    scored_scenes: bundle.reports.length, real_saved_proposal_checked: !!proposalDirectory,
    real_saved_pair_checked: !!assessmentDirectory,
    report_versions_displayed: true, explanation_limitations_displayed: true,
    literal_comparisons: literalChecks, model_reasons_preserved: true,
    saved_state_unchanged: true, writes_denied: true,
    token_not_persisted: true, automatic_publication: false, human_content_signoff: false }
  await writeFile(path.join(output, 'result.json'), JSON.stringify(result, null, 2), { flag: 'wx' })
  console.log(JSON.stringify(result))
} finally { await browser.close() }

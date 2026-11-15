import { expect, test } from '@playwright/test'

test('real HTTP/SQLite with explicit fake scores: separate reports, no writes or model calls', async ({ page, request }) => {
  const health = await (await request.get('http://127.0.0.1:8001/health')).json()
  const binding = health.proposal_fixture, token = 'test-only-chapter-browser-token-not-production'
  const url = `http://127.0.0.1:8001/experimental/chapters/${binding.project_id}/${binding.run_id}?source_sha256=${binding.source_sha256}`
  const headers = { 'X-Chapter-Token': token }
  const before = await (await request.get(url, { headers })).json()
  const proposalUrl = url.replace('?source_sha256=', '/proposal?source_sha256=')
  const savedProposal = await (await request.get(proposalUrl, { headers })).json()
  expect(savedProposal.assessment.original_report.prompt_version).toBe('dialogue-quality-0.2.0')
  expect(savedProposal.assessment.proposed_report.prompt_version).toBe('dialogue-quality-0.2.0')
  expect(savedProposal.assessment.original_report.rubric_version).toBe('dialogue-quality-0.2')
  expect(savedProposal.assessment.proposed_report.rubric_version).toBe('dialogue-quality-0.2')
  expect(savedProposal.proposal.prompt_version).toBe('dialogue-wording-proposal-0.2')
  expect(savedProposal.proposal.edits[0].after).toBe('嗯，' + savedProposal.proposal.edits[0].before)
  await page.goto('/chapter-experiment')
  await page.getByLabel('项目 ID').fill(binding.project_id)
  await page.getByLabel('运行 ID').fill(binding.run_id)
  await page.getByLabel('原文 SHA256').fill(binding.source_sha256)
  await page.getByLabel('访问令牌').fill(token)
  await page.getByRole('button', { name: '读取操作状态' }).click()
  const panel = page.getByRole('region', { name: '隔离提案对照' })
  await panel.getByRole('button', { name: '读取已保存提案' }).click()
  await expect(panel.getByRole('status')).toHaveText('存在待复核修改，尚未应用。')
  // Verify exact saved source/candidate text rather than model-written reasons.
  const source = before.snapshot.accepted_structure.dialogues.filter((line: { scene_id: string }) =>
    line.scene_id === savedProposal.proposal.scene_id) as { id: string; text: string; speaker_id: string }[]
  for (const [label, lines] of [['原稿', savedProposal.proposal.original_lines], ['提案', savedProposal.proposal.proposed_lines]] as const) {
    const literal = panel.getByRole('region', { name: `${label}字面对照` })
    expect(lines.map((line: { line_id: string }) => line.line_id).sort()).toEqual(source.map(line => line.id).sort())
    let same = 0
    for (const [index, original] of source.entries()) {
      const line = lines.find((item: { line_id: string }) => item.line_id === original.id)
      if (line.text === original.text) same++
      expect(line.speaker_id).toBe(original.speaker_id)
      const cells = literal.locator('tbody tr').nth(index).getByRole('cell')
      await expect(cells.nth(0)).toHaveText(original.id)
      await expect(cells.nth(1)).toHaveText(original.text)
      await expect(cells.nth(2)).toHaveText(line.text)
    }
    await expect(literal.getByText(`逐字相同 ${same}；文字变化 ${source.length - same}；整场缺失 0；无法确定 0`)).toBeVisible()
    await expect(literal.locator('tbody tr')).toHaveCount(source.length)
    await expect(literal.getByText(/说话人 ID 变化 0；/)).toBeVisible()
  }
  await expect(panel.getByRole('region', { name: '提案字面对照' }).getByText(savedProposal.proposal.edits[0].after, { exact: true })).toBeVisible()
  const reports = panel.getByRole('region', { name: '原稿与提案评审' })
  await expect(reports.getByRole('article', { name: '原稿评审' })).toBeVisible()
  const proposed = reports.getByRole('article', { name: '提案评审' })
  await expect(proposed.getByText(/评分提示词版本：dialogue-quality-0.2.0/)).toBeVisible()
  await expect(proposed.getByText(/引用校验不证明解释正确/)).toBeVisible()
  await expect(proposed.getByText(/历史报告：/)).toHaveCount(0)
  await expect(proposed.getByText(/发现问题（FAIL）/)).toHaveCount(5)
  await expect(proposed.getByText(/自然度：5/)).toBeVisible()
  await expect(panel.getByRole('button')).toHaveCount(1)
  expect(await (await request.get(url, { headers })).json()).toEqual(before)
  expect((await (await request.get('http://127.0.0.1:8001/health')).json()).calls).toEqual(health.calls)
  // Corrupt one frontend response: fail closed and discard previously displayed reports.
  await page.route('**/proposal?*', async route => {
    const response = await route.fetch(), value = await response.json()
    value.assessment.proposed_report = value.assessment.original_report
    await route.fulfill({ response, json: value })
  })
  await panel.getByRole('button', { name: '读取已保存提案' }).click()
  await expect(panel.getByRole('alert')).toContainText('未展示')
  await expect(reports).toHaveCount(0)
  await expect(panel.getByRole('region', { name: '原稿字面对照' })).toHaveCount(0)
  await expect(panel.getByRole('region', { name: '提案字面对照' })).toHaveCount(0)
  await page.reload()
  await expect(page.getByLabel('访问令牌')).toHaveValue('')
})

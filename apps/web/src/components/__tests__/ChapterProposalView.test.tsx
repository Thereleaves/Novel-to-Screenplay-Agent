import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import '@testing-library/jest-dom'
import ChapterProposalView from '../ChapterProposalView'
import { readChapterProposal, type ChapterState } from '@/services/chapterExperimentService'
import { validateChapterProposal, type ChapterProposal } from '@/utils/chapterProposal'
import { constraints, dimensions, type ChapterQualityReport } from '@/utils/chapterQuality'

vi.mock('@/services/chapterExperimentService', () => ({ readChapterProposal: vi.fn() }))
// The candidate validator is independently tested; isolate proposal boundary and rendering here.
vi.mock('@/utils/chapterCandidate', () => ({ readCandidate: () => ({ screenplay: { id: 'a', scenes: [
  { source_scene_id: 's', blocks: [{ block_type: 'DIALOGUE', line_id: 'l', speaker_id: 'c', text: '原稿<script>' }] },
] } }) }))
const connection = { project: 'p', run: 'r', source: 'a'.repeat(64), token: 't'.repeat(32) }
const state: ChapterState = { revision: 1, snapshot: { project_id: 'p', run_id: 'r', source_sha256: connection.source,
  status: 'COMPLETE_ANALYSIS', chapter_count: 1, accepted_chapters: 1, error: null, candidate: null, publication_allowed: false,
  accepted_structure: { characters: [], dialogues: [{ id: 'l', scene_id: 's', speaker_id: 'c', text: '原稿<script>',
    speaker_type: 'CHARACTER', review_status: 'CONFIRMED' }] },
} }
function data(): ChapterProposal {
  return { project_id: 'p', run_id: 'r', source_sha256: connection.source, revision: 1, status: 'PROPOSED', model_calls: 0,
    applied: false, automatic_publication_allowed: false, proposed_text_assessment: 'NOT_PROVIDED', assessment: null,
    candidate_sha256: 'c'.repeat(64),
    proposal: { run_id: 'r', artifact_id: 'a', scene_id: 's', status: 'PROPOSED', prompt_version: 'dialogue-wording-proposal-0.2',
      original_lines: [{ line_id: 'l', speaker_id: 'c', text: '原稿<script>' }],
      proposal_sha256: 'd'.repeat(64),
      proposed_lines: [{ line_id: 'l', speaker_id: 'c', text: '提案<script>' }],
      edits: [{ line_id: 'l', before: '原稿<script>', after: '提案<script>', reason: '测试理由' }],
      applied: false, canonical_artifact: false, requires_human_review: true,
      automatic_publication_allowed: false, semantic_fidelity: 'NOT_CERTIFIED' } }
}
afterEach(() => { cleanup(); vi.resetAllMocks() })

it('reads explicitly and displays safe before/after without apply control', async () => {
  vi.mocked(readChapterProposal).mockResolvedValue(data())
  const { container } = render(<ChapterProposalView state={state} connection={connection} />)
  expect(readChapterProposal).not.toHaveBeenCalled()
  fireEvent.click(screen.getByText('读取已保存提案'))
  await screen.findByText('存在待复核修改，尚未应用。')
  const edit = screen.getByRole('heading', { name: '台词：l' }).closest('article')!
  expect(within(edit).getByText('提案<script>')).toBeInTheDocument()
  expect(within(edit).getByText('原稿<script>')).toBeInTheDocument()
  expect(container.querySelector('script')).toBeNull()
  expect(screen.getAllByRole('button')).toHaveLength(1)
  expect(screen.getByText(/原稿评分不能作为修改后文本的评分/)).toBeInTheDocument()
})

function assessed(): ChapterProposal {
  const value = data(), proposal = value.proposal!
  const report = (text: string, input: string): ChapterQualityReport => {
    const evidence = [{ line_id: 'l', quote: text }], opinion = { reason: '测试理由', evidence }
    return { scene_id: 's', artifact_id: 'a', run_id: 'r', prompt_version: 'dialogue-quality-0.1.2', rubric_version: 'dialogue-quality-0.1',
      input_sha256: input.repeat(64), rubric_sha256: 'e'.repeat(64), evaluation_scope: 'FULL_SCENE', scope: 'MODEL_OPINION_NOT_SEMANTIC_CERTIFICATION',
      requires_human_review: true, unsupported_score_dimensions: [], suggestions_actionable: false, automatic_publication_allowed: false,
      assessment: { dimensions: Object.fromEntries(Object.keys(dimensions).map(name => [name, { ...opinion, score: 5, suggestion: '待复核' }])),
        constraints: Object.fromEntries(constraints.map(name => [name, { ...opinion, result: 'FAIL' as const }])) } }
  }
  value.proposed_text_assessment = 'ASSESSED_MODEL_OPINION'
  value.assessment = { binding: { project_id: 'p', run_id: 'r', source_sha256: connection.source, revision: 1, candidate_sha256: value.candidate_sha256 },
    proposal_sha256: proposal.proposal_sha256, protocol: 'SEPARATE_CALLS_ORIGINAL_THEN_PROPOSED_V1', evaluator_independence: 'NOT_ESTABLISHED',
    original_report: report(proposal.original_lines[0].text, '1'), proposed_report: report(proposal.proposed_lines[0].text, '2') }
  return value
}

it('shows separately bound reports with FAIL ahead of high scores, never an apply button', async () => {
  vi.mocked(readChapterProposal).mockResolvedValue(assessed())
  render(<ChapterProposalView state={state} connection={connection} />)
  fireEvent.click(screen.getByText('读取已保存提案'))
  const panel = await screen.findByRole('region', { name: '原稿与提案评审' })
  expect(within(panel).getByText(/未建立裁判独立性/)).toBeInTheDocument()
  const after = within(panel).getByRole('article', { name: '提案评审' })
  expect(within(after).getAllByText(/发现问题（FAIL）/)).toHaveLength(5)
  expect(within(after).getByText('自然度：5 / 5')).toBeInTheDocument()
  expect(after.textContent!.indexOf('硬约束检查')).toBeLessThan(after.textContent!.indexOf('自然度'))
  expect(screen.getAllByRole('button')).toHaveLength(1)
})

it.each(['revision', 'proposal_hash', 'reuse_original', 'swap', 'quote', 'rubric', 'mixed_prompt', 'mixed_rubric', 'scope', 'protocol', 'independence', 'hidden', 'missing'])('rejects paired report %s', field => {
  const value = assessed(), pair = value.assessment!
  if (field === 'revision') pair.binding.revision++
  if (field === 'proposal_hash') pair.proposal_sha256 = '0'.repeat(64)
  if (field === 'reuse_original') pair.proposed_report = pair.original_report
  if (field === 'swap') [pair.original_report, pair.proposed_report] = [pair.proposed_report, pair.original_report]
  if (field === 'quote') pair.proposed_report.assessment.dimensions.naturalness.evidence[0].quote = '无关引用'
  if (field === 'rubric') pair.proposed_report.rubric_sha256 = '0'.repeat(64)
  if (field === 'mixed_prompt') pair.proposed_report.prompt_version = 'dialogue-quality-0.1.3'
  if (field === 'mixed_rubric') {
    pair.original_report.prompt_version = pair.proposed_report.prompt_version = 'dialogue-quality-0.2.0'
    pair.proposed_report.rubric_version = 'dialogue-quality-0.2'
  }
  if (field === 'scope') pair.proposed_report.evaluation_scope = 'EXCERPT'
  if (field === 'protocol') Object.assign(pair, { protocol: 'BLINDED' })
  if (field === 'independence') Object.assign(pair, { evaluator_independence: 'INDEPENDENT' })
  if (field === 'hidden') value.proposed_text_assessment = 'NOT_PROVIDED'
  if (field === 'missing') value.assessment = null
  expect(() => validateChapterProposal(value, state, connection)).toThrow('未展示')
})

it.each(['dialogue-quality-0.1.2', 'dialogue-quality-0.1.3', 'dialogue-quality-0.2.0'])('shows actual edits beside inaccurate %s opinions without hiding either', async version => {
  const value = assessed(), pair = value.assessment!
  pair.original_report.prompt_version = pair.proposed_report.prompt_version = version
  if (version === 'dialogue-quality-0.2.0') pair.original_report.rubric_version = pair.proposed_report.rubric_version = 'dialogue-quality-0.2'
  pair.proposed_report.assessment.constraints['遵守用户确认的改编规则'].reason = '待评台词未发生改写。'
  const before = JSON.stringify(value)
  vi.mocked(readChapterProposal).mockResolvedValue(value)
  render(<ChapterProposalView state={state} connection={connection} />)
  fireEvent.click(screen.getByText('读取已保存提案'))
  await screen.findByText('存在待复核修改，尚未应用。')
  const panel = screen.getByRole('article', { name: '提案评审' })
  expect(within(panel).getByText('待评台词未发生改写。')).toBeInTheDocument()
  expect(within(panel).getByText(/引用校验不证明解释正确/)).toBeInTheDocument()
  const original = screen.getByRole('region', { name: '原稿字面对照' })
  const proposed = screen.getByRole('region', { name: '提案字面对照' })
  expect(within(original).getByText('逐字相同 1；文字变化 0；整场缺失 0；无法确定 0')).toBeInTheDocument()
  expect(within(proposed).getByText('逐字相同 0；文字变化 1；整场缺失 0；无法确定 0')).toBeInTheDocument()
  expect(within(proposed).getByText('原稿<script>')).toBeInTheDocument()
  expect(within(proposed).getByText('提案<script>')).toBeInTheDocument()
  expect(screen.getAllByRole('button')).toHaveLength(1)
  expect(JSON.stringify(value)).toBe(before)
})

it('clears a previously valid pair when the next read fails', async () => {
  vi.mocked(readChapterProposal).mockResolvedValueOnce(assessed()).mockRejectedValueOnce(new Error('读取失败'))
  render(<ChapterProposalView state={state} connection={connection} />)
  fireEvent.click(screen.getByText('读取已保存提案'))
  await screen.findByRole('region', { name: '原稿与提案评审' })
  fireEvent.click(screen.getByText('读取已保存提案'))
  await screen.findByRole('alert')
  expect(screen.queryByRole('region', { name: '原稿与提案评审' })).not.toBeInTheDocument()
  expect(screen.queryByRole('region', { name: '原稿字面对照' })).not.toBeInTheDocument()
  expect(screen.queryByRole('region', { name: '提案字面对照' })).not.toBeInTheDocument()
})

it.each([
  { originalScore: 4, proposedScore: 3, version: 'dialogue-quality-0.1.2' },
  { originalScore: 5, proposedScore: 5, version: 'dialogue-quality-0.1.3' },
])('keeps $version scores $originalScore/$proposedScore unapplied even when all constraints say PASS', async ({ originalScore, proposedScore, version }) => {
  const value = assessed(), pair = value.assessment!
  for (const [report, score] of [[pair.original_report, originalScore], [pair.proposed_report, proposedScore]] as const) {
    report.prompt_version = version
    report.requires_human_review = false
    for (const item of Object.values(report.assessment.constraints)) item.result = 'PASS'
    for (const item of Object.values(report.assessment.dimensions)) item.score = score
  }
  pair.original_report.assessment.constraints['关键对白不遗漏'].reason = '原始模型理由：个别措辞略有差异。'
  vi.mocked(readChapterProposal).mockResolvedValue(value)
  render(<ChapterProposalView state={state} connection={connection} />)
  fireEvent.click(screen.getByText('读取已保存提案'))
  await screen.findByText('存在待复核修改，尚未应用。')
  expect(within(screen.getByRole('article', { name: '原稿评审' })).getByText(`自然度：${originalScore} / 5`)).toBeInTheDocument()
  expect(within(screen.getByRole('article', { name: '提案评审' })).getByText(`自然度：${proposedScore} / 5`)).toBeInTheDocument()
  expect(screen.getByText('原始模型理由：个别措辞略有差异。')).toBeInTheDocument()
  expect(within(screen.getByRole('region', { name: '原稿字面对照' })).getByText(
    '逐字相同 1；文字变化 0；整场缺失 0；无法确定 0')).toBeInTheDocument()
  expect(screen.getAllByText(/引用校验不证明解释正确/)).toHaveLength(2)
  expect(screen.getAllByText(/未触发（不等于人工签收）/)).toHaveLength(2)
  expect(screen.getByText(/不自动采纳任何版本/)).toBeInTheDocument()
  expect(screen.getAllByRole('button')).toHaveLength(1)
})

it('distinguishes no proposal from an explicit no-change decision', async () => {
  const absent = { ...data(), status: 'NO_PROPOSAL', proposal: null }
  vi.mocked(readChapterProposal).mockResolvedValueOnce(absent)
  render(<ChapterProposalView state={state} connection={connection} />)
  fireEvent.click(screen.getByText('读取已保存提案'))
  await screen.findByText('没有已配置的提案，不代表无需修改。')
  const unchanged = data()
  unchanged.status = 'NO_CHANGE'; unchanged.proposal!.status = 'NO_CHANGE'
  unchanged.proposal!.edits = []; unchanged.proposal!.proposed_lines = unchanged.proposal!.original_lines
  vi.mocked(readChapterProposal).mockResolvedValueOnce(unchanged)
  fireEvent.click(screen.getByText('读取已保存提案'))
  await screen.findByText('本次提案未建议修改，原稿保持不变。')
})

it('aborts old responses and removes displayed results on revision changes', async () => {
  let resolve!: (value: unknown) => void
  vi.mocked(readChapterProposal).mockReturnValueOnce(new Promise(done => { resolve = done }))
  const view = render(<ChapterProposalView state={state} connection={connection} />)
  fireEvent.click(screen.getByText('读取已保存提案'))
  const signal = vi.mocked(readChapterProposal).mock.calls[0][1]!
  view.rerender(<ChapterProposalView state={{ ...state, revision: 2 }} connection={connection} />)
  expect(signal.aborted).toBe(true)
  await act(async () => { resolve(data()) })
  expect(screen.queryByText('提案<script>')).not.toBeInTheDocument()
  expect(screen.queryByRole('region', { name: '原稿字面对照' })).not.toBeInTheDocument()
})

it.each(['revision', 'connection'])('removes already displayed literal comparisons on %s change', async field => {
  vi.mocked(readChapterProposal).mockResolvedValue(assessed())
  const view = render(<ChapterProposalView state={state} connection={connection} />)
  fireEvent.click(screen.getByText('读取已保存提案'))
  await screen.findByRole('region', { name: '原稿字面对照' })
  view.rerender(<ChapterProposalView state={field === 'revision' ? { ...state, revision: 2 } : state}
    connection={field === 'connection' ? { ...connection, token: 'new-token' } : connection} />)
  expect(screen.queryByRole('region', { name: '原稿字面对照' })).not.toBeInTheDocument()
  expect(screen.queryByRole('region', { name: '提案字面对照' })).not.toBeInTheDocument()
})

it.each(['revision', 'run', 'original', 'speaker', 'after', 'status', 'applied', 'version'])('rejects %s tampering', field => {
  const value = data()
  if (field === 'revision') value.revision++
  if (field === 'run') value.run_id = 'other'
  if (field === 'original') value.proposal!.original_lines[0].text = 'fake'
  if (field === 'speaker') value.proposal!.proposed_lines[0].speaker_id = 'other'
  if (field === 'after') value.proposal!.edits[0].after = 'mismatch'
  if (field === 'status') value.status = 'NO_CHANGE'
  if (field === 'applied') Object.assign(value.proposal!, { applied: true })
  if (field === 'version') value.proposal!.prompt_version = 'old'
  expect(() => validateChapterProposal(value, state, connection)).toThrow('未展示')
})

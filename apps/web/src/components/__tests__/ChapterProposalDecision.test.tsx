import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import '@testing-library/jest-dom'
import ChapterProposalDecision from '../ChapterProposalDecision'
import { readProposalReview, submitProposalDecision, type ChapterState } from '@/services/chapterExperimentService'
import type { ChapterProposal } from '@/utils/chapterProposal'
import { reviewedState, type ReviewContext, type DecisionReceipt } from '@/utils/proposalDecision'
import { candidateJson, candidateParagraphs } from '@/utils/chapterCandidate'

vi.mock('@/services/chapterExperimentService', () => ({ readProposalReview: vi.fn(), submitProposalDecision: vi.fn() }))
const h = (n: string) => n.repeat(64)
const connection = { project: 'p', run: 'r', source: h('a'), token: 't'.repeat(32) }
function fixture() {
  const binding = { project_id: 'p', run_id: 'r', source_sha256: h('a'), revision: 2, candidate_sha256: h('b') }
  const state: ChapterState = { revision: 2, snapshot: { project_id: 'p', run_id: 'r', source_sha256: h('a'),
    status: 'COMPLETE_ANALYSIS', error: null, candidate: null, publication_allowed: false, generation_outcome: 'READY_CANDIDATE',
    chapter_count: 1, accepted_chapters: 1, accepted_structure: { characters: [{ id: 'c', canonical_name: '苏晚' }], dialogues: [] } },
    generation_result: { outcome: 'READY_CANDIDATE', candidate: { source_artifact_id: 'src', target_format: 'short_drama',
      screenplay: { id: 'screenplay:p:r', project_id: 'p', scenes: [{ id: 's', source_scene_id: 'source:s', blocks: [
        { id: 'b', scene_id: 's', block_type: 'DIALOGUE', line_id: 'l', speaker_id: 'c', text: '等等。',
          transformation_type: 'QUOTE', rationale: null, source_span_ids: ['span'] },
      ] }] }, rolebooks: [{ character_id: 'c', project_id: 'p', scenes: [{ core: { scene_id: 's', character_id: 'c',
        lines: [{ line_id: 'l', text: '等等。' }] } }] }], validation: { passed: true, issues: [] } } } }
  const proposal = { ...binding, status: 'PROPOSED', proposal: { proposal_sha256: h('c'),
    edits: [{ line_id: 'l', before: '等等。', after: '等等！', reason: 'synthetic test' }] } } as ChapterProposal
  const context: ReviewContext = { binding, proposal_sha256: h('c'), context_sha256: h('d'), state: 'NEEDS_REVIEW',
    risks: [{ id: h('e'), side: 'proposed', code: 'MODEL_CONSTRAINT_UNCERTAIN', target: '事实', severity: 'REVIEW' }],
    checklist: ['facts', 'speaker', 'negation', 'order', 'repetition'].map(key => ({ key, label: key })), existing: null }
  const receipt: DecisionReceipt = { kind: 'PROPOSAL_DECISION', decision_id: h('f'), context_sha256: h('d'),
    parent_binding: binding, proposal_sha256: h('c'), decision: 'CONFIRM', reviewer: 'synthetic fixture', reason: '仅测试，不是真人签收',
    published: false, original_unchanged: true, human_identity_verified: false, model_calls: 0,
    version_id: `reviewed:${h('1')}`, candidate: structuredClone(state.generation_result!.candidate) }
  const screenplay = receipt.candidate!.screenplay as { scenes: { blocks: Record<string, unknown>[] }[] }
  Object.assign(screenplay.scenes[0].blocks[0], { text: '等等！', transformation_type: 'PARAPHRASE',
    rationale: 'Explicitly reviewed dialogue proposal; not a verbatim quotation.' })
  const books = receipt.candidate!.rolebooks as { scenes: { core: { lines: { text: string }[] } }[] }[]
  books[0].scenes[0].core.lines[0].text = '等等！'
  return { state, proposal, context, receipt }
}
afterEach(() => { cleanup(); vi.resetAllMocks() })
it('requires explicit reads, every check, review notes and deliberate confirm; preserves original', async () => {
  const f = fixture(), before = JSON.stringify(f.state)
  vi.mocked(readProposalReview).mockResolvedValue(f.context)
  vi.mocked(submitProposalDecision).mockResolvedValue(f.receipt)
  render(<ChapterProposalDecision {...f} connection={connection} />)
  expect(readProposalReview).not.toHaveBeenCalled()
  fireEvent.click(screen.getByText('读取复核记录'))
  const confirm = await screen.findByText('确认并生成独立候选版本')
  expect(confirm).toBeDisabled()
  fireEvent.change(screen.getByLabelText('复核者姓名'), { target: { value: 'synthetic fixture' } })
  fireEvent.change(screen.getByLabelText('决定说明'), { target: { value: '仅测试' } })
  screen.getAllByRole('checkbox').forEach(c => fireEvent.click(c))
  expect(confirm).toBeDisabled()
  fireEvent.change(screen.getByLabelText('该项复核依据'), { target: { value: '测试依据' } })
  expect(confirm).toBeEnabled(); expect(submitProposalDecision).not.toHaveBeenCalled()
  fireEvent.click(confirm)
  await screen.findByText(/已保存独立候选版本/)
  expect(submitProposalDecision).toHaveBeenCalledTimes(1)
  expect(screen.getByText('下载候选 Word')).toBeInTheDocument()
  expect(JSON.stringify(f.state)).toBe(before)
  const next = reviewedState(f.receipt, f.context, f.proposal, f.state)!
  expect(JSON.parse(candidateJson(next)).reviewed_version.version_id).toBe(f.receipt.version_id)
  expect(candidateParagraphs(next, 'c').map(p => p.text).join('\n')).toContain('等等！')
  expect(candidateParagraphs(next).map(p => p.text).join('\n')).toContain('未做身份认证')
})
it('blocks confirm but permits rejection without falsely checking risks', async () => {
  const f = fixture(); f.context.state = 'BLOCKED'; f.context.risks[0].severity = 'BLOCK'
  f.receipt.decision = 'REJECT'; f.receipt.version_id = null; f.receipt.candidate = null
  vi.mocked(readProposalReview).mockResolvedValue(f.context); vi.mocked(submitProposalDecision).mockResolvedValue(f.receipt)
  render(<ChapterProposalDecision {...f} connection={connection} />)
  fireEvent.click(screen.getByText('读取复核记录')); await screen.findByText(/存在阻挡/)
  fireEvent.change(screen.getByLabelText('复核者姓名'), { target: { value: 'fixture' } })
  fireEvent.change(screen.getByLabelText('决定说明'), { target: { value: '拒绝测试' } })
  expect(screen.getByText('确认并生成独立候选版本')).toBeDisabled()
  fireEvent.click(screen.getByText('拒绝提案，保留原稿')); await screen.findByText(/已拒绝提案/)
  expect(screen.queryByText('下载候选 Word')).toBeNull()
  expect(vi.mocked(submitProposalDecision).mock.calls[0][1].checks).toEqual({})
})
it('restores a saved decision on explicit read without submitting it again', async () => {
  const f = fixture(); f.context.existing = f.receipt
  vi.mocked(readProposalReview).mockResolvedValue(f.context)
  render(<ChapterProposalDecision {...f} connection={connection} />)
  fireEvent.click(screen.getByText('读取复核记录')); await screen.findByText(/已保存独立候选版本/)
  expect(submitProposalDecision).not.toHaveBeenCalled()
})
it('aborts stale reads after a revision change', async () => {
  const f = fixture(); let resolve!: (value: unknown) => void
  vi.mocked(readProposalReview).mockReturnValue(new Promise(done => { resolve = done }))
  const view = render(<ChapterProposalDecision {...f} connection={connection} />)
  fireEvent.click(screen.getByText('读取复核记录'))
  const signal = vi.mocked(readProposalReview).mock.calls[0][1]!
  view.rerender(<ChapterProposalDecision {...f} state={{ ...f.state, revision: 3 }} connection={connection} />)
  await act(async () => { resolve(f.context) })
  expect(signal.aborted).toBe(true); expect(screen.queryByText('确认并生成独立候选版本')).toBeNull()
})
it.each(['context', 'revision', 'published', 'no_role', 'unrelated', 'unconfirmed', 'quote'])('rejects invalid version %s', mutation => {
  const f = fixture(), r = f.receipt
  if (mutation === 'context') r.context_sha256 = h('0')
  if (mutation === 'revision') r.parent_binding = { ...r.parent_binding, revision: 3 }
  if (mutation === 'published') Object.assign(r, { published: true })
  if (mutation === 'no_role') r.candidate!.rolebooks = []
  if (mutation === 'unconfirmed') Object.assign(r, { decision: 'AUTOMATIC' })
  const block = (r.candidate!.screenplay as { scenes: { blocks: Record<string, unknown>[] }[] }).scenes[0].blocks[0]
  if (mutation === 'unrelated') block.source_span_ids = ['foreign']
  if (mutation === 'quote') block.transformation_type = 'QUOTE'
  expect(() => reviewedState(r, f.context, f.proposal, f.state)).toThrow()
})

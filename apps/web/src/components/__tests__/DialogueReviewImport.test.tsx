import { act, fireEvent, render, screen } from '@testing-library/react'
import '@testing-library/jest-dom/vitest'
import { expect, it } from 'vitest'
import DialogueReviewImport from '../DialogueReviewImport'
import { inspectDialogueReview } from '@/utils/dialogueReviewImport'
import type { ChapterCandidate } from '@/utils/chapterCandidate'

const candidate = { screenplay: { id: 'artifact', scenes: [{ id: 'scene', blocks: [
  { block_type: 'DIALOGUE', speaker_id: 'character', text: '<script>hello</script>' },
] }] } } as ChapterCandidate
function report() {
  const entry = { identity: { run_id: 'run', artifact_id: 'artifact', scene_id: 'scene' },
    payload: { lines: [{ line_id: 'L0001', speaker: 'P1', text: '<script>hello</script>' }] } }
  return { kind: 'OFFLINE_READ_ONLY_DIALOGUE_REVIEW', read_only: true, model_calls: 0,
    decision: 'KEEP_ORIGINAL', applied: false, published: false, semantic_fidelity_certified: false,
    quality_improvement_established: false, provenance: { report: 'local/result.json' },
    cases: [{ case_id: 'case', candidates: { original: structuredClone(entry), proposed: structuredClone(entry) } }] }
}
function select(value: unknown, size = 100) {
  fireEvent.change(screen.getByLabelText('选择离线诊断 JSON'), { target: { files: [{
    size, text: async () => JSON.stringify(value),
  }] } })
}
it('compares identity and exact anonymous lines without mutating either input', () => {
  const data = report(), before = JSON.stringify([data, candidate])
  expect(inspectDialogueReview(data, candidate, 'run').cases[0].matches).toEqual(['原稿', '改稿'])
  expect(JSON.stringify([data, candidate])).toBe(before)
})
it.each(['run', 'artifact', 'scene', 'text', 'speaker', 'order'])('does not match altered %s', field => {
  const data = report(), entry = data.cases[0].candidates.original
  if (field === 'run') entry.identity.run_id = 'other'
  if (field === 'artifact') entry.identity.artifact_id = 'other'
  if (field === 'scene') entry.identity.scene_id = 'other'
  if (field === 'text') entry.payload.lines[0].text += ' changed'
  if (field === 'speaker') entry.payload.lines[0].speaker = 'P2'
  if (field === 'order') entry.payload.lines[0].line_id = 'L0002'
  expect(inspectDialogueReview(data, candidate, 'run').cases[0].matches).toEqual(['改稿'])
})
it.each(['published', 'applied', 'semantic_fidelity_certified', 'quality_improvement_established'])('rejects unsafe %s', field => {
  expect(() => inspectDialogueReview({ ...report(), [field]: true }, candidate, 'run')).toThrow()
})
it('rejects duplicate and missing cases', () => {
  const data = report(); data.cases.push(data.cases[0])
  expect(() => inspectDialogueReview(data, candidate, 'run')).toThrow()
  expect(() => inspectDialogueReview({}, candidate, 'run')).toThrow()
})
it('renders only escaped local file text, no approval or links', async () => {
  const { container } = render(<DialogueReviewImport candidate={candidate} runId="run" />)
  select(report())
  expect(await screen.findByText(/候选身份及台词匹配/)).toBeInTheDocument()
  expect(container.querySelector('script')).toBeNull()
  expect(container.querySelector('a,button')).toBeNull()
  expect(screen.getByText(/此处不验证证据目录或文件真实性/)).toBeInTheDocument()
})
it('shows unrelated reports explicitly and clears them on candidate change', async () => {
  const { rerender } = render(<DialogueReviewImport candidate={candidate} runId="other" />)
  select(report())
  expect(await screen.findByText(/不属于当前候选/)).toBeInTheDocument()
  rerender(<DialogueReviewImport candidate={candidate} runId="run" />)
  expect(screen.queryByText(/文件声明来源/)).toBeNull()
})
it('rejects oversized files and malformed input without retaining previous data', async () => {
  render(<DialogueReviewImport candidate={candidate} runId="run" />)
  select(report()); await screen.findByText(/文件声明来源/)
  select(report(), 2_000_001); await screen.findByRole('alert')
  expect(screen.queryByText(/文件声明来源/)).toBeNull()
  select({}); await screen.findByRole('alert')
})
it('ignores a delayed read after switching runs', async () => {
  const { rerender } = render(<DialogueReviewImport candidate={candidate} runId="run" />)
  let finish!: (value: string) => void
  fireEvent.change(screen.getByLabelText('选择离线诊断 JSON'), { target: { files: [{ size: 100,
    text: () => new Promise<string>(resolve => { finish = resolve }),
  }] } })
  rerender(<DialogueReviewImport candidate={candidate} runId="other" />)
  await act(async () => { finish(JSON.stringify(report())) })
  expect(screen.queryByText(/文件声明来源/)).toBeNull()
})

function singleReport() {
  const entry = report().cases[0].candidates.original
  return { ...report(), cases: undefined, kind: 'OFFLINE_SINGLE_CANDIDATE_DIAGNOSTIC_REVIEW',
    candidate: { ...entry, identity: { ...entry.identity, source_scene_id: 'source' },
      original_line_identity: [{ line_id: 'line', speaker_id: 'character', text: '<script>hello</script>' }] },
    source: {}, diagnostic: { kind: 'SAVED_CHAPTER_SINGLE_SCENE_DIAGNOSTIC_V1', screenplay_scene_id: 'scene',
      source_scene_id: 'source', published: false, applied: false, automatic_publication_allowed: false, decision: 'KEEP_ORIGINAL' } }
}
function singleCandidate() {
  const value = structuredClone(candidate)
  value.screenplay.scenes![0].source_scene_id = 'source'
  value.screenplay.scenes![0].blocks![0].line_id = 'line'
  return value
}
it('shows single candidate honestly, not a fabricated original/proposed pair', async () => {
  render(<DialogueReviewImport candidate={singleCandidate()} runId="run" />)
  select(singleReport())
  expect(await screen.findByText('单候选诊断（不是原稿/改稿比较）')).toBeInTheDocument()
  expect(screen.getByText(/候选身份及台词匹配：已保存候选/)).toBeInTheDocument()
})
it.each(['source_scene', 'speaker', 'line'])('single diagnostic rejects mismatched %s even when anonymous text matches', field => {
  const value = singleReport()
  if (field === 'source_scene') {
    value.candidate.identity.source_scene_id = 'different'
    value.diagnostic.source_scene_id = 'different'
  }
  if (field === 'speaker') value.candidate.original_line_identity[0].speaker_id = 'other'
  if (field === 'line') value.candidate.original_line_identity[0].line_id = 'other'
  expect(inspectDialogueReview(value, singleCandidate(), 'run').cases[0].matches).toEqual([])
})
it('rejects inconsistent single diagnostic scene declaration', () => {
  const value = singleReport(); value.diagnostic.screenplay_scene_id = 'different'
  expect(() => inspectDialogueReview(value, singleCandidate(), 'run')).toThrow()
})

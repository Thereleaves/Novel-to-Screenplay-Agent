import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import ChapterEntityIdentityReview from '../ChapterEntityIdentityReview'
import type { ChapterState } from '@/services/chapterExperimentService'

function fixture(): ChapterState {
  return { revision: 2, source_spans: [{ id: 'old', original_text: '老陈就是陈岳。' },
    { id: 'current', original_text: '老陈说话。' }, { id: 'future', original_text: '未来内容' }],
  snapshot: { project_id: 'p', run_id: 'r', source_sha256: 'a'.repeat(64), status: 'WAITING_REVIEW',
    chapter_count: 3, accepted_chapters: 1, error: null, publication_allowed: false,
    accepted_structure: { characters: [{ id: 'global', canonical_name: '陈岳' }], dialogues: [], scenes: [
      { id: 's', chapter_id: 'c', source_span_ids: ['old'], location: null, time_of_day: null }] },
    candidate: { pending_review_ids: ['structure-issue:p:0'], story_structure: null,
      structure_review_snapshot: { source_spans: [{ id: 'current' }] },
      structure_core: { structure: { characters: [{ id: 'local', canonical_name: '老陈' }], dialogues: [] },
        pending_review_ids: ['structure-issue:p:0'], unresolved: [{ kind: 'ENTITY_UNSURE', mention: '老陈' }] } } } }
}
afterEach(cleanup)
function fill() {
  fireEvent.change(screen.getByLabelText('身份复核目标'), { target: { value: 'global' } })
  fireEvent.change(screen.getByLabelText('身份引用段落'), { target: { value: 'old' } })
  fireEvent.change(screen.getByLabelText('身份逐字证据'), { target: { value: '老陈就是陈岳。' } })
  fireEvent.change(screen.getByLabelText('身份判断理由'), { target: { value: '原文明确身份' } })
  fireEvent.click(screen.getByRole('checkbox'))
}
it('requires explicit source-bound confirmation and submits exactly one identity decision', () => {
  const submit = vi.fn()
  render(<ChapterEntityIdentityReview state={fixture()} disabled={false} submit={submit} />)
  expect(screen.getByRole('button')).toBeDisabled()
  expect(screen.queryByRole('option', { name: 'future' })).toBeNull()
  fill(); fireEvent.click(screen.getByRole('button'))
  expect(submit).toHaveBeenCalledExactlyOnceWith({ decision: { review_id: 'structure-issue:p:0',
    local_character_id: 'local', target_character_id: 'global', reason: '原文明确身份',
    citations: [{ span_id: 'old', quote: '老陈就是陈岳。' }] } })
  fireEvent.change(screen.getByLabelText('身份逐字证据'), { target: { value: '伪造' } })
  fireEvent.click(screen.getByRole('checkbox'))
  expect(screen.getByRole('button')).toBeDisabled()
})
it('revision remount clears choices, while busy state prevents submission', () => {
  const submit = vi.fn(), value = fixture()
  const { rerender } = render(<ChapterEntityIdentityReview key={2} state={value} disabled={false} submit={submit} />)
  fill()
  rerender(<ChapterEntityIdentityReview key={2} state={value} disabled submit={submit} />)
  expect(screen.getByRole('button')).toBeDisabled()
  rerender(<ChapterEntityIdentityReview key={3} state={{ ...value, revision: 3 }} disabled={false} submit={submit} />)
  expect(screen.getByLabelText('身份复核目标')).toHaveValue('')
  expect(screen.getByRole('checkbox')).not.toBeChecked()
  expect(submit).not.toHaveBeenCalled()
})
it.each(['multiple', 'pending', 'ambiguous'])('leaves unsupported %s case blocked', damage => {
  const value = fixture(), core = value.snapshot.candidate!.structure_core
  if (damage === 'multiple') core.unresolved.push({ kind: 'ENTITY_UNSURE', mention: '另一个人' })
  if (damage === 'pending') core.pending_review_ids.push('character-review')
  if (damage === 'ambiguous') core.structure!.characters.push({ id: 'other', canonical_name: '老陈' })
  render(<ChapterEntityIdentityReview state={value} disabled={false} submit={vi.fn()} />)
  expect(screen.queryByRole('button')).toBeNull()
  expect(screen.getByText(/人物身份仍被阻挡/)).toBeInTheDocument()
})

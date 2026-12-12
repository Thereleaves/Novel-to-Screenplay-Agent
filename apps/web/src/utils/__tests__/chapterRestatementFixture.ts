import type { ChapterState } from '@/services/chapterExperimentService'
import type { RestatementDraft } from '../chapterRestatement'

export function fixture() {
  const spans = [{ id: 'src:book:0:0', original_text: '苏晚说：“我记住了。”', normalized_text: '苏晚说：“我记住了。”' }]
  const scene = { start_span_id: spans[0].id, end_span_id: spans[0].id,
    summary: '苏晚回应', location: '书房', time_of_day: 'DAY', beats: ['旧要点'], cast_mentions: ['苏晚'], confidence: .95 }
  const boundary = { version: 1, confirmed_review_ids: [] as string[], source_spans: spans, raw: { scenes: [scene] } }
  const state: ChapterState = { revision: 3, source_spans: spans, snapshot: {
    project_id: 'book', run_id: 'run:book', source_sha256: 'a'.repeat(64), status: 'WAITING_REVIEW',
    error: null, chapter_count: 1, accepted_chapters: 0, publication_allowed: false,
    accepted_structure: { characters: [], dialogues: [] }, candidate: { pending_review_ids: [],
      structure_review_snapshot: boundary, story_structure: null,
      structure_core: { pending_review_ids: [], unresolved: [], structure: {
        characters: [{ id: 'char:book:0001', canonical_name: '苏晚' }], dialogues: [] } } },
  } }
  const draft: RestatementDraft = { sceneIndex: 0, summary: '苏晚说自己记住了。', location: '',
    reason: '原文未明确地点与时间，恢复为未知。', spanIds: [spans[0].id], confirmed: true, characters: {} }
  return { state, draft, boundary, scene }
}

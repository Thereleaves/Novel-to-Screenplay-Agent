import { expect, it } from 'vitest'
import { buildPartition, partitionGroups } from '../chapterPartition'
import { partitionFixture } from './chapterPartitionFixture'

it('derives disjoint complete ranges and preserves the input and character roster', () => {
  const { state, draft } = partitionFixture(), before = structuredClone(state)
  const result = buildPartition(state, draft)
  expect(result.parts.map(p => [p.start_span_id, p.end_span_id])).toEqual([
    ['src:book:0:0', 'src:book:0:0'], ['src:book:0:1', 'src:book:0:1'],
  ])
  expect(result).not.toHaveProperty('revision_kind')
  expect(result.parts.every(p => p.cast[0].name === '苏晚')).toBe(true)
  expect(result.parts[0]).not.toHaveProperty('time_of_day')
  expect(state).toEqual(before)
})

it.each(['first', 'foreign', 'duplicate', 'none', 'count', 'quote', 'no-first', 'location', 'new-cast', 'lost-cast', 'double-cast', 'reason', 'summary', 'confirmation', 'identity', 'low-scene', 'approved', 'source'])('blocks unsafe splitting: %s', kind => {
  const { state, draft, scene, boundary } = partitionFixture()
  if (kind === 'first') draft.cutBeforeIds = ['src:book:0:0']
  if (kind === 'foreign') draft.cutBeforeIds = ['foreign']
  if (kind === 'duplicate') draft.cutBeforeIds.push(draft.cutBeforeIds[0])
  if (kind === 'none') draft.cutBeforeIds = []
  if (kind === 'count') draft.parts.pop()
  if (kind === 'quote') draft.parts[0].spanIds = ['src:book:0:1']
  if (kind === 'no-first') draft.parts[0].spanIds = []
  if (kind === 'location') draft.parts[0].location = '庭院'
  if (kind === 'new-cast') draft.parts[0].castIds = ['new']
  if (kind === 'lost-cast') draft.parts.forEach(p => { p.castIds = [] })
  if (kind === 'double-cast') draft.parts[0].castIds.push('char:book:0001')
  if (kind === 'reason') draft.parts[0].reason = '短'
  if (kind === 'summary') draft.parts[0].summary = ''
  if (kind === 'confirmation') draft.confirmed = false
  if (kind === 'identity') state.snapshot.candidate!.pending_review_ids = ['char:book:0001']
  if (kind === 'low-scene') scene.confidence = .6
  if (kind === 'approved') boundary.confirmed_review_ids = ['char:book:0001']
  if (kind === 'source') state.source_spans = []
  expect(() => buildPartition(state, draft)).toThrow()
})

it('does not claim every character appears in every new scene', () => {
  const { state, draft, boundary } = partitionFixture()
  boundary.source_spans[1].normalized_text = '次日，庭院空无一人。'
  draft.parts[1].summary = '庭院空无一人。'
  expect(() => buildPartition(state, draft)).toThrow('出场人物缺少本场引证')
  draft.parts[1].castIds = []
  expect(buildPartition(state, draft).parts[1].cast).toEqual([])
})

it('explicit pending identity uses only selected source paragraphs with the name', () => {
  const { state, draft } = partitionFixture()
  state.snapshot.candidate!.pending_review_ids = ['char:book:0001']
  draft.characters['char:book:0001'] = { confirmed: true, reason: '原文明示苏晚姓名，人工确认身份。' }
  const result = buildPartition(state, draft)
  expect(result.character_confirmations[0].citations).toHaveLength(2)
  expect(result.character_confirmations[0].character_id).toBe('char:book:0001')
})

it('sorts cut points by source order, not click order; never drops middle paragraphs', () => {
  const { state, boundary, scene } = partitionFixture()
  boundary.source_spans.push({ id: 'src:book:0:2', original_text: '苏晚离开。', normalized_text: '苏晚离开。' })
  scene.end_span_id = 'src:book:0:2'
  const groups = partitionGroups(state, 0, ['src:book:0:2', 'src:book:0:1'])
  expect(groups.flat().map(s => s.id)).toEqual(boundary.source_spans.map(s => s.id))
  expect(groups).toHaveLength(3)
})

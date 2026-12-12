import { expect, it } from 'vitest'
import { buildRestatement, restatementContext } from '../chapterRestatement'
import { fixture } from './chapterRestatementFixture'

it('preserves source and cast; does not inject time, beats, approvals or model settings', () => {
  const { state, draft } = fixture(), before = structuredClone(state)
  const decision = buildRestatement(state, draft)
  expect(decision.revision_kind).toBe('RESTATE_SINGLE_SCENE')
  expect(decision.parts[0]).toMatchObject({ start_span_id: 'src:book:0:0', end_span_id: 'src:book:0:0',
    location: null, cast: [{ name: '苏晚' }] })
  expect(decision.parts[0]).not.toHaveProperty('time_of_day')
  expect(decision.parts[0]).not.toHaveProperty('beats')
  expect(state).toEqual(before)
})

it.each(['confirmation', 'quote', 'location', 'character', 'confidence', 'summary', 'reason', 'duplicate', 'index'])('blocks invalid draft: %s', kind => {
  const { state, draft, scene } = fixture()
  if (kind === 'confirmation') draft.confirmed = false
  if (kind === 'quote') draft.spanIds = ['other']
  if (kind === 'location') draft.location = '虚构地点'
  if (kind === 'character') scene.cast_mentions = ['未知人物']
  if (kind === 'confidence') scene.confidence = .6
  if (kind === 'summary') draft.summary = ''
  if (kind === 'reason') draft.reason = '短'
  if (kind === 'duplicate') draft.spanIds.push(draft.spanIds[0])
  if (kind === 'index') draft.sceneIndex = .5
  expect(() => buildRestatement(state, draft)).toThrow()
})

it.each(['approved', 'attributed', 'source', 'scene-review', 'error', 'unresolved'])('rejects unsupported boundary: %s', kind => {
  const { state, boundary } = fixture()
  if (kind === 'approved') boundary.confirmed_review_ids.push('confirmed')
  if (kind === 'attributed') state.snapshot.candidate!.structure_review_snapshot = null
  if (kind === 'source') state.source_spans = []
  if (kind === 'scene-review') state.snapshot.candidate!.pending_review_ids = ['scene:book:0001']
  if (kind === 'error') state.snapshot.error = 'failed'
  if (kind === 'unresolved') state.snapshot.candidate!.structure_core.unresolved = [{ kind: 'CONFLICT', mention: '苏晚' }]
  expect(() => restatementContext(state)).toThrow()
})

it('requires separate explicit acknowledgement for each pending character', () => {
  const { state, draft } = fixture()
  state.snapshot.candidate!.pending_review_ids = ['char:book:0001']
  expect(() => buildRestatement(state, draft)).toThrow('低置信度人物')
  draft.characters['char:book:0001'] = { confirmed: true, reason: '原文明示苏晚姓名。' }
  expect(buildRestatement(state, draft).character_confirmations).toHaveLength(1)
})

it('rejects noop and oversized whole-paragraph quotes', () => {
  const { state, draft, scene, boundary } = fixture()
  scene.summary = draft.summary; scene.location = ''; draft.location = ''
  // Raw schema uses null for unknown location.
  Object.assign(scene, { location: null, time_of_day: 'UNKNOWN', beats: [] })
  expect(() => buildRestatement(state, draft)).toThrow('未改变')
  boundary.source_spans[0].normalized_text = '苏晚' + '字'.repeat(2000)
  expect(() => buildRestatement(state, draft)).toThrow('引证上限')
})

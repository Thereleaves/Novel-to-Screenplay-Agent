import { expect, it } from 'vitest'
import { compareLiteralDialogue } from '../dialogueLiteralComparison'

const source = (text = '好。', id = 'l1', scene = 's1', speaker: string | null = 'c1') =>
  ({ id, scene_id: scene, text, speaker_id: speaker })
const line = (text = '好。', id = 'l1', speaker: string | null = 'c1') => ({ line_id: id, text, speaker_id: speaker })

it.each(['好。', '好!', '好。 ', ' 好。', '好。\n', '好．', '好\u200b。'])('compares exact characters, not normalized text: %j', text => {
  const result = compareLiteralDialogue([source()], [line(text)], 's1')
  expect(result.rows[0].status).toBe(text === '好。' ? 'SAME' : 'CHANGED')
  expect(result.rows[0].source_text).toBe('好。')
  expect(result.rows[0].evaluated_text).toBe(text)
  expect(result.rows[0].speaker_status).toBe('SAME')
})

it('preserves meaningful repeated dialogue by ID, not wording; does not claim order verification', () => {
  const originals = [source(), source('好。', 'l2')], candidates = [line('好。', 'l2'), line()]
  const before = JSON.stringify([originals, candidates])
  const result = compareLiteralDialogue(originals, candidates, 's1')
  expect(result.counts).toEqual({ SAME: 2, CHANGED: 0, MISSING: 0, UNKNOWN: 0 })
  expect(result.rows.map(row => row.line_id)).toEqual(['l1', 'l2'])
  expect(JSON.stringify([originals, candidates])).toBe(before)
})

it.each(['s1', 's2'])('refuses duplicate source IDs even across scenes (%s)', scene => {
  const result = compareLiteralDialogue([source(), source('另一句', 'l1', scene)], [line()], 's1')
  expect(result.warning).toContain('ID 重复')
  expect(result.rows[0]).toMatchObject({ status: 'UNKNOWN', source_text: null, speaker_status: 'UNKNOWN' })
  expect(result.counts.SAME).toBe(0)
})

it.each([null, {}, [null], [{ id: 'l1', text: '好。', speaker_id: 'c1' }],
  [{ id: 'l1', scene_id: 's1', speaker_id: 'c1' }], [source(' ')], [{ ...source(), speaker_id: undefined }]])(
  'does not infer matches from malformed structured source %j', originals => {
    const result = compareLiteralDialogue(originals, [line()], 's1')
    expect(result.warning).not.toBeNull()
    expect(result.rows[0].status).toBe('UNKNOWN')
    expect(result.rows[0].source_text).toBeNull()
  })

it.each([null, {}, [null], [line(), line()], [{ ...line(), line_id: '' }],
  [{ ...line(), text: null }], [{ ...line(), speaker_id: undefined }]])('refuses invalid evaluated lines %j', evaluated => {
  const result = compareLiteralDialogue([source()], evaluated, 's1')
  expect(result.rows).toEqual([])
  expect(result.warning).not.toBeNull()
  expect(result.counts.SAME).toBe(0)
})

it('cannot match an ID to another scene or invent a match for an unknown ID', () => {
  const result = compareLiteralDialogue([source(), source('好。', 'foreign', 's2')],
    [line('好。', 'foreign'), line('好。', 'new')], 's1')
  expect(result.counts).toEqual({ SAME: 0, CHANGED: 0, MISSING: 1, UNKNOWN: 2 })
  expect(result.rows[1].explanation).toContain('禁止跨场景')
  expect(result.rows[2].explanation).toContain('没有该 ID')
  expect(result.rows.slice(1).every(row => row.source_text === null)).toBe(true)
})

it('marks an omitted source ID only for full-scene input, not a local excerpt', () => {
  expect(compareLiteralDialogue([source()], [], 's1').rows[0].status).toBe('MISSING')
  const excerpt = compareLiteralDialogue([source()], [], 's1', 'EXCERPT')
  expect(excerpt.rows[0].status).toBe('UNKNOWN')
  expect(excerpt.rows[0].explanation).toContain('不能据此断言整场遗漏')
})

it.each([[null, null, 'UNKNOWN'], ['c1', null, 'UNKNOWN'], [null, 'c1', 'UNKNOWN'], ['c1', 'c2', 'CHANGED']])(
  'keeps speaker comparison independent of equal text (%s/%s)', (original, evaluated, status) => {
    const result = compareLiteralDialogue([source('好。', 'l1', 's1', original)], [line('好。', 'l1', evaluated)], 's1')
    expect(result.rows[0].status).toBe('SAME')
    expect(result.rows[0].speaker_status).toBe(status)
  })

it('never counts an empty comparison or unavailable source as equal text', () => {
  expect(compareLiteralDialogue([], [], 's1').rows).toEqual([])
  expect(compareLiteralDialogue([], [line()], 's1').counts).toEqual({ SAME: 0, CHANGED: 0, MISSING: 0, UNKNOWN: 1 })
  expect(compareLiteralDialogue([source()], [line()], '').warning).not.toBeNull()
  expect(compareLiteralDialogue([source()], [line()], 's1', 'OTHER' as 'FULL_SCENE').warning).not.toBeNull()
})

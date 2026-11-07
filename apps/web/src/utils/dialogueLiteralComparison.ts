/** Pure, exact comparison against saved structured dialogue, not a model verdict.
 * No normalization, text-based identity matching, semantic/order checks or writes.
 */
export interface LiteralLine { line_id: string; speaker_id: string | null; text: string }
interface SourceLine { id: string; scene_id: string; speaker_id: string | null; text: string }
export type LiteralStatus = 'SAME' | 'CHANGED' | 'MISSING' | 'UNKNOWN'
export interface LiteralRow {
  line_id: string; source_text: string | null; evaluated_text: string | null
  source_speaker: string | null; evaluated_speaker: string | null
  status: LiteralStatus; speaker_status: 'SAME' | 'CHANGED' | 'UNKNOWN'; explanation: string
}
export interface LiteralComparison {
  rows: LiteralRow[]; counts: Record<LiteralStatus, number>; warning: string | null
}
const record = (value: unknown): value is Record<string, unknown> => !!value && typeof value === 'object' && !Array.isArray(value)
const id = (value: unknown): value is string => typeof value === 'string' && !!value.trim()
const speaker = (value: unknown) => value === null || id(value)
const finish = (rows: LiteralRow[], warning: string | null = null): LiteralComparison => {
  const counts = { SAME: 0, CHANGED: 0, MISSING: 0, UNKNOWN: 0 }
  for (const row of rows) counts[row.status]++
  return { rows, counts, warning }
}

export function compareLiteralDialogue(source: unknown, evaluated: unknown, sceneId: string,
  scope: 'FULL_SCENE' | 'EXCERPT' = 'FULL_SCENE'): LiteralComparison {
  if (!id(sceneId) || !['FULL_SCENE', 'EXCERPT'].includes(scope) || !Array.isArray(evaluated)
    || !evaluated.every(line => record(line) && id(line.line_id) && typeof line.text === 'string' && speaker(line.speaker_id))
    || new Set(evaluated.map(line => line.line_id)).size !== evaluated.length) {
    return finish([], '待评台词标识、内容或范围无效，无法计算字面对照。')
  }
  const lines = evaluated as LiteralLine[]
  const unknown = (line: LiteralLine, explanation: string): LiteralRow => ({ line_id: line.line_id,
    source_text: null, evaluated_text: line.text, source_speaker: null, evaluated_speaker: line.speaker_id,
    status: 'UNKNOWN', speaker_status: 'UNKNOWN', explanation })
  if (!Array.isArray(source) || !source.every(line => record(line) && id(line.id) && id(line.scene_id)
    && id(line.text) && speaker(line.speaker_id)) || new Set(source.map(line => line.id)).size !== source.length) {
    const warning = '结构化原文缺失、字段不完整或台词 ID 重复；不猜测匹配关系。'
    return finish(lines.map(line => unknown(line, warning)), warning)
  }
  const originals = source as SourceLine[], byId = new Map(lines.map(line => [line.line_id, line]))
  const inScene = originals.filter(line => line.scene_id === sceneId), matched = new Set<string>()
  const rows: LiteralRow[] = inScene.map(original => {
    const line = byId.get(original.id)
    matched.add(original.id)
    if (!line) return { line_id: original.id, source_text: original.text, evaluated_text: null,
      source_speaker: original.speaker_id, evaluated_speaker: null,
      status: scope === 'FULL_SCENE' ? 'MISSING' : 'UNKNOWN', speaker_status: 'UNKNOWN',
      explanation: scope === 'FULL_SCENE' ? '该原文台词 ID 不在整场待评列表中；不判断它是否属于关键对白。'
        : '局部节选未包含该 ID，不能据此断言整场遗漏。' }
    const same = original.text === line.text
    return { line_id: original.id, source_text: original.text, evaluated_text: line.text,
      source_speaker: original.speaker_id, evaluated_speaker: line.speaker_id,
      status: same ? 'SAME' : 'CHANGED',
      speaker_status: original.speaker_id === null || line.speaker_id === null ? 'UNKNOWN'
        : original.speaker_id === line.speaker_id ? 'SAME' : 'CHANGED',
      explanation: same ? '文本逐字相同（包含空格和标点）；不代表完整保真。' : '文本存在字面变化；不自动判断好坏或保真。' }
  })
  for (const line of lines) if (!matched.has(line.line_id)) {
    rows.push(unknown(line, originals.some(original => original.id === line.line_id)
      ? '该 ID 的原文不属于当前场景，禁止跨场景匹配。' : '结构化原文中没有该 ID，不能猜测对应原句或断言新增事实。'))
  }
  return finish(rows)
}

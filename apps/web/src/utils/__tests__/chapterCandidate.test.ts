import { expect, it } from 'vitest'
import JSZip from 'jszip'
import type { ChapterState } from '@/services/chapterExperimentService'
import { candidateJson, candidateParagraphs, readCandidate } from '../chapterCandidate'
import { chapterCandidateDocx } from '../chapterCandidateDocx'
import { performanceParagraphs } from '../chapterPerformance'

function performanceState(): ChapterState {
  const value = readingState()
  value.performance_review = { project_id: 'p', run_id: 'r', source_sha256: 'a'.repeat(64), revision: 5,
    reviewer: 'AGENT', reason: '显式表演改编', roles: [{ character_id: 'c', original_name: '苏晚', label: '小伙计', reason: '展示别名' }],
    actions: [
      { block_id: 'background', scene_id: 's', before: '往日如此。今天来了。', text: '小伙计今天来了。', note: '背景不作为现场动作', citations: [{ span_id: 'span:1', quote: '今天来了。' }] },
      { block_id: 'inner', scene_id: 's', before: '等等。', text: null, note: '心理信息未完整传达', citations: [{ span_id: 'span:1', quote: '我想：等等。' }] },
    ] }
  return value
}

it('exports explicit performance layer without mutating source or dialogue, preserving warnings', async () => {
  const value = performanceState(), before = JSON.stringify(value)
  const paragraphs = performanceParagraphs(value)
  const body = paragraphs.slice(0, paragraphs.findIndex(p => p.appendix))
  expect(body.filter(p => p.kind === 'dialogue').map(p => p.text)).toEqual(['先等等 <script> & 再说。\n第二行'])
  expect(body.some(p => p.text === '小伙计今天来了。')).toBe(true)
  expect(body.some(p => p.text.includes('内心'))).toBe(false)
  expect(paragraphs.map(p => p.text).join('\n')).toContain('心理信息未完整传达')
  expect(paragraphs.map(p => p.text).join('\n')).toContain('SOURCE_ORDER_PARTIAL')
  expect(JSON.stringify(value)).toBe(before)
  const reading = candidateParagraphs(value)
  delete value.performance_review
  expect(candidateParagraphs(value)).toEqual(reading)
  const doc = await chapterCandidateDocx(performanceState(), undefined, 'performance')
  const bytes = await new Promise<ArrayBuffer>((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result as ArrayBuffer)
    reader.onerror = () => reject(reader.error)
    reader.readAsArrayBuffer(doc)
  })
  const zip = await JSZip.loadAsync(bytes)
  expect(await zip.file('word/document.xml')!.async('string')).toContain('表演稿')
})

it.each(['missing', 'revision', 'source', 'run', 'role', 'duplicateRole', 'missingAction', 'duplicateAction', 'before', 'quote', 'span', 'dialogue'])('rejects unbound performance decisions: %s', damage => {
  const value = performanceState(), review = value.performance_review!
  if (damage === 'missing') delete value.performance_review
  if (damage === 'revision') review.revision++
  if (damage === 'source') review.source_sha256 = 'different'
  if (damage === 'run') review.run_id = 'different'
  if (damage === 'role') review.roles[0].character_id = 'unknown'
  if (damage === 'duplicateRole') review.roles.push(review.roles[0])
  if (damage === 'missingAction') review.actions.pop()
  if (damage === 'duplicateAction') review.actions.push(review.actions[0])
  if (damage === 'before') review.actions[0].before = 'changed'
  if (damage === 'quote') review.actions[0].citations[0].quote = 'invented'
  if (damage === 'span') review.actions[0].citations[0].span_id = 'unknown'
  if (damage === 'dialogue') review.actions[0].block_id = 'b2'
  expect(() => performanceParagraphs(value)).toThrow()
})

function continuedState(): ChapterState {
  const value = state()
  value.revision = 1; value.snapshot.status = 'SAVED_CONTINUATION'
  value.continuation_source = { kind: 'REVIEWED_CONTINUATION_FILE', read_only: true, model_calls: 0,
    checkpoint_persisted: false, human_signoff: false, semantic_approval: false,
    run_id: 'r', response_count: 1, report_sha256: 'a'.repeat(64), result_sha256: 'b'.repeat(64), inputs_sha256: 'c'.repeat(64),
    reviews: [{ status: 'PASS_WITH_EXPLICIT_ATTRIBUTION_REVIEW', published: false, human_signoff: false,
      semantic_approval: false, literal_audit: { status: 'REVIEW_REQUIRED' }, decisions: [
        { source_span_id: 'span:1', omitted: '苏晚回答：', decision: 'PURE_CANONICAL_SPEAKER_ATTRIBUTION_ONLY' }] }] }
  return value
}

it('continued run preserves identity, literal verdict and narrow review in reading copies', () => {
  const value = continuedState(), before = JSON.stringify(value)
  const text = candidateParagraphs(value).map(p => p.text).join('\n')
  expect(text).toContain('沿用原运行 ID')
  expect(text).toContain('REVIEW_REQUIRED')
  expect(text).toContain('苏晚回答：')
  const data = JSON.parse(candidateJson(value))
  expect(data.kind).toBe('REVIEWED_CONTINUATION_FILE_READING_COPY')
  expect(data.continuation_source).toEqual(value.continuation_source)
  expect(data.checkpoint_revision).toBeUndefined()
  expect(JSON.stringify(value)).toBe(before)
})

it.each(['missing', 'run', 'hash', 'count', 'review', 'mixed', 'writes'])('rejects invalid continuation: %s', damage => {
  const value = continuedState()
  if (damage === 'missing') delete value.continuation_source
  if (damage === 'run') value.continuation_source!.run_id = 'different'
  if (damage === 'hash') value.continuation_source!.inputs_sha256 = 'wrong'
  if (damage === 'count') value.continuation_source!.response_count = 2
  if (damage === 'review') value.continuation_source!.reviews[0].status = 'REVIEW_REQUIRED'
  if (damage === 'mixed') value.generation_source = generatedState().generation_source
  if (damage === 'writes') value.proposal_decisions_enabled = true
  expect(() => candidateJson(value)).toThrow()
})

function state(): ChapterState {
  return { revision: 5, snapshot: { project_id: 'p', run_id: 'r', source_sha256: 'a'.repeat(64),
    status: 'COMPLETE_ANALYSIS', error: null, candidate: null, chapter_count: 1, accepted_chapters: 1,
    publication_allowed: false, generation_outcome: 'READY_CANDIDATE',
    accepted_structure: { characters: [{ id: 'c', canonical_name: '苏晚' }], dialogues: [] } },
  generation_result: { outcome: 'READY_CANDIDATE', candidate: {
    source_artifact_id: 'source:p', target_format: 'short_drama',
    screenplay: { id: 'screenplay:p:r', project_id: 'p', scenes: [{ id: 's', source_scene_id: 'original:s', blocks: [
      { id: 'b1', scene_id: 's', block_type: 'SCENE_HEADING', text: '内景 - 书房 - 夜', source_span_ids: ['span:1'] },
      { id: 'b2', scene_id: 's', block_type: 'DIALOGUE', text: '先等等 <script> & 再说。\n第二行',
        line_id: 'l', speaker_id: 'c', source_span_ids: ['span:1'] },
    ] }] },
    rolebooks: [{ id: 'rb', project_id: 'p', character_id: 'c', scenes: [{ core: { character_id: 'c',
      scene_id: 's', scene_order: 0, line_ids: ['l'], lines: [{ line_id: 'l', text: '先等等 <script> & 再说。\n第二行',
        cue_anchor: { text: '开门声', line_id: null } }] }, enrichment: { objective: '等待' } }] }],
    validation: { passed: true, issues: [{ issue_code: 'SOURCE_ORDER_PARTIAL', severity: 'WARNING',
      message: '部分内容未能定位', affected_ids: ['s'], repairable: false }] },
  } } }
}

it('labels source-bound inner voice without changing the candidate text or assuming a speaker', () => {
  const value = state(), candidate = readCandidate(value)
  candidate.screenplay.scenes![0].blocks!.push({ id: 'thought', scene_id: 's', block_type: 'ACTION',
    text: '也配考我么？', line_id: 'inner', speaker_id: null, source_span_ids: ['span:1'], transformation_type: 'QUOTE' })
  value.snapshot.accepted_structure.dialogues.push({ id: 'inner', text: '也配考我么？',
    speaker_id: null, speaker_type: 'INNER_VOICE', review_status: 'NOT_REQUIRED' })
  const before = JSON.stringify(value)
  expect(candidateParagraphs(value).some(p => p.text === '【内心话（非现场对白）】也配考我么？')).toBe(true)
  expect(JSON.stringify(value)).toBe(before)
  value.snapshot.accepted_structure.dialogues = []
  expect(candidateParagraphs(value).some(p => p.text.startsWith('【内心话'))).toBe(false)
})

function readingState(): ChapterState {
  const value = state(), candidate = readCandidate(value)
  value.source_spans = [{ id: 'span:1', original_text: '往日如此。今天来了。我想：等等。' }]
  candidate.screenplay.scenes![0].blocks!.push(
    { id: 'background', scene_id: 's', block_type: 'ACTION', text: '往日如此。今天来了。', source_span_ids: ['span:1'], transformation_type: 'QUOTE' },
    { id: 'inner', scene_id: 's', block_type: 'ACTION', text: '等等。', line_id: 'inner', source_span_ids: ['span:1'], transformation_type: 'QUOTE' })
  value.snapshot.accepted_structure.dialogues.push({ id: 'inner', text: '等等。', speaker_id: null,
    speaker_type: 'INNER_VOICE', review_status: 'NOT_REQUIRED' })
  value.reading_review = { project_id: 'p', run_id: 'r', source_sha256: 'a'.repeat(64), revision: 5,
    reviewer: 'AGENT', reason: '明确背景/当次和心理归属', splits: [{ block_id: 'background', before: '往日如此。今天来了。',
      span_id: 'span:1', quote: '往日如此。今天来了。', parts: [{ kind: '背景说明', text: '往日如此。' }, { kind: '本场动作', text: '今天来了。' }] }],
    inner_owners: [{ line_id: 'inner', before: '等等。', character_id: 'c', span_id: 'span:1', quote: '我想：等等。' }] }
  return value
}

it('applies explicit reading labels without editing any candidate content', () => {
  const value = readingState(), before = JSON.stringify(value)
  const text = candidateParagraphs(value).map(p => p.text)
  expect(text).toContain('【背景说明】往日如此。')
  expect(text).toContain('【本场动作】今天来了。')
  expect(text).toContain('【苏晚／内心（非现场对白）】等等。')
  expect(JSON.parse(candidateJson(value)).reading_review).toEqual(value.reading_review)
  expect(JSON.stringify(value)).toBe(before)
})

it.each(['stale', 'quote', 'changed_text', 'owner', 'line', 'duplicate', 'reordered', 'foreign_span'])('rejects invalid reading review: %s', mutation => {
  const value = readingState(), review = value.reading_review!
  if (mutation === 'stale') review.revision++
  if (mutation === 'quote') review.inner_owners[0].quote = '伪造'
  if (mutation === 'changed_text') review.splits[0].parts[0].text = '改写过的背景'
  if (mutation === 'owner') review.inner_owners[0].character_id = 'unknown'
  if (mutation === 'line') review.inner_owners[0].line_id = 'l'
  if (mutation === 'duplicate') review.splits.push(review.splits[0])
  if (mutation === 'reordered') review.splits[0].parts.reverse()
  if (mutation === 'foreign_span') review.splits[0].span_id = 'foreign'
  expect(() => candidateParagraphs(value)).toThrow('阅读复核记录')
  expect(() => candidateJson(value)).toThrow('阅读复核记录')
})

it('adds previous opponent dialogue as context, not as the role own line', () => {
  const value = state(), candidate = readCandidate(value)
  value.snapshot.accepted_structure.characters.push({ id: 'd', canonical_name: '林澈' })
  candidate.screenplay.scenes![0].blocks!.splice(1, 0, { id: 'opponent', scene_id: 's', block_type: 'DIALOGUE',
    speaker_id: 'd', line_id: 'opponent', text: '准备好了吗？', source_span_ids: ['span:1'], transformation_type: 'QUOTE' })
  const role = structuredClone(candidate.rolebooks[0])
  role.id = 'other'; role.character_id = 'd'
  role.scenes![0].core.character_id = 'd'; role.scenes![0].core.line_ids = ['opponent']
  role.scenes![0].core.lines = [{ line_id: 'opponent', text: '准备好了吗？', cue_anchor: { text: '开门声', line_id: null } }]
  candidate.rolebooks.push(role)
  const before = JSON.stringify(value), paragraphs = candidateParagraphs(value, 'c')
  expect(paragraphs.some(p => p.text === '上一句对手台词（林澈）：准备好了吗？' && p.kind === 'cue')).toBe(true)
  expect(paragraphs.filter(p => p.kind === 'dialogue')).toHaveLength(1)
  expect(JSON.stringify(value)).toBe(before)
  expect(candidateParagraphs(value, 'd').some(p => p.text.startsWith('上一句对手台词（'))).toBe(false)
})

it.each([
  ['苏晚说：', 'span:1', true, '苏晚'],
  ['苏晚对两人说：', 'span:1', true, '苏晚（对两人）'],
  ['苏晚低声说：', 'span:1', false, '苏晚'],
  ['苏晚对陌生人说：', 'span:1', false, '苏晚'],
  ['林澈说：', 'span:1', false, '苏晚'],
  ['苏晚说：', 'other-span', false, '苏晚'],
  ['苏晚上午说：', 'span:1', false, '苏晚'],
])('folds only bound pure attribution: %s / %s', (text, span, folded, label) => {
  const value = state()
  const candidate = readCandidate(value)
  candidate.screenplay.scenes![0].blocks!.splice(1, 0, {
    id: 'cue', scene_id: 's', block_type: 'ACTION', text, source_span_ids: [span], transformation_type: 'QUOTE',
  })
  const before = candidateJson(value)
  const rendered = candidateParagraphs(value).map(p => p.text)
  expect(rendered.includes(text)).toBe(!folded)
  expect(rendered).toContain(label)
  expect(candidateJson(value)).toBe(before)
})

it('puts Chinese limits before technical details without deleting raw issues or role cues', () => {
  const value = state(), before = candidateJson(value)
  for (const role of [undefined, 'c']) {
    const text = candidateParagraphs(value, role).map(p => p.text).join('\n')
    expect(text.indexOf('校验摘要')).toBeLessThan(text.indexOf('技术明细'))
    expect(text).toContain('这不等于已发现顺序错误')
    expect(text).toContain('原始说明：部分内容未能定位')
    expect(text).toContain('涉及标识：s')
    if (role) expect(text).toContain('提示：开门声')
  }
  expect(candidateJson(value)).toBe(before)
})

it('renders both scopes without pretending the experiment is published; keeps provenance and warnings', () => {
  const value = state(), before = JSON.stringify(value)
  for (const role of [undefined, 'c']) {
    const paragraphs = candidateParagraphs(value, role)
    expect(paragraphs.map(p => p.text).join('\n')).toContain('先等等 <script> & 再说。\n第二行')
    expect(paragraphs.map(p => p.text).join('\n')).toContain('警告 · SOURCE_ORDER_PARTIAL')
    expect(paragraphs.some(p => p.appendix)).toBe(true)
  }
  expect(candidateParagraphs(value, 'c').map(p => p.text)).toContain('目标：等待')
  const exported = JSON.parse(candidateJson(value))
  expect(exported.published).toBe(false)
  expect(exported.checkpoint_revision).toBe(5)
  expect(exported.source_sha256).toBe('a'.repeat(64))
  expect(JSON.stringify(value)).toBe(before)
})

it.each(['owner', 'failed', 'missing_role', 'wrong_line', 'error', 'block', 'pending'])('rejects unsafe %s output', mutation => {
  const value = state()
  const candidate = value.generation_result!.candidate!
  if (mutation === 'owner') (candidate.screenplay as { project_id: string }).project_id = 'foreign'
  if (mutation === 'failed') value.snapshot.generation_outcome = 'FAILED'
  if (mutation === 'missing_role') candidate.rolebooks = []
  if (mutation === 'wrong_line') candidate.rolebooks = [{ project_id: 'p', character_id: 'c', scenes: [{ core: {
    character_id: 'c', scene_id: 's', lines: [{ line_id: 'l', text: '错误文本' }],
  } }] }]
  if (mutation === 'error') candidate.validation = { passed: true, issues: [{ severity: 'ERROR' }] }
  if (mutation === 'block') (candidate.screenplay as { scenes: unknown[] }).scenes = [{ id: 's', source_scene_id: 'x', blocks: [{}] }]
  if (mutation === 'pending') value.snapshot.accepted_chapters = 0
  expect(() => readCandidate(value)).toThrow()
  expect(() => candidateJson(value)).toThrow()
})

it.each([undefined, 'c'])('builds real Word OOXML for scope %s with complete text and warnings', async role => {
  const blob = await chapterCandidateDocx(state(), role)
  const bytes = await new Promise<ArrayBuffer>((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result as ArrayBuffer)
    reader.onerror = reject
    reader.readAsArrayBuffer(blob)
  })
  const zip = await JSZip.loadAsync(bytes)
  expect(zip.file('[Content_Types].xml')).not.toBeNull()
  const xml = await zip.file('word/document.xml')!.async('string')
  const doc = new DOMParser().parseFromString(xml, 'application/xml')
  expect(doc.querySelector('parsererror')).toBeNull()
  const text = Array.from(doc.getElementsByTagName('w:t')).map(n => n.textContent).join('\n')
  expect(text).toContain('先等等 <script> & 再说。\n第二行')
  expect(text).toContain('SOURCE_ORDER_PARTIAL')
  expect(text).toContain('原文 SHA256：' + 'a'.repeat(64))
  expect(text).toContain('不是正式发布产物')
  const ns = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
  const paragraphs = Array.from(doc.getElementsByTagNameNS(ns, 'p'))
  const paragraph = (value: string) => paragraphs.find(p =>
    Array.from(p.getElementsByTagNameNS(ns, 't')).map(n => n.textContent).join('\n') === value)!
  const attr = (p: Element, tag: string, name: string) => p.getElementsByTagNameNS(ns, tag)[0]?.getAttributeNS(ns, name)
  const dialogue = paragraph('先等等 <script> & 再说。\n第二行')
  expect(dialogue).toBeDefined()
  expect(attr(dialogue, 'rFonts', 'eastAsia')).toBe('宋体')
  expect(attr(dialogue, 'spacing', 'after')).toBe('360')
  expect(dialogue.getElementsByTagNameNS(ns, 'keepLines')).toHaveLength(1)
  expect(attr(dialogue, 'keepNext', 'val')).toBe('false')
  const lead = paragraph(role ? '提示：开门声' : '苏晚：')
  expect(lead).toBeDefined()
  expect(attr(lead, 'rFonts', 'eastAsia')).toBe(role ? '楷体' : '黑体')
  expect(lead.getElementsByTagNameNS(ns, 'keepNext')).toHaveLength(1)
  expect(attr(lead, 'keepNext', 'val')).not.toBe('false')
  expect(paragraphs.indexOf(dialogue)).toBe(paragraphs.indexOf(lead) + 1)
})

function replayState(): ChapterState {
  const value = state()
  value.revision = 1; value.snapshot.status = 'OFFLINE_REPLAY'
  value.replay_source = { kind: 'OFFLINE_REAL_RESPONSE_REPLAY', read_only: true, model_calls: 0,
    checkpoint_persisted: false, human_signoff: false, original_online_outcome: 'FAILED', original_run_id: 'old-run',
    report_sha256: 'b'.repeat(64), result_sha256: 'c'.repeat(64), inputs_sha256: 'd'.repeat(64), response_count: 1 }
  return value
}

it('retains replay provenance in both reading scopes and JSON without inventing a checkpoint', () => {
  const value = replayState()
  for (const role of [undefined, 'c']) {
    const text = candidateParagraphs(value, role).map(p => p.text).join('\n')
    expect(text).toContain('真实模型响应的离线重放')
    expect(text).toContain('原结果：FAILED（失败记录未改写）')
    expect(text).toContain('非数据库检查点')
    expect(text).toContain(value.replay_source!.result_sha256)
  }
  const json = JSON.parse(candidateJson(value))
  expect(json.kind).toBe('OFFLINE_REPLAY_CANDIDATE_READING_COPY')
  expect(json.checkpoint_revision).toBeUndefined()
  expect(json.reading_view_version).toBe(1)
  expect(json.replay_source).toEqual(value.replay_source)
})

it.each(['missing', 'hash', 'count', 'status', 'run', 'checkpoint'])('rejects broken replay provenance: %s', damage => {
  const value = replayState()
  if (damage === 'missing') delete value.replay_source
  if (damage === 'hash') value.replay_source!.result_sha256 = 'invalid'
  if (damage === 'count') value.replay_source!.response_count = 2
  if (damage === 'status') value.snapshot.status = 'COMPLETE_ANALYSIS'
  if (damage === 'run') value.replay_source!.original_run_id = value.snapshot.run_id
  if (damage === 'checkpoint') value.revision = 2
  expect(() => candidateJson(value)).toThrow()
})

function generatedState(): ChapterState {
  const value = state()
  value.revision = 1; value.snapshot.status = 'SAVED_GENERATION'
  value.generation_source = { kind: 'ONLINE_GENERATION_FILE', read_only: true, model_calls: 0,
    checkpoint_persisted: false, human_signoff: false, generation_outcome: 'READY_CANDIDATE',
    generation_run_id: 'r', parent_run_id: 'old-run', original_http_requests: 1,
    report_sha256: 'b'.repeat(64), result_sha256: 'c'.repeat(64), inputs_sha256: 'd'.repeat(64), response_count: 1 }
  return value
}

it('retains online file provenance without claiming replay, checkpoint or human approval', () => {
  const value = generatedState(), before = JSON.stringify(value)
  for (const role of [undefined, 'c']) {
    const text = candidateParagraphs(value, role).map(p => p.text).join('\n')
    expect(text).toContain('真实在线生成的保存文件')
    expect(text).toContain('没有新建数据库检查点')
    expect(text).toContain('未获真人内容签收')
    expect(text).toContain('原在线HTTP请求：1；本次读取模型调用：0')
    expect(text).toContain(value.generation_source!.result_sha256)
    expect(text).not.toContain('原结果：FAILED')
    expect(text).toContain('SOURCE_ORDER_PARTIAL')
  }
  const json = JSON.parse(candidateJson(value))
  expect(json.kind).toBe('ONLINE_GENERATION_FILE_READING_COPY')
  expect(json.checkpoint_revision).toBeUndefined()
  expect(json.replay_source).toBeUndefined()
  expect(json.reading_view_version).toBe(1)
  expect(json.generation_source).toEqual(value.generation_source)
  expect(JSON.stringify(value)).toBe(before)
})

it.each(['missing', 'hash', 'count', 'status', 'run', 'parent', 'checkpoint', 'mixed', 'requests', 'writes'])('rejects broken generation provenance: %s', damage => {
  const value = generatedState()
  if (damage === 'missing') delete value.generation_source
  if (damage === 'hash') value.generation_source!.inputs_sha256 = 'invalid'
  if (damage === 'count') value.generation_source!.response_count = 2
  if (damage === 'status') value.snapshot.status = 'OFFLINE_REPLAY'
  if (damage === 'run') value.generation_source!.generation_run_id = 'other'
  if (damage === 'parent') value.generation_source!.parent_run_id = value.snapshot.run_id
  if (damage === 'checkpoint') value.revision = 8
  if (damage === 'mixed') value.replay_source = replayState().replay_source
  if (damage === 'requests') value.generation_source!.original_http_requests = 0
  if (damage === 'writes') value.proposal_decisions_enabled = true
  expect(() => candidateJson(value)).toThrow()
})

it('aligns only a complete source paragraph in the optional reading copy', () => {
  const value = state(), blocks = readCandidate(value).screenplay.scenes![0].blocks!
  const line = blocks[1].text
  blocks.splice(1, 0, { id: 'cue', scene_id: 's', block_type: 'ACTION', text: '她停下。',
    source_span_ids: ['span:1'], transformation_type: 'QUOTE' })
  value.source_spans = [{ id: 'span:1', original_text: `“${line}”她停下。` }]
  const before = JSON.stringify(value)
  const order = (align: boolean) => candidateParagraphs(value, undefined, align).filter(p => p.kind === 'dialogue' || p.kind === 'narrative').map(p => p.text)
  expect(order(true)).toEqual([line, '她停下。'])
  expect(order(false)).toEqual(['她停下。', line])
  expect(JSON.stringify(value)).toEqual(before)
  value.source_spans[0].original_text += '另一句。'
  expect(order(true)).toEqual(order(false))
})

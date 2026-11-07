import { expect, it } from 'vitest'
import JSZip from 'jszip'
import type { ChapterState } from '@/services/chapterExperimentService'
import { candidateJson, candidateParagraphs, readCandidate } from '../chapterCandidate'
import { chapterCandidateDocx } from '../chapterCandidateDocx'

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
})

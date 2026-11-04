import { describe, expect, it } from 'vitest'
import JSZip from 'jszip'
import { generateNativeDocx } from '../docxExporter'
import { mockScreenplay, mockCharacters, mockRolebookSuwan } from '@/mock/data'
import type { ExportContext } from '../exporter'

const context: ExportContext = {
  run: { runId: 'run:docx', projectId: mockScreenplay.project_id, status: 'COMPLETED',
    phase: 'VERIFY', progress: 1, reviewRequired: false },
  validation: { project_id: mockScreenplay.project_id, version: 1, passed: true, issues: [] },
}
async function readDocument(blob: Blob) {
  const bytes = await new Promise<ArrayBuffer>((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result as ArrayBuffer)
    reader.onerror = () => reject(reader.error)
    reader.readAsArrayBuffer(blob)
  })
  const zip = await JSZip.loadAsync(bytes)
  expect(zip.file('[Content_Types].xml')).not.toBeNull()
  const xml = await zip.file('word/document.xml')!.async('string')
  const doc = new DOMParser().parseFromString(xml, 'application/xml')
  expect(doc.querySelector('parsererror')).toBeNull()
  return Array.from(doc.getElementsByTagName('w:t')).map((node) => node.textContent).join('\n')
}
describe('native DOCX', () => {
  it('packages every screenplay block in order with escaped Unicode and mandatory provenance', async () => {
    const screenplay = structuredClone(mockScreenplay)
    screenplay.scenes[0].blocks[0].text = '中文 <script> & “原文”\n第二行'
    const before = JSON.stringify(screenplay)
    const blob = await generateNativeDocx('screenplay', { screenplay, characters: mockCharacters },
      { includeMetadata: false, includeEvidence: true }, context)
    const text = await readDocument(blob)
    let cursor = -1
    for (const scene of screenplay.scenes) for (const block of scene.blocks) {
      const next = text.indexOf(block.text, cursor + 1)
      expect(next).toBeGreaterThan(cursor)
      cursor = next
    }
    expect(text).toContain(context.run.runId)
    expect(text).toContain('非 canonical artifact')
    expect(JSON.stringify(screenplay)).toBe(before)
  })
  it('exports rolebook lines, goals and cues, not screenplay', async () => {
    const blob = await generateNativeDocx('rolebook', { screenplay: mockScreenplay,
      characters: mockCharacters, rolebook: mockRolebookSuwan }, { includeMetadata: true }, context)
    const text = await readDocument(blob)
    expect(text).toContain(`${mockRolebookSuwan.character_name} 角色本`)
    for (const line of mockRolebookSuwan.lines) expect(text).toContain(line.text)
    for (const entry of mockRolebookSuwan.scene_entries) expect(text).toContain(entry.goal)
    expect(text).not.toContain('改编剧本')
  })
  it('rejects unavailable results, missing rolebooks and invalid XML characters', async () => {
    const data = { screenplay: mockScreenplay, characters: mockCharacters }
    await expect(generateNativeDocx('screenplay', data, {}, { ...context,
      run: { ...context.run, status: 'FAILED' } })).rejects.toThrow('复核')
    await expect(generateNativeDocx('rolebook', data, {}, context)).rejects.toThrow('角色本')
    const screenplay = structuredClone(mockScreenplay)
    screenplay.scenes[0].blocks[0].text = 'bad\u0000text'
    await expect(generateNativeDocx('screenplay', { ...data, screenplay }, {}, context)).rejects.toThrow('控制字符')
  })
  it('groups identical notices without losing scene, block or suggestion information', async () => {
    const issues = [0, 1].map((index) => ({ code: 'SOURCE_ORDER_PARTIAL', severity: 'warning' as const,
      message: 'Some narrative text could not be uniquely aligned.', scene_id: `scene:${index}`,
      block_id: `block:${index}`, suggestion: '请核对原文顺序' }))
    const before = JSON.stringify(issues)
    const text = await readDocument(await generateNativeDocx('screenplay', {
      screenplay: mockScreenplay, characters: mockCharacters,
    }, {}, { ...context, validation: { ...context.validation, issues } }))
    expect(text.split(issues[0].message)).toHaveLength(2)
    for (const issue of issues) {
      expect(text).toContain(issue.scene_id)
      expect(text).toContain(issue.block_id)
    }
    expect(text).toContain('请核对原文顺序')
    expect(text).toContain('尚未完成自动核验')
    expect(JSON.stringify(issues)).toBe(before)
  })
  it('omits empty rolebook fields and uses the linked heading without inventing a goal', async () => {
    const rolebook = structuredClone(mockRolebookSuwan)
    const entry = rolebook.scene_entries[0]
    entry.scene_id = mockScreenplay.scenes[0].id
    for (const item of rolebook.scene_entries) { item.goal = ' '; item.location = '' }
    rolebook.lines = []
    const text = await readDocument(await generateNativeDocx('rolebook', {
      screenplay: mockScreenplay, characters: mockCharacters, rolebook,
    }, {}, context))
    const [body, appendix] = text.split('附录：生成与校验记录')
    expect(body).not.toContain('目标:')
    expect(body).not.toContain('地点:')
    expect(body).not.toContain(entry.scene_id)
    expect(body).toContain(mockScreenplay.scenes[0].blocks.find((block) => block.block_type === 'heading')!.text)
    expect(appendix).toContain(entry.scene_id)
  })
})

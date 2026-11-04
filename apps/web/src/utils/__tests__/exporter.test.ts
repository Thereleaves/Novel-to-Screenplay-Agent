import { describe, it, expect, vi } from 'vitest'
import { screenplayToMarkdown, rolebookToMarkdown, screenplayToWord, rolebookToWord, exportBlockedReason,
  withExportContext, downloadFile, generateExport } from '../exporter'
import type { RunStatusVM, ValidationReportVM } from '@/types/viewModels'
import {
  mockScreenplay,
  mockCharacters,
  mockRolebookSuwan,
} from '../../mock/data'

describe('exporter 纯函数', () => {
  describe('screenplayToMarkdown', () => {
    it('生成的 Markdown 包含标题', () => {
      const md = screenplayToMarkdown(mockScreenplay, mockCharacters)
      expect(md).toContain('# 改编剧本')
    })

    it('包含所有场景标题', () => {
      const md = screenplayToMarkdown(mockScreenplay, mockCharacters)
      expect(md).toContain('## 第一场')
      expect(md).toContain('## 第二场')
      expect(md).toContain('## 第三场')
    })

    it('对白格式正确，带角色名', () => {
      const md = screenplayToMarkdown(mockScreenplay, mockCharacters)
      expect(md).toContain('**林澈**：')
      expect(md).toContain('**苏晚**：')
    })

    it('includeEvidence=true 时包含证据标记', () => {
      const md = screenplayToMarkdown(mockScreenplay, mockCharacters, {
        includeEvidence: true,
      })
      expect(md).toContain('[证据]')
      expect(md).toContain('QUOTE')
    })

    it('includeEvidence=false 时不包含证据标记', () => {
      const md = screenplayToMarkdown(mockScreenplay, mockCharacters, {
        includeEvidence: false,
      })
      expect(md).not.toContain('[证据]')
    })

    it('includeMetadata=true 时包含元数据', () => {
      const md = screenplayToMarkdown(mockScreenplay, mockCharacters, {
        includeMetadata: true,
      })
      expect(md).toContain('项目:')
      expect(md).toContain('版本:')
    })

    it('schema_version 对齐 v0.1.2 = 0.1', () => {
      expect(mockScreenplay.schema_version).toBe('0.1')
    })
  })

  describe('rolebookToMarkdown', () => {
    it('生成的角色本包含角色名', () => {
      const md = rolebookToMarkdown(mockRolebookSuwan)
      expect(md).toContain('# 苏晚 角色本')
    })

    it('包含场次信息', () => {
      const md = rolebookToMarkdown(mockRolebookSuwan)
      expect(md).toContain('第 1 场')
      expect(md).toContain('第 2 场')
      expect(md).toContain('第 3 场')
    })

    it('包含台词和情绪', () => {
      const md = rolebookToMarkdown(mockRolebookSuwan)
      expect(md).toContain('情绪:')
      expect(md).toContain('愤怒且紧张')
    })
  })
})

const run: RunStatusVM = { runId: 'run:test', projectId: mockScreenplay.project_id,
  phase: 'VERIFY', status: 'COMPLETED', reviewRequired: false, progress: 1, resultArtifactId: 'screenplay:test:v1' }
const validation: ValidationReportVM = { project_id: '', version: 1, passed: true,
  issues: [{ code: 'SOURCE_ORDER_PARTIAL', severity: 'warning', message: '覆盖有限 <b>不是完整保真</b>',
    scene_id: null, block_id: null, suggestion: null }] }

describe('safe, honest local export', () => {
  it.each(['PENDING', 'RUNNING', 'WAITING_REVIEW', 'FAILED'] as const)('blocks %s', (status) => {
    expect(exportBlockedReason(run.projectId, mockScreenplay, { ...run, status }, validation)).toBeTruthy()
  })
  it('requires a matching completed run and explicit passed report, retains warnings', () => {
    expect(exportBlockedReason(run.projectId, mockScreenplay, run, validation)).toBeNull()
    expect(exportBlockedReason('other', mockScreenplay, run, validation)).toBeTruthy()
    expect(exportBlockedReason(run.projectId, mockScreenplay, null, validation)).toBeTruthy()
    expect(exportBlockedReason(run.projectId, mockScreenplay, { ...run, reviewRequired: true }, validation)).toBeTruthy()
    for (const report of [null, { ...validation, passed: false }, { ...validation, passed: undefined },
      { ...validation, issues: [{ ...validation.issues[0], severity: 'error' as const }] }]) {
      expect(exportBlockedReason(run.projectId, mockScreenplay, run, report)).toBeTruthy()
    }
  })
  it.each(['markdown', 'docx', 'json'] as const)('retains provenance and warnings with optional metadata off in %s', (format) => {
    const result = generateExport(format, 'screenplay', { screenplay: mockScreenplay, characters: mockCharacters },
      { includeMetadata: false, includeEvidence: false })
    const content = withExportContext(result.content, format, { run, validation })
    expect(content).toContain(run.runId)
    expect(content).toContain('不是完整保真')
    expect(content).toContain('canonical artifact')
    if (format === 'json') expect(JSON.parse(content).export_context.validation).toEqual(validation)
    else expect(content).not.toContain('<b>不是完整保真</b>')
  })
  it('escapes every HTML field and does not rewrite transition text', () => {
    const attack = '<img src="x" onerror="alert(1)"> & [x](https://bad.test) *原文*'
    const script = structuredClone(mockScreenplay)
    script.project_id = attack
    script.scenes[0].blocks = ['heading', 'action', 'dialogue', 'voice_over', 'parenthetical', 'transition'].map((kind, i) => ({
      ...script.scenes[0].blocks[0], id: String(i), block_type: kind as 'action', text: attack,
      speaker_id: mockCharacters[0].id, source_span_ids: [attack], rationale: attack,
    }))
    const chars = [{ ...mockCharacters[0], name: attack }]
    const before = JSON.stringify(script)
    const word = screenplayToWord(script, chars, { includeEvidence: true, includeMetadata: true })
    expect(word).not.toContain('<img')
    expect(word).toContain('&lt;img')
    expect(word).not.toContain('ALERT')
    const md = screenplayToMarkdown(script, chars, { includeEvidence: true, includeMetadata: true })
    expect(md).not.toContain('<img')
    expect(md).not.toContain('[x](https://bad.test)')
    expect(JSON.stringify(script)).toBe(before)
  })
  it('escapes rolebook names, goals, cues, emotions and lines in HTML/Markdown', () => {
    const attack = '<script>alert(1)</script>'
    const rb = structuredClone(mockRolebookSuwan)
    rb.character_name = attack; rb.character_id = attack
    rb.scene_entries = rb.scene_entries.map((e) => ({ ...e, goal: attack, location: attack }))
    rb.lines = rb.lines.map((line) => ({ ...line, text: attack, cue_before: attack, emotion: attack }))
    expect(rolebookToWord(rb, { includeMetadata: true })).not.toContain('<script>')
    expect(rolebookToMarkdown(rb, { includeMetadata: true })).not.toContain('<script>')
  })
  it('downloads a Windows-safe filename and cleans up even on click failure', () => {
    vi.useFakeTimers()
    const create = vi.fn(() => 'blob:test'); const revoke = vi.fn()
    vi.stubGlobal('URL', { createObjectURL: create, revokeObjectURL: revoke })
    const names: string[] = []
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function(this: HTMLAnchorElement) {
      names.push(this.download)
    })
    try {
      downloadFile('中文', '../角色:甲/乙*?\u0000', 'markdown')
      expect(names[0]).toMatch(/\.md$/)
      expect(names[0]).not.toMatch(/[:/?*\\]/)
      downloadFile('{}', 'CON', 'json')
      expect(names[1]).toBe('export_CON.json')
      click.mockImplementationOnce(() => { throw new Error('blocked') })
      expect(() => downloadFile('html', 'word', 'docx')).toThrow('原生 DOCX')
      expect(() => downloadFile(new Blob(['zip']), 'word', 'docx')).toThrow('blocked')
      expect(document.querySelectorAll('a[download]')).toHaveLength(0)
      expect(revoke).not.toHaveBeenCalled()
      vi.runAllTimers(); expect(revoke).toHaveBeenCalledTimes(3)
    } finally { click.mockRestore(); vi.unstubAllGlobals(); vi.useRealTimers() }
  })
})

import { describe, it, expect } from 'vitest'
import { screenplayToMarkdown, rolebookToMarkdown } from '../exporter'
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

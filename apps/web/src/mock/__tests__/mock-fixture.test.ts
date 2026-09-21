import { describe, it, expect } from 'vitest'
import {
  mockCharacters,
  mockScreenplay,
  mockStoryStructure,
  mockSourceSpans,
  mockDialogueLines,
  mockCorrectionRules,
  mockAgentRun,
} from '../data'

/**
 * Mock UI fixture internal-consistency checks.
 *
 * These tests deliberately do not claim compatibility with the canonical Domain/API
 * contract. Real API integration must use generated OpenAPI types and an explicit adapter.
 */
describe('Mock UI fixture consistency', () => {
  describe('SourceSpan', () => {
    it('有 original_text 和 normalized_text', () => {
      const span = mockSourceSpans[0]
      expect(span.original_text).toBeDefined()
      expect(span.normalized_text).toBeDefined()
      expect(span.text).toBeDefined()
    })

    it('具有 UI 高亮所需的 raw_char_start / raw_char_end', () => {
      const span = mockSourceSpans[0]
      expect(span.raw_char_start).toBeGreaterThanOrEqual(0)
      expect(span.raw_char_end).toBeGreaterThan(span.raw_char_start)
    })
  })

  describe('Character', () => {
    it('具有稳定的 canonical_name 展示字段', () => {
      const char = mockCharacters[0]
      expect(char.canonical_name).toBeDefined()
      expect(typeof char.canonical_name).toBe('string')
      expect(char.canonical_name.length).toBeGreaterThan(0)
    })

    it('name 与 canonical_name 一致', () => {
      for (const ch of mockCharacters) {
        expect(ch.name).toBe(ch.canonical_name)
      }
    })
  })

  describe('Screenplay', () => {
    it('fixture schema_version = "0.1"', () => {
      expect(mockScreenplay.schema_version).toBe('0.1')
    })

    it('block fixture 具有 id', () => {
      const block = mockScreenplay.scenes[0].blocks[0]
      expect(block.id).toBeDefined()
    })

    it('DIALOGUE 类型块的 speaker_id 非空', () => {
      const dialogueBlocks = mockScreenplay.scenes.flatMap((s) =>
        s.blocks.filter((b) => b.block_type === 'dialogue'),
      )
      for (const b of dialogueBlocks) {
        expect(b.speaker_id).not.toBeNull()
        expect(b.speaker_id).toBeDefined()
      }
    })

    it('ADDITION 块必须有 rationale', () => {
      const additionBlocks = mockScreenplay.scenes.flatMap((s) =>
        s.blocks.filter((b) => b.transformation_type === 'ADDITION'),
      )
      for (const b of additionBlocks) {
        expect(b.rationale).not.toBeNull()
        expect(b.rationale).toBeDefined()
        expect(b.rationale!.length).toBeGreaterThan(0)
      }
    })
  })

  describe('StoryStructure', () => {
    it('使用 dialogues 而非 dialogue_lines', () => {
      expect(mockStoryStructure.dialogues).toBeDefined()
      expect(Array.isArray(mockStoryStructure.dialogues)).toBe(true)
      expect(mockStoryStructure.dialogues.length).toBeGreaterThan(0)
    })

    it('schema_version = "0.1"', () => {
      expect(mockStoryStructure.schema_version).toBe('0.1')
    })
  })

  describe('DialogueLine', () => {
    it('CHARACTER 类型的台词 speaker_id 非空', () => {
      const charLines = mockDialogueLines.filter((l) => l.speaker_type === 'CHARACTER')
      for (const line of charLines) {
        expect(line.speaker_id).toBeTruthy()
      }
    })
  })

  describe('CorrectionRule', () => {
    it('fixture 包含 ALIAS_REMAP 示例', () => {
      const aliasRemap = mockCorrectionRules.filter((r) => r.type === 'ALIAS_REMAP')
      expect(aliasRemap.length).toBeGreaterThan(0)
    })

    it('包含 REASSIGN_SPEAKER 类型', () => {
      const reassign = mockCorrectionRules.filter((r) => r.type === 'REASSIGN_SPEAKER')
      expect(reassign.length).toBeGreaterThan(0)
    })

    it('ALIAS_REMAP payload 有 alias 和 to_character_id', () => {
      const aliasRemap = mockCorrectionRules.find((r) => r.type === 'ALIAS_REMAP')
      expect(aliasRemap).toBeDefined()
      const payload = aliasRemap!.payload as { alias: string; to_character_id: string }
      expect(payload.alias).toBeDefined()
      expect(payload.to_character_id).toBeDefined()
    })
  })

  describe('AgentRun', () => {
    it('使用 run_id 而非 id', () => {
      expect(mockAgentRun.run_id).toBeDefined()
      expect((mockAgentRun as unknown as Record<string, unknown>).id).toBeUndefined()
    })

    it('status 使用 UI 当前支持的 lifecycle 值', () => {
      const validStatuses = ['PENDING', 'RUNNING', 'WAITING_REVIEW', 'COMPLETED', 'FAILED']
      expect(validStatuses).toContain(mockAgentRun.status)
    })

    it('有 review_required 和 result_artifact_id 字段', () => {
      expect(mockAgentRun).toHaveProperty('review_required')
      expect(mockAgentRun).toHaveProperty('result_artifact_id')
    })
  })
})

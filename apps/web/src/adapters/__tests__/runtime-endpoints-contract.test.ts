/**
 * Runtime five-endpoint adapter contract tests — D side
 *
 * Verifies that the four remaining Runtime endpoint DTOs (structure / spans /
 * results / resume — review-accept is covered by review-adapter-contract.test.ts)
 * are correctly converted by the adapter layer:
 * - GET /runs/{run_id}/structure  → StructureVM
 * - GET /projects/{project_id}/sources/{source_id}/spans → SourceSpansVM
 * - GET /runs/{run_id}/results    → RunResultsVM (screenplay / rolebooks / validation)
 * - POST /runs/{run_id}/resume    → ResumeResultVM
 *
 * Key invariants:
 * 1. Pages must never see raw DTOs — only view models.
 * 2. snake_case → camelCase conversions happen here and only here.
 * 3. Missing / null artifacts in `results` stay null / [] on the VM side so
 *    pages render "not ready" instead of a fabricated completed state.
 */

import { describe, it, expect } from 'vitest'
import type {
  StructureSnapshotResponse,
  SourceSpansResponse,
  SourceSpan,
  RunResultsResponse,
  ScreenplayEnvelope,
  RolebookEnvelope,
  ValidationEnvelope,
  ResumeResponse,
  RunStatusResponse,
} from '@/api/types'
import {
  toStructureVM,
  toSourceSpansVM,
  toRunResultsVM,
  toResumeResultVM,
} from '@/adapters'
import type {
  StructureVM,
  SourceSpansVM,
  RunResultsVM,
  ScreenplayBlockTypeVM,
  ResumeResultVM,
} from '@/types/viewModels'

/* ─── fixtures (contract-shaped) ─────────────────────────────────────────── */

const sampleRunStatus: RunStatusResponse = {
  run_id: 'run:proj_demo:abc123',
  project_id: 'proj_demo',
  phase: 'ANALYZE',
  task: 'ATTRIBUTE_DIALOGUE',
  status: 'COMPLETED',
  progress: 1.0,
  review_required: false,
  result_artifact_id: 'struct:proj_demo:v002',
}

const sampleSpan: SourceSpan = {
  id: 'src:doc_01:003:0042',
  document_id: 'doc_01',
  chapter_index: 3,
  paragraph_index: 42,
  original_text: '林澈猛地站起来，椅子向后倒去。',
  normalized_text: '林澈猛地站起来，椅子向后倒去。',
}

/* ─── tests: GET /runs/{run_id}/structure ────────────────────────────────── */

describe('adapters: toStructureVM (GET /runs/{id}/structure)', () => {
  const sampleStructure: StructureSnapshotResponse = {
    artifact_id: 'struct:proj_demo:v002',
    version: 2,
    schema_version: '0.1',
    run_status: sampleRunStatus,
    structure: {
      schema_version: '0.1',
      characters: [
        {
          id: 'char_linche',
          canonical_name: '林澈',
          aliases: ['阿澈'],
          role_type: 'protagonist',
          traits: ['冷静', '重情义'],
        },
        {
          id: 'char_suwan',
          canonical_name: '苏晚',
          role_type: 'supporting',
        },
      ],
      scenes: [
        {
          id: 'scene_001',
          chapter_id: 'ch_1',
          source_span_ids: ['src:doc_01:003:0042'],
          location: '废弃仓库',
          time_of_day: 'NIGHT',
          cast_ids: ['char_linche'],
          summary: '林澈被围堵在仓库',
          beats: ['关门声', '对峙'],
          boundary_reason: '地点变化',
          confidence: 0.9,
        },
      ],
      dialogues: [
        {
          id: 'dlg_001',
          scene_id: 'scene_001',
          speaker_id: 'char_linche',
          speaker_type: 'CHARACTER',
          text: '你们追得还真紧。',
          emotion: '冷静',
          cue_before: '林澈转过身',
          source_span_ids: ['src:doc_01:003:0042'],
          evidence_level: 'E4',
          confidence: 0.85,
          review_status: 'APPROVED',
        },
      ],
    },
  }

  it('maps envelope + run status into a StructureVM', () => {
    const vm = toStructureVM(sampleStructure)
    const expected: StructureVM = {
      artifactId: 'struct:proj_demo:v002',
      version: 2,
      schemaVersion: '0.1',
      projectId: 'proj_demo',
      characters: expect.any(Array),
      scenes: expect.any(Array),
      dialogues: expect.any(Array),
    }
    expect(vm).toMatchObject(expected)
    expect(vm.projectId).toBe('proj_demo')
  })

  it('maps characters with canonical_name → name + display name', () => {
    const vm = toStructureVM(sampleStructure)
    expect(vm.characters).toHaveLength(2)
    expect(vm.characters[0].id).toBe('char_linche')
    expect(vm.characters[0].canonical_name).toBe('林澈')
    expect(vm.characters[0].name).toBe('林澈')
    expect(vm.characters[0].aliases).toEqual(['阿澈'])
    expect(vm.characters[0].role_type).toBe('protagonist')
    expect(vm.characters[1].role_type).toBe('supporting')
  })

  it('defaults contract characters that carry no review/confidence data', () => {
    const vm = toStructureVM(sampleStructure)
    // Backend Contract has no per-character confidence/review_status.
    // Adapter must not fabricate pending-review items.
    expect(vm.characters[0].confidence).toBeNull()
    expect(vm.characters[0].review_status).toBe('CONFIRMED')
    expect(vm.characters[0].knowledge).toEqual([])
  })

  it('maps scenes with string beats → stable id objects', () => {
    const vm = toStructureVM(sampleStructure)
    const scene = vm.scenes[0]
    expect(scene.id).toBe('scene_001')
    expect(scene.location).toBe('废弃仓库')
    expect(scene.beats).toEqual([
      { id: 'scene_001_b0', text: '关门声' },
      { id: 'scene_001_b1', text: '对峙' },
    ])
  })

  it('maps dialogues with review_status across the canonical ReviewStatus enum', () => {
    const vm = toStructureVM(sampleStructure)
    const dlg = vm.dialogues[0]
    expect(dlg.id).toBe('dlg_001')
    expect(dlg.speaker_type).toBe('CHARACTER')
    expect(dlg.evidence_level).toBe('E4')
    // APPROVED (settled) → CONFIRMED on the UI side
    expect(dlg.review_status).toBe('CONFIRMED')
  })

  it('treats missing characters/scenes/dialogues as empty arrays', () => {
    const dto: StructureSnapshotResponse = {
      ...sampleStructure,
      structure: { schema_version: '0.1' },
    }
    const vm = toStructureVM(dto)
    expect(vm.characters).toEqual([])
    expect(vm.scenes).toEqual([])
    expect(vm.dialogues).toEqual([])
  })
})

/* ─── tests: GET /projects/{id}/sources/{source_id}/spans ────────────────── */

describe('adapters: toSourceSpansVM (GET .../sources/{id}/spans)', () => {
  const sampleSpansResponse: SourceSpansResponse = {
    source_id: 'doc_01',
    project_id: 'proj_demo',
    spans: [
      sampleSpan,
      { ...sampleSpan, id: 'src:doc_01:004:0001', paragraph_index: 1 },
    ],
  }

  it('maps source/project ids and every span', () => {
    const vm = toSourceSpansVM(sampleSpansResponse)
    const expected: SourceSpansVM = {
      sourceId: 'doc_01',
      projectId: 'proj_demo',
      spans: [
        {
          id: 'src:doc_01:003:0042',
          documentId: 'doc_01',
          chapterIndex: 3,
          paragraphIndex: 42,
          originalText: sampleSpan.original_text,
          normalizedText: sampleSpan.normalized_text,
          text: sampleSpan.normalized_text,
        },
        expect.any(Object),
      ],
    }
    expect(vm).toMatchObject(expected)
    expect(vm.spans).toHaveLength(2)
    expect(vm.spans[1].paragraphIndex).toBe(1)
  })

  it('never exposes raw_char_* or source_version on the VM', () => {
    const vm = toSourceSpansVM({ ...sampleSpansResponse, spans: [sampleSpan] })
    const span = vm.spans[0] as unknown as Record<string, unknown>
    expect('rawCharStart' in span).toBe(false)
    expect('rawCharEnd' in span).toBe(false)
    expect('sourceVersion' in span).toBe(false)
  })

  it('handles an empty spans list', () => {
    const vm = toSourceSpansVM({ source_id: 'doc_01', project_id: 'proj_demo', spans: [] })
    expect(vm.spans).toEqual([])
  })
})

/* ─── tests: GET /runs/{run_id}/results ──────────────────────────────────── */

describe('adapters: toRunResultsVM (GET /runs/{id}/results)', () => {
  const sampleScreenplayEnvelope: ScreenplayEnvelope = {
    artifact_id: 'screenplay:proj_demo:v001',
    type: 'screenplay',
    version: 1,
    schema_version: '0.1',
    content: {
      id: 'screenplay:proj_demo:v001',
      project_id: 'proj_demo',
      schema_version: '0.1',
      scenes: [
        {
          id: 'sp_scene_001',
          source_scene_id: 'scene_001',
          cast_ids: ['char_linche'],
          blocks: [
            {
              id: 'blk_001',
              scene_id: 'sp_scene_001',
              block_type: 'SCENE_HEADING',
              text: '内景 · 废弃仓库 · 夜',
              source_span_ids: [],
              transformation_type: 'QUOTE',
              confidence: 0.95,
            },
            {
              id: 'blk_002',
              scene_id: 'sp_scene_001',
              block_type: 'DIALOGUE',
              line_id: 'dlg_001',
              speaker_id: 'char_linche',
              text: '你们追得还真紧。',
              source_span_ids: [sampleSpan.id],
              transformation_type: 'QUOTE',
              confidence: 0.9,
              rationale: '台词直接引用原文',
            },
            {
              id: 'blk_003',
              scene_id: 'sp_scene_001',
              block_type: 'PARENTHETICAL',
              text: '（冷静地）',
              source_span_ids: [],
              transformation_type: 'ADDITION',
              confidence: 0.7,
            },
            {
              id: 'blk_004',
              scene_id: 'sp_scene_001',
              block_type: 'TRANSITION',
              text: '切至：',
              source_span_ids: [],
              transformation_type: 'VISUALIZE',
              confidence: 0.6,
            },
          ],
        },
      ],
    },
  }

  const sampleRolebookEnvelope: RolebookEnvelope = {
    artifact_id: 'rolebook:proj_demo:v001',
    type: 'rolebook',
    version: 1,
    schema_version: '0.1',
    content: {
      id: 'rolebook:proj_demo:v001',
      project_id: 'proj_demo',
      character_id: 'char_linche',
      schema_version: '0.1',
      scenes: [
        {
          core: {
            character_id: 'char_linche',
            scene_id: 'scene_001',
            scene_order: 0,
            line_ids: ['dlg_001'],
            lines: [
              { line_id: 'dlg_001', text: '你们追得还真紧。', cue_anchor: { text: '林澈转过身' } },
            ],
          },
          enrichment: {
            scene_summary: '林澈被围堵在仓库',
            objective: '摆脱追兵',
            emotion: '冷静',
          },
        },
      ],
    },
  }

  const sampleValidationEnvelope: ValidationEnvelope = {
    artifact_id: 'validation:proj_demo:v001',
    type: 'validation',
    version: 1,
    schema_version: '0.1',
    content: {
      issues: [
        {
          issue_code: 'EVIDENCE_GAP',
          severity: 'WARNING',
          message: '台词缺少原文证据',
          affected_ids: ['dlg_003'],
          repairable: false,
        },
        {
          issue_code: 'CUE_ORPHAN',
          severity: 'ERROR',
          message: '提示语孤立',
          repairable: true,
        },
      ],
      passed: false,
      schema_version: '0.1',
    },
  }

  const sampleResults: RunResultsResponse = {
    run_status: sampleRunStatus,
    screenplay: sampleScreenplayEnvelope,
    rolebooks: [sampleRolebookEnvelope],
    validation: sampleValidationEnvelope,
  }

  it.each([true, false])('preserves the explicit validation verdict %s for export gating', (passed) => {
    const dto = { ...sampleResults, validation: { ...sampleValidationEnvelope,
      content: { ...sampleValidationEnvelope.content, issues: [], passed } } }
    expect(toRunResultsVM(dto).validationReport?.passed).toBe(passed)
  })

  it('maps run status, screenplay, rolebooks and validation together', () => {
    const vm = toRunResultsVM(sampleResults)
    const expected: RunResultsVM = {
      runStatus: expect.objectContaining({ runId: 'run:proj_demo:abc123', status: 'COMPLETED' }),
      screenplay: expect.objectContaining({ version: 1, scenes: expect.any(Array) }),
      rolebooks: [expect.any(Object)],
      validationReport: expect.objectContaining({ version: 1, issues: expect.any(Array) }),
    }
    expect(vm).toMatchObject(expected)
  })

  it('maps screenplay block types to UI shapes (incl. parenthetical/transition)', () => {
    const vm = toRunResultsVM(sampleResults)
    const blocks = vm.screenplay!.scenes[0].blocks
    const types: ScreenplayBlockTypeVM[] = blocks.map((b) => b.block_type)
    expect(types).toEqual(['heading', 'dialogue', 'parenthetical', 'transition'])
    expect(blocks[1].line_id).toBe('dlg_001')
    expect(blocks[1].rationale).toBe('台词直接引用原文')
  })

  it('maps rolebooks into scene entries + line references', () => {
    const vm = toRunResultsVM(sampleResults)
    const rb = vm.rolebooks[0]
    expect(rb.character_id).toBe('char_linche')
    expect(rb.scene_entries).toEqual([
      { scene_id: 'scene_001', scene_number: 1, goal: '摆脱追兵', location: '林澈被围堵在仓库' },
    ])
    expect(rb.lines[0].text).toBe('你们追得还真紧。')
    expect(rb.lines[0].cue_before).toBe('林澈转过身')
  })

  it('maps validation issues with severity and repairability', () => {
    const vm = toRunResultsVM(sampleResults)
    const issues = vm.validationReport!.issues
    expect(issues).toHaveLength(2)
    expect(issues[0].code).toBe('EVIDENCE_GAP')
    expect(issues[0].severity).toBe('warning')
    expect(issues[0].suggestion).toBeNull()
    expect(issues[1].code).toBe('CUE_ORPHAN')
    expect(issues[1].severity).toBe('error')
    expect(issues[1].suggestion).toBe('可自动修复')
  })

  it('keeps unmaterialized artifacts explicit (null / []) — never fake completion', () => {
    const notReady: RunResultsResponse = {
      run_status: { ...sampleRunStatus, status: 'WAITING_REVIEW', progress: 0.85 },
      screenplay: null,
      rolebooks: [],
      validation: null,
    }
    const vm = toRunResultsVM(notReady)
    expect(vm.screenplay).toBeNull()
    expect(vm.rolebooks).toEqual([])
    expect(vm.validationReport).toBeNull()
    expect(vm.runStatus?.status).toBe('WAITING_REVIEW')
  })
})

/* ─── tests: POST /runs/{run_id}/resume ──────────────────────────────────── */

describe('adapters: toResumeResultVM (POST /runs/{id}/resume)', () => {
  it('maps accepted + resumed run status', () => {
    const dto: ResumeResponse = {
      accepted: true,
      run_status: { ...sampleRunStatus, status: 'RUNNING', progress: 0.1 },
    }
    const vm = toResumeResultVM(dto)
    const expected: ResumeResultVM = {
      accepted: true,
      runStatus: expect.objectContaining({ runId: 'run:proj_demo:abc123', status: 'RUNNING' }),
    }
    expect(vm).toMatchObject(expected)
    expect(vm.accepted).toBe(true)
    expect(vm.runStatus.progress).toBe(0.1)
  })

  it('surfaces rejected (non-202 semantic) responses without fabricating', () => {
    const dto: ResumeResponse = {
      accepted: false,
      run_status: { ...sampleRunStatus, status: 'WAITING_REVIEW', progress: 0.9 },
    }
    const vm = toResumeResultVM(dto)
    expect(vm.accepted).toBe(false)
    expect(vm.runStatus.status).toBe('WAITING_REVIEW')
  })
})

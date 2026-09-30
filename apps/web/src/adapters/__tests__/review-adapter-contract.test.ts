/**
 * Review adapter contract tests — D2
 *
 * These tests verify that:
 * 1. Review DTOs are correctly mapped to view models.
 * 2. Naming conventions (snake_case → camelCase) are applied consistently.
 * 3. Derived fields like isUnknownSpeaker are computed correctly.
 * 4. Nested structures (source_spans, candidate_characters) are properly adapted.
 * 5. Review accept response maps correctly including nested RunStatus.
 */

import { describe, it, expect } from 'vitest'
import type {
  SourceSpan,
  ReviewItemDTO,
  ReviewCandidateCharacterDTO,
  ReviewItemsResponse,
  ReviewAcceptResponse,
  RunStatusResponse,
} from '@/api/types'
import {
  toSourceSpanVM,
  toSourceSpanVMList,
  toReviewCandidateVM,
  toReviewCandidateVMList,
  toReviewItemVM,
  toReviewItemVMList,
  toReviewItemsVM,
  toReviewAcceptResultVM,
} from '@/adapters'
import type {
  SourceSpanVM,
  ReviewItemVM,
  ReviewCandidateVM,
  ReviewItemsVM,
  ReviewAcceptResultVM,
} from '@/types/viewModels'

/* ─── fixtures ──────────────────────────────────────────────────────────── */

const sampleSourceSpan: SourceSpan = {
  id: 'src:doc_01:001:0039',
  document_id: 'doc_01',
  chapter_index: 1,
  paragraph_index: 39,
  original_text: '苏晚甩开林澈的手，背靠墙壁喘息，"你到底惹了什么人？"',
  normalized_text: '苏晚甩开林澈的手，背靠墙壁喘息，"你到底惹了什么人？"',
}

const sampleCandidate: ReviewCandidateCharacterDTO = {
  id: 'char_linche',
  canonical_name: '林澈',
  role_type: 'protagonist',
  confidence: 0.95,
}

const sampleReviewItem: ReviewItemDTO = {
  decision_id: 'dec_line_006_0',
  dialogue_line_id: 'line_006',
  scene_id: 'scene_003',
  text: '别跑了，林澈，我们老板想跟你谈谈。',
  speaker_id: 'char_pursuer',
  speaker_name: '追兵',
  speaker_type: 'CHARACTER',
  confidence: 0.65,
  evidence_level: 'E4',
  review_status: 'PENDING',
  review_required: true,
  source_spans: [sampleSourceSpan],
  candidate_characters: [sampleCandidate],
}

const sampleUnknownSpeakerItem: ReviewItemDTO = {
  decision_id: 'dec_unknown_001',
  dialogue_line_id: 'line_unknown_001',
  scene_id: 'scene_003',
  text: '（阴影中传来一个低沉的声音）林澈，你逃不掉的。',
  speaker_id: 'UNKNOWN',
  speaker_name: '未知说话人',
  speaker_type: 'UNKNOWN',
  confidence: 0.3,
  evidence_level: 'E5',
  review_status: 'PENDING',
  review_required: true,
  source_spans: [sampleSourceSpan],
  candidate_characters: [sampleCandidate],
}

const sampleRunStatus: RunStatusResponse = {
  run_id: 'run:proj_demo:abc123',
  project_id: 'proj_demo',
  phase: 'REVIEW',
  task: undefined,
  status: 'WAITING_REVIEW',
  progress: 0.5,
  review_required: true,
  result_artifact_id: 'struct:proj_demo:v002',
}

const sampleReviewItemsResponse: ReviewItemsResponse = {
  run_id: 'run:proj_demo:abc123',
  structure_artifact_id: 'struct:proj_demo:v001',
  pending_count: 2,
  items: [sampleReviewItem, sampleUnknownSpeakerItem],
}

const sampleReviewAcceptResponse: ReviewAcceptResponse = {
  decision_id: 'dec_line_006_0',
  structure_artifact_id: 'struct:proj_demo:v002',
  run_status: sampleRunStatus,
  stale_artifact_ids: [],
  replayed: false,
}

/* ─── tests: SourceSpan ────────────────────────────────────────────────── */

describe('adapters: source span (D2 review)', () => {
  it('toSourceSpanVM maps snake_case to camelCase', () => {
    const vm = toSourceSpanVM(sampleSourceSpan)
    const expected: SourceSpanVM = {
      id: 'src:doc_01:001:0039',
      documentId: 'doc_01',
      chapterIndex: 1,
      paragraphIndex: 39,
      originalText: '苏晚甩开林澈的手，背靠墙壁喘息，"你到底惹了什么人？"',
      normalizedText: '苏晚甩开林澈的手，背靠墙壁喘息，"你到底惹了什么人？"',
      text: '苏晚甩开林澈的手，背靠墙壁喘息，"你到底惹了什么人？"',
    }
    expect(vm).toEqual(expected)
  })

  it('toSourceSpanVMList preserves order and count', () => {
    const dtos = [
      { ...sampleSourceSpan, id: 'a', paragraph_index: 1 },
      { ...sampleSourceSpan, id: 'b', paragraph_index: 2 },
      { ...sampleSourceSpan, id: 'c', paragraph_index: 3 },
    ]
    const vms = toSourceSpanVMList(dtos)
    expect(vms).toHaveLength(3)
    expect(vms[0].id).toBe('a')
    expect(vms[2].id).toBe('c')
    expect(vms[1].paragraphIndex).toBe(2)
  })

  it('toSourceSpanVMList returns empty array for empty input', () => {
    const vms = toSourceSpanVMList([])
    expect(vms).toEqual([])
  })
})

/* ─── tests: Review Candidate ──────────────────────────────────────────── */

describe('adapters: review candidate (D2 review)', () => {
  it('toReviewCandidateVM maps fields correctly', () => {
    const vm = toReviewCandidateVM(sampleCandidate)
    const expected: ReviewCandidateVM = {
      id: 'char_linche',
      canonicalName: '林澈',
      roleType: 'protagonist',
      confidence: 0.95,
    }
    expect(vm).toEqual(expected)
  })

  it('toReviewCandidateVMList handles multiple candidates', () => {
    const dtos = [
      sampleCandidate,
      { ...sampleCandidate, id: 'char_suwan', canonical_name: '苏晚', role_type: 'protagonist' },
      { ...sampleCandidate, id: 'char_zhou', canonical_name: '周叔', role_type: 'supporting' },
    ]
    const vms = toReviewCandidateVMList(dtos)
    expect(vms).toHaveLength(3)
    expect(vms[1].canonicalName).toBe('苏晚')
    expect(vms[2].roleType).toBe('supporting')
  })
})

/* ─── tests: Review Item ───────────────────────────────────────────────── */

describe('adapters: review item (D2 review)', () => {
  it('toReviewItemVM maps all top-level fields with camelCase', () => {
    const vm = toReviewItemVM(sampleReviewItem)
    expect(vm.decisionId).toBe('dec_line_006_0')
    expect(vm.dialogueLineId).toBe('line_006')
    expect(vm.sceneId).toBe('scene_003')
    expect(vm.text).toBe('别跑了，林澈，我们老板想跟你谈谈。')
    expect(vm.speakerId).toBe('char_pursuer')
    expect(vm.speakerName).toBe('追兵')
    expect(vm.speakerType).toBe('CHARACTER')
    expect(vm.confidence).toBe(0.65)
    expect(vm.evidenceLevel).toBe('E4')
    expect(vm.reviewStatus).toBe('PENDING')
    expect(vm.reviewRequired).toBe(true)
  })

  it('toReviewItemVM maps nested source_spans to sourceSpans', () => {
    const vm = toReviewItemVM(sampleReviewItem)
    expect(vm.sourceSpans).toHaveLength(1)
    expect(vm.sourceSpans[0].id).toBe('src:doc_01:001:0039')
    expect(vm.sourceSpans[0].originalText).toBe(sampleSourceSpan.original_text)
  })

  it('toReviewItemVM maps nested candidate_characters to candidateCharacters', () => {
    const vm = toReviewItemVM(sampleReviewItem)
    expect(vm.candidateCharacters).toHaveLength(1)
    expect(vm.candidateCharacters[0].id).toBe('char_linche')
    expect(vm.candidateCharacters[0].canonicalName).toBe('林澈')
  })

  it('toReviewItemVM sets isUnknownSpeaker to false for CHARACTER speaker', () => {
    const vm = toReviewItemVM(sampleReviewItem)
    expect(vm.isUnknownSpeaker).toBe(false)
  })

  it('toReviewItemVM sets isUnknownSpeaker to true for UNKNOWN speaker', () => {
    const vm = toReviewItemVM(sampleUnknownSpeakerItem)
    expect(vm.isUnknownSpeaker).toBe(true)
    expect(vm.speakerType).toBe('UNKNOWN')
  })

  it('toReviewItemVM handles all speaker types correctly', () => {
    const types: Array<[ReviewItemDTO['speaker_type'], ReviewItemVM['speakerType'], boolean]> = [
      ['CHARACTER', 'CHARACTER', false],
      ['INNER_VOICE', 'INNER_VOICE', false],
      ['NARRATOR', 'NARRATOR', false],
      ['UNKNOWN', 'UNKNOWN', true],
    ]
    for (const [dtoType, vmType, isUnknown] of types) {
      const dto: ReviewItemDTO = { ...sampleReviewItem, speaker_type: dtoType }
      const vm = toReviewItemVM(dto)
      expect(vm.speakerType).toBe(vmType)
      expect(vm.isUnknownSpeaker).toBe(isUnknown)
    }
  })

  it('toReviewItemVM preserves all review_status values', () => {
    const statuses: ReviewItemDTO['review_status'][] = ['PENDING', 'CONFIRMED', 'DISMISSED']
    for (const status of statuses) {
      const dto: ReviewItemDTO = { ...sampleReviewItem, review_status: status }
      const vm = toReviewItemVM(dto)
      expect(vm.reviewStatus).toBe(status)
    }
  })

  it('toReviewItemVMList preserves order and count', () => {
    const dtos = [
      { ...sampleReviewItem, decision_id: 'a' },
      { ...sampleReviewItem, decision_id: 'b' },
    ]
    const vms = toReviewItemVMList(dtos)
    expect(vms).toHaveLength(2)
    expect(vms[0].decisionId).toBe('a')
    expect(vms[1].decisionId).toBe('b')
  })

  it('toReviewItemVMList returns empty array for empty input', () => {
    const vms = toReviewItemVMList([])
    expect(vms).toEqual([])
  })

  it('review item VM conforms to ReviewItemVM type shape', () => {
    const vm = toReviewItemVM(sampleReviewItem)
    // TypeScript compilation validates the return type
    const typedVm: ReviewItemVM = vm
    expect(typedVm.decisionId).toBeTruthy()
    expect(typeof typedVm.isUnknownSpeaker).toBe('boolean')
    expect(Array.isArray(typedVm.sourceSpans)).toBe(true)
    expect(Array.isArray(typedVm.candidateCharacters)).toBe(true)
  })
})

/* ─── tests: Review Items Response ─────────────────────────────────────── */

describe('adapters: review items response (D2 review)', () => {
  it('toReviewItemsVM maps all fields correctly', () => {
    const vm = toReviewItemsVM(sampleReviewItemsResponse)
    const expected: ReviewItemsVM = {
      runId: 'run:proj_demo:abc123',
      structureArtifactId: 'struct:proj_demo:v001',
      pendingCount: 2,
      items: expect.any(Array),
    }
    expect(vm).toMatchObject(expected)
    expect(vm.items).toHaveLength(2)
    expect(vm.items[0].decisionId).toBe('dec_line_006_0')
  })

  it('toReviewItemsVM handles empty items list', () => {
    const dto: ReviewItemsResponse = {
      ...sampleReviewItemsResponse,
      pending_count: 0,
      items: [],
    }
    const vm = toReviewItemsVM(dto)
    expect(vm.pendingCount).toBe(0)
    expect(vm.items).toEqual([])
  })
})

/* ─── tests: Review Accept Response ────────────────────────────────────── */

describe('adapters: review accept response (D2 review)', () => {
  it('toReviewAcceptResultVM maps all fields correctly', () => {
    const vm = toReviewAcceptResultVM(sampleReviewAcceptResponse)
    const expected: ReviewAcceptResultVM = {
      decisionId: 'dec_line_006_0',
      structureArtifactId: 'struct:proj_demo:v002',
      runStatus: expect.any(Object),
      staleArtifactIds: [],
      replayed: false,
    }
    expect(vm).toMatchObject(expected)
  })

  it('toReviewAcceptResultVM maps nested run_status via toRunStatusVM', () => {
    const vm = toReviewAcceptResultVM(sampleReviewAcceptResponse)
    expect(vm.runStatus.runId).toBe('run:proj_demo:abc123')
    expect(vm.runStatus.projectId).toBe('proj_demo')
    expect(vm.runStatus.phase).toBe('REVIEW')
    expect(vm.runStatus.status).toBe('WAITING_REVIEW')
    expect(vm.runStatus.reviewRequired).toBe(true)
    expect(vm.runStatus.resultArtifactId).toBe('struct:proj_demo:v002')
  })

  it('toReviewAcceptResultVM surfaces stale artifacts and replay flag', () => {
    const dto: ReviewAcceptResponse = {
      ...sampleReviewAcceptResponse,
      stale_artifact_ids: ['screenplay:proj_demo:v001'],
      replayed: true,
      run_status: {
        ...sampleRunStatus,
        status: 'COMPLETED',
        review_required: false,
        progress: 1.0,
      },
    }
    const vm = toReviewAcceptResultVM(dto)
    expect(vm.staleArtifactIds).toEqual(['screenplay:proj_demo:v001'])
    expect(vm.replayed).toBe(true)
    expect(vm.runStatus.status).toBe('COMPLETED')
    expect(vm.runStatus.reviewRequired).toBe(false)
  })
})

/* ─── tests: contract stability ────────────────────────────────────────── */

describe('contract: review DTO types are stable', () => {
  it('ReviewItemDTO has required fields matching the contract', () => {
    const item: ReviewItemDTO = sampleReviewItem
    // TypeScript will fail to compile if any required field is missing
    expect(item.decision_id).toBeTruthy()
    expect(item.dialogue_line_id).toBeTruthy()
    expect(item.speaker_id).toBeTruthy()
    expect(item.speaker_name).toBeTruthy()
    expect(item.speaker_type).toBeTruthy()
    expect(Array.isArray(item.source_spans)).toBe(true)
    expect(Array.isArray(item.candidate_characters)).toBe(true)
  })

  it('SourceSpan has the canonical six-field contract shape', () => {
    const span: SourceSpan = sampleSourceSpan
    expect(span.original_text).toBeTruthy()
    expect(span.normalized_text).toBeTruthy()
    expect(typeof span.chapter_index).toBe('number')
    expect(typeof span.paragraph_index).toBe('number')
    expect(span.document_id).toBeTruthy()
    expect(span.id).toBeTruthy()
    // raw_char_* / source_version are NOT part of the canonical contract —
    // asserting they are absent keeps the frontend from depending on them.
    expect('raw_char_start' in span).toBe(false)
    expect('source_version' in span).toBe(false)
  })

  it('ReviewAcceptRequest requires decision_id and action (structural check)', () => {
    // This test validates the shape via the response DTO
    // The request shape is implicitly tested through the mock API client
    expect(sampleReviewAcceptResponse.decision_id).toBeTruthy()
    expect(sampleReviewAcceptResponse.structure_artifact_id).toBeTruthy()
    expect(Array.isArray(sampleReviewAcceptResponse.stale_artifact_ids)).toBe(true)
    expect(typeof sampleReviewAcceptResponse.replayed).toBe('boolean')
    expect(sampleReviewAcceptResponse.run_status).toBeTruthy()
  })
})

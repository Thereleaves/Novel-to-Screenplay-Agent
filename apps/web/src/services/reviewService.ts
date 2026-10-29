/**
 * Review Service — D2
 *
 * Wraps review API endpoints, returning view models.
 * Pages should only consume these view models — they must NOT import
 * from `@/api/types.ts` or `@/api/client.ts` directly.
 *
 * acceptReviewDecision uses the Runtime endpoint
 * POST /api/runs/{run_id}/reviews/{review_id}/accept.
 * The queue is derived from the canonical structure; review identity is NOT
 * the request decision_id (which is an independent idempotency key).
 */

import {
  getReviewItems as apiGetReviewItems,
  acceptReviewDecision as apiAcceptReviewDecision,
  getRunStructure,
  getSourceSpans,
  USE_MOCK_API,
} from '@/api/client'
import type { ReviewAcceptRequest } from '@/api/types'
import {
  toReviewItemsVM,
  toReviewAcceptResultVM,
  toSourceSpanVM,
} from '@/adapters'
import type {
  ReviewItemsVM,
  ReviewAcceptResultVM,
  ReviewActionVM,
} from '@/types/viewModels'

/* ─── Fetch review items ────────────────────────────────────────────────── */

export async function getReviewItems(
  projectId: string,
  runId: string,
  sourceId?: string | null,
): Promise<ReviewItemsVM> {
  if (USE_MOCK_API) return toReviewItemsVM(await apiGetReviewItems(projectId, runId))
  const snapshot = await getRunStructure(runId)
  if (snapshot.run_status.project_id !== projectId) throw new Error('运行不属于当前项目')
  const boundSourceId = snapshot.source_id ?? sourceId
  const spans = boundSourceId ? (await getSourceSpans(projectId, boundSourceId)).spans : []
  const story = snapshot.structure
  const items = (story.dialogues ?? []).filter((line) => line.review_status === 'PENDING').map((line) => {
    const scene = (story.scenes ?? []).find((item) => item.id === line.scene_id)
    return {
      // UI row identity only. submitReviewDecision generates the actual decision_id.
      decisionId: line.id,
      dialogueLineId: line.id,
      sceneId: line.scene_id,
      text: line.text,
      speakerId: line.speaker_id ?? null,
      speakerName: story.characters?.find((c) => c.id === line.speaker_id)?.canonical_name ?? line.speaker_type,
      speakerType: line.speaker_type,
      confidence: line.confidence,
      evidenceLevel: line.evidence_level,
      reviewStatus: 'PENDING' as const,
      reviewRequired: true,
      sourceSpans: spans.filter((span) => line.source_span_ids?.includes(span.id)).map(toSourceSpanVM),
      candidateCharacters: (story.characters ?? []).filter((c) => scene?.cast_ids?.includes(c.id)).map((c) => ({
        id: c.id, canonicalName: c.canonical_name, roleType: c.role_type ?? '', confidence: null,
      })),
      isUnknownSpeaker: line.speaker_type === 'UNKNOWN',
    }
  })
  return {runId, structureArtifactId: snapshot.artifact_id, pendingCount: items.length, items}
}

/* ─── Accept review decision ────────────────────────────────────────────── */

export interface AcceptReviewParams {
  projectId: string
  runId: string
  reviewId: string
  decisionId: string
  expectedStructureArtifactId: string
  expectedSpeakerId: string | null
  action: ReviewActionVM
  toCharacterId?: string
}

export async function acceptReviewDecision(
  params: AcceptReviewParams,
): Promise<ReviewAcceptResultVM> {
  const body: ReviewAcceptRequest = {
    decision_id: params.decisionId,
    expected_structure_artifact_id: params.expectedStructureArtifactId,
    expected_speaker_id: params.expectedSpeakerId,
    action: params.action,
    to_character_id: params.toCharacterId,
  }
  const dto = await apiAcceptReviewDecision(
    params.runId,
    params.reviewId,
    body,
  )
  return toReviewAcceptResultVM(dto)
}

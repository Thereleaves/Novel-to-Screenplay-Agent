/**
 * Review Service — D2
 *
 * Wraps review API endpoints, returning view models.
 * Pages should only consume these view models — they must NOT import
 * from `@/api/types.ts` or `@/api/client.ts` directly.
 *
 * acceptReviewDecision uses the Runtime endpoint
 * POST /api/runs/{run_id}/reviews/{review_id}/accept (review_id = decision_id).
 * review items listing is still mock-only (awaiting C's items contract).
 */

import {
  getReviewItems as apiGetReviewItems,
  acceptReviewDecision as apiAcceptReviewDecision,
} from '@/api/client'
import type { ReviewAcceptRequest } from '@/api/types'
import {
  toReviewItemsVM,
  toReviewAcceptResultVM,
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
): Promise<ReviewItemsVM> {
  const dto = await apiGetReviewItems(projectId, runId)
  return toReviewItemsVM(dto)
}

/* ─── Accept review decision ────────────────────────────────────────────── */

export interface AcceptReviewParams {
  projectId: string
  runId: string
  decisionId: string
  expectedStructureArtifactId: string
  expectedSpeakerId: string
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
    params.decisionId,
    body,
  )
  return toReviewAcceptResultVM(dto)
}

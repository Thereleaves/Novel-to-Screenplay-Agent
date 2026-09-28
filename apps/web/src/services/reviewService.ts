/**
 * Review Service — D2
 *
 * Wraps review API endpoints, returning view models.
 * Pages should only consume these view models — they must NOT import
 * from `@/api/generated.ts` or `@/api/client.ts` directly.
 *
 * ⚠️ Currently uses mock-only API endpoints (backend not yet implemented).
 * Replace with real API calls once backend Phase C review endpoints are live.
 */

import {
  getReviewItems as apiGetReviewItems,
  acceptReviewDecision as apiAcceptReviewDecision,
} from '@/api/client'
import type { ReviewAcceptRequest } from '@/api/generated'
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
    params.projectId,
    params.runId,
    body,
  )
  return toReviewAcceptResultVM(dto)
}

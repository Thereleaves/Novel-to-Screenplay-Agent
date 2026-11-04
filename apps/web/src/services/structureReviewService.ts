import { getStructureReview, acceptStructureReview, continueStructureReview } from '@/api/client'
import { toRunStatusVM } from '@/adapters'
import type { components } from '@/api/generated-schema'
import type { RunStatusVM } from '@/types/viewModels'

export interface StructureReviewVM {
  artifactId: string
  fingerprint: string
  run: RunStatusVM
  conflicts: { alias: string; reason: string; evidence: string[];
    candidates: { value: string; label: string }[]; supported: boolean }[]
  pending: { id: string; label: string; evidence: string[] }[]
  canConfirm: boolean
  canContinue: boolean
}

function adapt(dto: components['schemas']['StructureReviewResponse']): StructureReviewVM {
  const normalize = (value: string) => value.trim().split(/\s+/).join(' ')
  const characters = dto.structure.characters ?? []
  const spans = new Map(dto.snapshot.source_spans.map(s => [s.id, s.normalized_text]))
  const evidence = (ids: string[]) => ids.map(id => spans.get(id) ?? id)
  return {
    artifactId: dto.artifact_id, fingerprint: dto.fingerprint, run: toRunStatusVM(dto.run_status),
    conflicts: dto.unresolved.map(item => ({
      alias: item.mention, reason: item.reason, evidence: evidence(item.span_ids),
      supported: item.kind === 'ALIAS_CONFLICT' && !characters.some(c => c.canonical_name === item.mention),
      candidates: characters.filter((c, index) => {
        const raw = dto.snapshot.raw.characters[index]
        return [c.canonical_name, ...(raw.aliases ?? [])].some(name => (item.candidates ?? []).includes(normalize(name)))
      }).map(c => ({ value: c.id, label: c.canonical_name })),
    })),
    pending: dto.pending_review_ids.map(id => {
      const index = characters.findIndex(c => c.id === id)
      const scene = (dto.structure.scenes ?? []).find(s => s.id === id)
      return { id, label: index >= 0 ? `角色：${characters[index].canonical_name}` : scene ? `场景：${scene.location ?? id}` : id,
        evidence: evidence(index >= 0 ? dto.snapshot.raw.characters[index].evidence_span_ids : scene?.source_span_ids ?? []) }
    }),
    canConfirm: dto.unresolved.length === 0,
    canContinue: dto.unresolved.length === 0 && dto.pending_review_ids.length === 0,
  }
}

export async function loadStructureReview(runId: string) {
  return adapt(await getStructureReview(runId))
}

export async function saveStructureDecision(runId: string, snapshot: StructureReviewVM,
  decisionId: string, decision: { alias: string; target: string } | { reviewId: string }) {
  const body = { decision_id: decisionId, expected_artifact_id: snapshot.artifactId,
    expected_fingerprint: snapshot.fingerprint,
    ...('alias' in decision ? { action: 'RESOLVE_ALIAS' as const, alias: decision.alias,
      target_character_id: decision.target } : { action: 'CONFIRM' as const, review_id: decision.reviewId }) }
  return adapt(await acceptStructureReview(runId, body))
}

export async function continueReviewedStructure(runId: string, snapshot: StructureReviewVM) {
  const dto = await continueStructureReview(runId, { expected_artifact_id: snapshot.artifactId,
    expected_fingerprint: snapshot.fingerprint })
  return toRunStatusVM(dto.run_status)
}

import type { ChapterState } from '@/services/chapterExperimentService'
import type { ChapterProposal } from './chapterProposal'
import { readCandidate } from './chapterCandidate'

export interface ReviewContext {
  context_sha256: string; binding: { project_id: string; run_id: string; source_sha256: string; revision: number; candidate_sha256: string }
  proposal_sha256: string; state: 'BLOCKED' | 'NEEDS_REVIEW' | 'AWAITING_HUMAN_CONFIRMATION'
  risks: { id: string; side: string; code: string; target: string; severity: 'BLOCK' | 'REVIEW' }[]
  checklist: { key: string; label: string }[]; existing: DecisionReceipt | null
}
export interface DecisionReceipt {
  kind: 'PROPOSAL_DECISION'; decision_id: string; context_sha256: string
  parent_binding: ReviewContext['binding']; proposal_sha256: string
  decision: 'CONFIRM' | 'REJECT'; reviewer: string; reason: string
  version_id: string | null; candidate: Record<string, unknown> | null
  published: false; original_unchanged: true; human_identity_verified: false; model_calls: 0
}
const hash = (v: unknown) => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v)
export function validateReviewContext(raw: unknown, p: ChapterProposal): ReviewContext {
  const c = raw as ReviewContext
  if (!c || !hash(c.context_sha256) || c.proposal_sha256 !== p.proposal?.proposal_sha256
    || c.binding?.project_id !== p.project_id || c.binding.run_id !== p.run_id || c.binding.source_sha256 !== p.source_sha256
    || c.binding.revision !== p.revision || c.binding.candidate_sha256 !== p.candidate_sha256
    || !['BLOCKED', 'NEEDS_REVIEW', 'AWAITING_HUMAN_CONFIRMATION'].includes(c.state)
    || !Array.isArray(c.risks) || c.risks.some(r => !hash(r.id) || typeof r.target !== 'string'
      || typeof r.code !== 'string' || typeof r.side !== 'string' || !['BLOCK', 'REVIEW'].includes(r.severity))
    || new Set(c.risks.map(r => r.id)).size !== c.risks.length
    || !Array.isArray(c.checklist) || c.checklist.length < 5
    || c.checklist.some(i => !i || typeof i.key !== 'string' || !i.key || typeof i.label !== 'string' || !i.label)
    || new Set(c.checklist.map(i => i.key)).size !== c.checklist.length
    || (c.existing !== null && typeof c.existing !== 'object')) throw new Error('复核上下文无效，请重新读取。')
  if (c.risks.some(r => r.severity === 'BLOCK') && c.state !== 'BLOCKED') throw new Error('复核阻挡状态冲突。')
  return c
}

export function reviewedState(raw: unknown, context: ReviewContext, p: ChapterProposal, state: ChapterState): ChapterState | null {
  const r = raw as DecisionReceipt
  if (!r || r.kind !== 'PROPOSAL_DECISION' || !hash(r.decision_id) || r.context_sha256 !== context.context_sha256
    || r.parent_binding?.project_id !== context.binding.project_id || r.parent_binding.run_id !== context.binding.run_id
    || r.parent_binding.source_sha256 !== context.binding.source_sha256 || r.parent_binding.revision !== state.revision
    || r.parent_binding.candidate_sha256 !== context.binding.candidate_sha256
    || r.proposal_sha256 !== context.proposal_sha256 || r.published !== false || r.original_unchanged !== true
    || r.human_identity_verified !== false || r.model_calls !== 0 || !r.reviewer?.trim() || !r.reason?.trim()) {
    throw new Error('决定回执与当前原稿不一致，禁止展示或导出。')
  }
  if (r.decision === 'REJECT') {
    if (r.candidate !== null || r.version_id !== null) throw new Error('拒绝记录不得包含新候选。')
    return null
  }
  if (r.decision !== 'CONFIRM' || context.state === 'BLOCKED' || !r.version_id || !/^reviewed:[a-f0-9]{64}$/.test(r.version_id)) {
    throw new Error('未确认或被阻挡的提案不得生成候选。')
  }
  const next: ChapterState = { ...state, generation_result: { outcome: 'READY_CANDIDATE', candidate: r.candidate },
    reviewed_version: { version_id: r.version_id, decision_id: r.decision_id, context_sha256: r.context_sha256,
      parent_revision: state.revision, reviewer: r.reviewer, reason: r.reason, human_identity_verified: false } }
  const original = readCandidate(state), candidate = readCandidate(next)
  const edits = p.proposal?.edits ?? []
  if (candidate.source_artifact_id !== original.source_artifact_id || candidate.target_format !== original.target_format
    || candidate.screenplay.scenes?.length !== original.screenplay.scenes?.length) throw new Error('新候选改变了非提案范围。')
  for (const [i, scene] of (original.screenplay.scenes ?? []).entries()) {
    const after = candidate.screenplay.scenes![i]
    if (after.id !== scene.id || after.source_scene_id !== scene.source_scene_id || after.blocks?.length !== scene.blocks?.length) throw new Error('新候选场景不一致。')
    for (const [j, block] of (scene.blocks ?? []).entries()) {
      const changed = after.blocks![j], edit = edits.find(e => e.line_id === block.line_id)
      const expected = { ...block, ...(edit ? { text: edit.after, transformation_type: 'PARAPHRASE',
        rationale: 'Explicitly reviewed dialogue proposal; not a verbatim quotation.' } : {}) }
      // Object member ordering is not significant; every field and no extra field.
      if (Object.keys(changed).length !== Object.keys(expected).length || Object.entries(expected).some(([key, value]) =>
        JSON.stringify(changed[key as keyof typeof changed]) !== JSON.stringify(value))) throw new Error('新候选与已确认修改不一致。')
    }
  }
  return next
}

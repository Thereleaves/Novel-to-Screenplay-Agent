import type { ChapterSourceChecks } from '../chapterSourceChecks'

export function checks(): ChapterSourceChecks {
  return { from_unit_index: 0, current: { context_sha256: 'a'.repeat(64), reviewed: false,
    remaining_risk_ids: ['b'.repeat(64)], report: {
      version: 'structure-source-checks@v0.4', report_sha256: 'c'.repeat(64), status: 'REVIEW_REQUIRED',
      semantic_fidelity_certified: false, automatic_publication_allowed: false,
      risks: [{ id: 'b'.repeat(64), code: 'LOCATION_LITERAL_ANCHOR_MISSING', scene_index: 0,
        detail: '地点缺少本场逐字锚点；请核对原文。', semantic_error_certified: false,
        citations: [{ span_id: 'src:book:0:0', start: 0, end: 7, quote: '苏晚来到书房。' }] }],
    } } }
}

export function packet() {
  const context = checks().current!
  return { context_sha256: context.context_sha256, decisions: context.report.risks.map(r => ({
    risk_id: r.id, action: 'KEEP_WITH_SOURCE', reviewer: 'HUMAN', reason: '根据所示原文明确核对当前场景地点。',
    citations: r.citations,
  })) }
}

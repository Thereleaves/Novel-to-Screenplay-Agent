import type { ChapterQualityReport } from './chapterQuality'

export interface QualityRisk { code: string; target: string; severity: 'BLOCK' | 'REVIEW' }
/** Separate workflow state, never a correction of the model's opinions. */
export function qualityReviewGate(report: ChapterQualityReport) {
  const risks: QualityRisk[] = []
  for (const [name, item] of Object.entries(report.assessment.constraints).sort(([a], [b]) => a.localeCompare(b))) {
    if (item.result !== 'PASS') risks.push({ code: `MODEL_CONSTRAINT_${item.result}`, target: name,
      severity: item.result === 'FAIL' ? 'BLOCK' : 'REVIEW' })
  }
  for (const [name, item] of Object.entries(report.assessment.dimensions).sort(([a], [b]) => a.localeCompare(b))) {
    if (item.score === null) risks.push({ code: 'MISSING_DIMENSION_CONTEXT', target: name, severity: 'REVIEW' })
    else if (item.score === 2 || item.score === 4) risks.push({ code: 'INTERMEDIATE_SCORE_BASIS_NEEDS_REVIEW', target: name, severity: 'REVIEW' })
  }
  for (const name of report.unsupported_score_dimensions) risks.push({ code: 'UNSUPPORTED_NUMERIC_SCORE', target: name, severity: 'REVIEW' })
  return { state: risks.some(r => r.severity === 'BLOCK') ? 'BLOCKED' : risks.length ? 'NEEDS_REVIEW' : 'AWAITING_HUMAN_CONFIRMATION',
    risks, automaticAdoptionAllowed: false }
}

export const qualityRiskLabels: Record<string, string> = {
  MODEL_CONSTRAINT_FAIL: '模型报告约束失败，阻挡采用', MODEL_CONSTRAINT_UNCERTAIN: '模型无法确定，待复核',
  MISSING_DIMENSION_CONTEXT: '该维度依据不足', UNSUPPORTED_NUMERIC_SCORE: '缺依据却给出数字分，不可采信',
  INTERMEDIATE_SCORE_BASIS_NEEDS_REVIEW: '2/4分锚点依据须复核，不表示分数必然错误',
}

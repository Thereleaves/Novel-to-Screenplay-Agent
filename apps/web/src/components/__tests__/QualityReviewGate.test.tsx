import { afterEach, expect, it } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import QualityReportDetails from '../QualityReportDetails'
import { qualityReviewGate } from '@/utils/qualityReviewGate'
import { constraints, dimensions, type ChapterQualityReport } from '@/utils/chapterQuality'

function report(): ChapterQualityReport {
  const evidence = [{ line_id: 'l', quote: '别拆。' }]
  return { scene_id: 's', artifact_id: 'a', run_id: 'r', prompt_version: 'dialogue-quality-0.2.0',
    rubric_version: 'dialogue-quality-0.2', input_sha256: 'a'.repeat(64), rubric_sha256: 'b'.repeat(64),
    evaluation_scope: 'FULL_SCENE', scope: 'MODEL_OPINION_NOT_SEMANTIC_CERTIFICATION',
    requires_human_review: false, unsupported_score_dimensions: [], suggestions_actionable: false,
    automatic_publication_allowed: false, assessment: {
      dimensions: Object.fromEntries(Object.keys(dimensions).map(name => [name, { score: 5, reason: '有风险仍需阅读', suggestion: '人工复核', evidence }])),
      constraints: Object.fromEntries(constraints.map(name => [name, { result: 'PASS', reason: '模型原始意见', evidence }])),
    } }
}
afterEach(cleanup)

it('even perfect scores await human confirmation, preserving opinions', () => {
  const data = report(), frozen = JSON.stringify(data)
  render(<QualityReportDetails report={data} />)
  expect(screen.getByText(/待人工确认：模型未报告失败/)).toBeInTheDocument()
  expect(screen.getByText(/不通过关键词猜测语义/)).toBeInTheDocument()
  expect(qualityReviewGate(data).automaticAdoptionAllowed).toBe(false)
  expect(JSON.stringify(data)).toBe(frozen)
})

it.each(['FAIL', 'UNCERTAIN', 'null', '4', 'unsupported'])('separately shows %s risk without hiding high scores', kind => {
  const data = report()
  if (kind === 'FAIL' || kind === 'UNCERTAIN') data.assessment.constraints[constraints[0]].result = kind
  if (kind === 'null') data.assessment.dimensions.character_consistency.score = null
  if (kind === '4') data.assessment.dimensions.performability.score = 4
  if (kind === 'unsupported') data.unsupported_score_dimensions = ['character_consistency']
  const frozen = JSON.stringify(data)
  render(<QualityReportDetails report={data} />)
  expect(screen.getByText(kind === 'FAIL' ? /阻挡采用：存在失败项/ : /待复核：存在不确定/)).toBeInTheDocument()
  expect(screen.getByText('自然度：5 / 5')).toBeInTheDocument()
  expect(JSON.stringify(data)).toBe(frozen)
})

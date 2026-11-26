import type { ChapterConnection, ChapterState } from '@/services/chapterExperimentService'
import { readCandidate } from './chapterCandidate'

export const dimensions: Record<string, string> = { naturalness: '自然度', character_consistency: '人物一致性',
  context_fit: '情境适配', performability: '可表演性', economy_and_rhythm: '简洁与节奏' }
export const constraints = ['原文事实与人物意图不变', '说话人归属正确', '不新增无依据的信息', '关键对白不遗漏', '遵守用户确认的改编规则']
export const readableQualityPrompts = ['dialogue-quality-0.1.2', 'dialogue-quality-0.1.3', 'dialogue-quality-0.2.0']
interface Evidence { line_id: string; quote: string }
interface Opinion { reason: string; evidence: Evidence[] }
export interface ChapterQualityReport {
  scene_id: string; artifact_id: string; run_id: string; prompt_version: string; rubric_version: string
  input_sha256: string; rubric_sha256: string; evaluation_scope: string; scope: string
  requires_human_review: boolean; unsupported_score_dimensions: string[]
  suggestions_actionable: false; automatic_publication_allowed: false
  assessment: { dimensions: Record<string, Opinion & { score: number | null; suggestion: string }>
    constraints: Record<string, Opinion & { result: 'PASS' | 'FAIL' | 'UNCERTAIN' }> }
}
export interface ChapterQuality {
  project_id: string; run_id: string; source_sha256: string; revision: number; candidate_sha256: string
  status: 'NOT_APPLICABLE' | 'NOT_ASSESSED' | 'PARTIALLY_ASSESSED' | 'ASSESSED'; reports: ChapterQualityReport[]
  no_dialogue_scene_ids?: string[]
  review_findings?: { scene_id: string; input_sha256: string; findings: QualityFinding[] }[]
  unassessed_scene_ids: string[]; model_calls: 0; suggestions_actionable: false; automatic_publication_allowed: false
}
export interface QualityFinding {
  report_sha256: string; reviewer: string; reviewer_kind: 'AGENT' | 'HUMAN'
  target_kind: 'constraint' | 'dimension'; target: string
  code: 'CONCLUSION_REASON_CONFLICT' | 'MEANING_CHANGE_RISK' | 'SCORE_BASIS_UNCLEAR'
  severity: 'BLOCK' | 'REVIEW'; report_quote: string; explanation: string
}
const text = (value: unknown): value is string => typeof value === 'string' && !!value.trim()
const hash = (value: unknown) => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value)
const sameKeys = (value: object, keys: string[]) => Object.keys(value).sort().join('|') === [...keys].sort().join('|')

export function validateQualityReport(report: ChapterQualityReport, expected: {
  runId: string; artifactId: string; sceneId: string; lines: { line_id: string; text: string }[]
}): void {
  if (report.scene_id !== expected.sceneId || report.artifact_id !== expected.artifactId || report.run_id !== expected.runId
    || !readableQualityPrompts.includes(report.prompt_version)
    || !['dialogue-quality-0.1', 'dialogue-quality-0.2'].includes(report.rubric_version)
    || (report.rubric_version === 'dialogue-quality-0.2' && report.prompt_version !== 'dialogue-quality-0.2.0')
    || !hash(report.input_sha256) || !hash(report.rubric_sha256) || report.evaluation_scope !== 'FULL_SCENE'
    || report.scope !== 'MODEL_OPINION_NOT_SEMANTIC_CERTIFICATION' || typeof report.requires_human_review !== 'boolean'
    || report.suggestions_actionable !== false || report.automatic_publication_allowed !== false
    || !Array.isArray(report.unsupported_score_dimensions)
    || new Set(report.unsupported_score_dimensions).size !== report.unsupported_score_dimensions.length
    || report.unsupported_score_dimensions.some(name => !Object.prototype.hasOwnProperty.call(dimensions, name))
    || !sameKeys(report.assessment.dimensions, Object.keys(dimensions))
    || !sameKeys(report.assessment.constraints, constraints)) throw Error('INVALID_QUALITY_REPORT')
  const lines = new Map(expected.lines.map(line => [line.line_id, line.text])), covered = new Set<string>()
  if (!lines.size || lines.size !== expected.lines.length) throw Error('INVALID_QUALITY_LINES')
  for (const item of [...Object.values(report.assessment.dimensions), ...Object.values(report.assessment.constraints)]) {
    if (!text(item.reason) || !Array.isArray(item.evidence) || !item.evidence.length) throw Error('INVALID_QUALITY_OPINION')
    if (report.rubric_version === 'dialogue-quality-0.2'
      && ['无', '无。', '无理由', 'n/a', '暂无', '-'].includes(item.reason.trim().toLowerCase())) throw Error('INVALID_QUALITY_OPINION')
    for (const evidence of item.evidence) {
      if (!text(evidence.line_id) || !text(evidence.quote) || !lines.get(evidence.line_id)?.includes(evidence.quote)) throw Error('INVALID_QUALITY_EVIDENCE')
      covered.add(evidence.line_id)
    }
  }
  if (covered.size !== lines.size) throw Error('INCOMPLETE_QUALITY_COVERAGE')
  for (const item of Object.values(report.assessment.dimensions)) {
    if (!text(item.suggestion) || !(item.score === null || (Number.isInteger(item.score) && item.score >= 1 && item.score <= 5))) throw Error('INVALID_QUALITY_SCORE')
  }
  if (Object.values(report.assessment.constraints).some(item => !['PASS', 'FAIL', 'UNCERTAIN'].includes(item.result))) throw Error('INVALID_QUALITY_CONSTRAINT')
  if (!report.requires_human_review && (report.unsupported_score_dimensions.length
    || Object.values(report.assessment.dimensions).some(item => item.score === null)
    || Object.values(report.assessment.constraints).some(item => item.result !== 'PASS'))) throw Error('INVALID_QUALITY_REVIEW_FLAG')
}

/** Server validates full input/rubric hashes; browser independently checks displayed ownership and quotations. */
export function validateChapterQuality(raw: unknown, state: ChapterState, connection: ChapterConnection): ChapterQuality {
  try {
    const candidate = readCandidate(state), data = raw as ChapterQuality
    const snapshot = state.snapshot
    if (snapshot.project_id !== connection.project || snapshot.run_id !== connection.run || snapshot.source_sha256 !== connection.source
      || data.project_id !== connection.project || data.run_id !== connection.run || data.source_sha256 !== connection.source
      || data.revision !== state.revision || !hash(data.candidate_sha256) || data.model_calls !== 0
      || data.suggestions_actionable !== false || data.automatic_publication_allowed !== false
      || !Array.isArray(data.reports) || !Array.isArray(data.unassessed_scene_ids)) throw Error()
    if (new Set(data.reports.map(report => report.rubric_version)).size > 1) throw Error()
    const scenes = new Map((candidate.screenplay.scenes ?? []).map(scene => [scene.source_scene_id, scene]))
    if (scenes.size !== candidate.screenplay.scenes?.length) throw Error()
    const seen = new Set<string>()
    const empty = new Set([...scenes].filter(([, scene]) => !(scene.blocks ?? []).some(b => b.block_type === 'DIALOGUE')).map(([id]) => id))
    const noDialogue = data.no_dialogue_scene_ids ?? []
    if (!Array.isArray(noDialogue) || noDialogue.length !== empty.size || new Set(noDialogue).size !== empty.size
      || noDialogue.some(id => !empty.has(id))) throw Error()
    for (const report of data.reports) {
      const scene = scenes.get(report.scene_id)
      if (!scene || seen.has(report.scene_id)) throw Error()
      validateQualityReport(report, { runId: connection.run, artifactId: candidate.screenplay.id, sceneId: report.scene_id,
        lines: (scene.blocks ?? []).filter(b => b.block_type === 'DIALOGUE').map(b => ({ line_id: b.line_id!, text: b.text! })) })
      seen.add(report.scene_id)
    }
    for (const id of data.unassessed_scene_ids) {
      if (!scenes.has(id) || seen.has(id) || empty.has(id)) throw Error()
      seen.add(id)
    }
    for (const id of noDialogue) seen.add(id)
    if (seen.size !== scenes.size || data.status !== (empty.size === scenes.size ? 'NOT_APPLICABLE'
      : data.reports.length === scenes.size - empty.size ? 'ASSESSED'
      : data.reports.length ? 'PARTIALLY_ASSESSED' : 'NOT_ASSESSED')) throw Error()
    if (data.review_findings !== undefined) {
      if (!Array.isArray(data.review_findings) || data.review_findings.length !== data.reports.length) throw Error()
      const reviewed = new Set<string>()
      for (const row of data.review_findings) {
        const report = data.reports.find(r => r.scene_id === row.scene_id)
        if (!report || reviewed.has(row.scene_id) || row.input_sha256 !== report.input_sha256 || !Array.isArray(row.findings)) throw Error()
        reviewed.add(row.scene_id)
        const unique = new Set<string>()
        for (const finding of row.findings) {
          if (!hash(finding.report_sha256) || !text(finding.reviewer) || !['AGENT', 'HUMAN'].includes(finding.reviewer_kind)
            || !['constraint', 'dimension'].includes(finding.target_kind) || !['BLOCK', 'REVIEW'].includes(finding.severity)
            || !['CONCLUSION_REASON_CONFLICT', 'MEANING_CHANGE_RISK', 'SCORE_BASIS_UNCLEAR'].includes(finding.code)
            || !text(finding.report_quote) || !text(finding.explanation)) throw Error()
          const item = (finding.target_kind === 'constraint' ? report.assessment.constraints : report.assessment.dimensions)[finding.target]
          const identity = JSON.stringify(finding)
          if (!item || !item.reason.includes(finding.report_quote) || unique.has(identity)) throw Error()
          unique.add(identity)
        }
      }
    }
    return data
  } catch { throw new Error('评分报告与当前候选不一致或内容无效，请重新读取；未展示该报告。') }
}

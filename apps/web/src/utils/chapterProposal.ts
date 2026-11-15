import type { ChapterConnection, ChapterState } from '@/services/chapterExperimentService'
import { readCandidate } from './chapterCandidate'
import { validateQualityReport, type ChapterQualityReport } from './chapterQuality'

interface Line { line_id: string; speaker_id: string; text: string }
export interface ChapterProposal {
  project_id: string; run_id: string; source_sha256: string; revision: number; candidate_sha256: string
  status: 'NO_PROPOSAL' | 'NO_CHANGE' | 'PROPOSED'; model_calls: 0; applied: false
  automatic_publication_allowed: false; proposed_text_assessment: 'NOT_PROVIDED' | 'ASSESSED_MODEL_OPINION'
  assessment: null | { binding: { project_id: string; run_id: string; source_sha256: string; revision: number; candidate_sha256: string }
    proposal_sha256: string; protocol: 'SEPARATE_CALLS_ORIGINAL_THEN_PROPOSED_V1'; evaluator_independence: 'NOT_ESTABLISHED'
    original_report: ChapterQualityReport; proposed_report: ChapterQualityReport }
  proposal: null | { run_id: string; artifact_id: string; scene_id: string; status: string
    prompt_version: string; proposal_sha256: string; original_lines: Line[]; proposed_lines: Line[]
    edits: { line_id: string; before: string; after: string; reason: string }[]
    applied: false; canonical_artifact: false; requires_human_review: true
    automatic_publication_allowed: false; semantic_fidelity: 'NOT_CERTIFIED' }
}
const hash = (value: unknown) => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value)

export function validateChapterProposal(raw: unknown, state: ChapterState, connection: ChapterConnection): ChapterProposal {
  try {
    const data = raw as ChapterProposal, candidate = readCandidate(state)
    if (data.project_id !== connection.project || data.run_id !== connection.run || data.source_sha256 !== connection.source
      || state.snapshot.project_id !== connection.project || state.snapshot.run_id !== connection.run
      || state.snapshot.source_sha256 !== connection.source || data.revision !== state.revision
      || data.model_calls !== 0 || data.applied !== false || data.automatic_publication_allowed !== false
      || !hash(data.candidate_sha256)
      || !['NOT_PROVIDED', 'ASSESSED_MODEL_OPINION'].includes(data.proposed_text_assessment)) throw Error()
    if (data.proposed_text_assessment === 'NOT_PROVIDED' && data.assessment !== null) throw Error()
    const p = data.proposal
    if (data.status === 'NO_PROPOSAL') {
      if (p !== null || data.proposed_text_assessment !== 'NOT_PROVIDED') throw Error()
      return data
    }
    if (!p || !['PROPOSED', 'NO_CHANGE'].includes(data.status) || p.status !== data.status
      || p.run_id !== connection.run || p.artifact_id !== candidate.screenplay.id
      || !['dialogue-pause-proposal-0.1', 'dialogue-wording-proposal-0.2'].includes(p.prompt_version)
      || p.applied !== false || p.canonical_artifact !== false || p.automatic_publication_allowed !== false
      || p.requires_human_review !== true || p.semantic_fidelity !== 'NOT_CERTIFIED'
      || !hash(p.proposal_sha256)
      || !Array.isArray(p.edits) || p.edits.length !== (data.status === 'PROPOSED' ? 1 : 0)) throw Error()
    const scene = candidate.screenplay.scenes?.find(s => s.source_scene_id === p.scene_id)
    const lines = scene?.blocks?.filter(b => b.block_type === 'DIALOGUE')
    if (!lines || !Array.isArray(p.original_lines) || !Array.isArray(p.proposed_lines)
      || lines.length !== p.original_lines.length || lines.length !== p.proposed_lines.length) throw Error()
    const edit = p.edits[0]
    if (edit && (!lines.some(line => line.line_id === edit.line_id) || typeof edit.reason !== 'string'
      || !edit.reason.trim() || typeof edit.after !== 'string' || !edit.after.trim() || edit.before === edit.after)) throw Error()
    lines.forEach((line, index) => {
      const original = p.original_lines[index], proposed = p.proposed_lines[index]
      if (original.line_id !== line.line_id || original.speaker_id !== line.speaker_id || original.text !== line.text
        || proposed.line_id !== line.line_id || proposed.speaker_id !== line.speaker_id) throw Error()
      if (edit?.line_id === line.line_id) {
        if (edit.before !== line.text || proposed.text !== edit.after) throw Error()
      } else if (proposed.text !== line.text) throw Error()
    })
    if (data.proposed_text_assessment === 'ASSESSED_MODEL_OPINION') {
      const pair = data.assessment
      if (data.status !== 'PROPOSED' || !pair || pair.proposal_sha256 !== p.proposal_sha256
        || pair.protocol !== 'SEPARATE_CALLS_ORIGINAL_THEN_PROPOSED_V1' || pair.evaluator_independence !== 'NOT_ESTABLISHED'
        || pair.binding.project_id !== data.project_id || pair.binding.run_id !== data.run_id
        || pair.binding.source_sha256 !== data.source_sha256 || pair.binding.revision !== data.revision
        || pair.binding.candidate_sha256 !== data.candidate_sha256
        || pair.original_report.input_sha256 === pair.proposed_report.input_sha256
        || pair.original_report.prompt_version !== pair.proposed_report.prompt_version
        || pair.original_report.rubric_version !== pair.proposed_report.rubric_version
        || pair.original_report.rubric_sha256 !== pair.proposed_report.rubric_sha256) throw Error()
      for (const [report, texts] of [[pair.original_report, p.original_lines], [pair.proposed_report, p.proposed_lines]] as const) {
        validateQualityReport(report, { runId: connection.run, artifactId: p.artifact_id, sceneId: p.scene_id, lines: texts })
      }
    }
    return data
  } catch { throw new Error('提案与当前候选不一致或内容无效，未展示。请重新读取。') }
}

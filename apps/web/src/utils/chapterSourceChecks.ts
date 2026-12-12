/** Source checks are lexical warnings and explicit dispositions, not semantic approval. */
export const CURRENT_SOURCE_CHECK_VERSION = 'structure-source-checks@v0.4'
const readableVersions = ['structure-source-checks@v0.1', 'structure-source-checks@v0.2', 'structure-source-checks@v0.3', CURRENT_SOURCE_CHECK_VERSION]
export interface SourceRiskCitation { span_id: string; start: number; end: number; quote: string }
export interface ChapterSourceChecks {
  from_unit_index: number
  current: null | {
    context_sha256: string; reviewed: boolean; remaining_risk_ids: string[]
    report: {
      version: string; report_sha256: string; status: string
      semantic_fidelity_certified: false; automatic_publication_allowed: false
      risks: { id: string; code: string; scene_index: number; detail: string
        semantic_error_certified: false; citations: SourceRiskCitation[] }[]
    }
  }
}
const hash = (v: unknown) => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v)
const text = (v: unknown) => typeof v === 'string' && !!v.trim()

export interface SourceRiskDraft {
  action: '' | 'KEEP_WITH_SOURCE' | 'NEEDS_CORRECTION'
  reason: string; citationKeys: string[]; confirmed: boolean
}
type ReviewContext = NonNullable<ChapterSourceChecks['current']>
type ReviewSource = { id: string; normalized_text?: string }
export const citationKey = (c: SourceRiskCitation) => JSON.stringify([c.span_id, c.start, c.end, c.quote])

/** Only offer excerpts checked against normalized source, never trust a report label alone. */
export function sourceRiskEvidence(risk: ReviewContext['report']['risks'][number], sources: ReviewSource[]) {
  const result = new Map<string, SourceRiskCitation>()
  for (const cite of risk.citations) {
    const matches = sources.filter(s => s.id === cite.span_id)
    if (matches.length !== 1 || typeof matches[0].normalized_text !== 'string') continue
    const chars = Array.from(matches[0].normalized_text)
    if (cite.start < 0 || cite.end > chars.length || chars.slice(cite.start, cite.end).join('') !== cite.quote) continue
    for (const option of [cite, { span_id: cite.span_id, start: 0, end: chars.length, quote: chars.join('') }]) {
      if (Array.from(option.quote).length >= 4) result.set(citationKey(option), option)
    }
  }
  return [...result.values()]
}

/** Basic form cannot silently replace conditional narrative reviews. Use the advanced packet for those. */
export function buildSourceReview(context: ReviewContext, sources: ReviewSource[], drafts: Record<string, SourceRiskDraft>) {
  if (context.report.risks.some(r => r.code === 'SCENE_DAY_TRANSITION_REVIEW')) {
    throw new Error('跨日风险需先纠正分场或使用高级复核明确叙事分层条件，不能用普通保留确认代替。')
  }
  const decisions = context.report.risks.map(r => {
    const draft = drafts[r.id]
    if (!draft || draft.action !== 'KEEP_WITH_SOURCE' || !draft.confirmed) {
      throw new Error('每项风险都需要明确决定与人工确认；需要纠错的项目不能提交保留。')
    }
    const options = sourceRiskEvidence(r, sources)
    const citations = draft.citationKeys.map(key => options.find(c => citationKey(c) === key))
    if (!citations.length || citations.some(c => !c) || new Set(draft.citationKeys).size !== citations.length) {
      throw new Error('请选择当前风险的有效原文引证；不能使用过期或无法核对的摘录。')
    }
    return { risk_id: r.id, action: 'KEEP_WITH_SOURCE', reviewer: 'HUMAN', reason: draft.reason.trim(), citations }
  })
  return parseSourceReview(JSON.stringify({ context_sha256: context.context_sha256, decisions }), context)
}

export function validateSourceChecks(value: ChapterSourceChecks | undefined, acceptedUnits: number) {
  if (value === undefined) return
  const fail = () => { throw new Error('原文风险检查状态无法验证，请重新读取；禁止推进。') }
  if (!value || !Number.isInteger(value.from_unit_index) || value.from_unit_index < 0
    || value.from_unit_index > acceptedUnits) return fail()
  const current = value.current
  if (current === null) return
  if (!current || !hash(current.context_sha256) || typeof current.reviewed !== 'boolean'
    || !Array.isArray(current.remaining_risk_ids) || !current.remaining_risk_ids.every(hash)) return fail()
  const report = current.report
  if (!report || !readableVersions.includes(report.version)
    || !hash(report.report_sha256) || report.semantic_fidelity_certified !== false
    || report.automatic_publication_allowed !== false || !Array.isArray(report.risks)
    || !report.risks.every(r => r && hash(r.id) && text(r.code) && text(r.detail)
      && Number.isInteger(r.scene_index) && r.scene_index >= 0 && r.semantic_error_certified === false
      && Array.isArray(r.citations) && r.citations.length > 0 && r.citations.every(c => c && text(c.span_id)
        && typeof c.quote === 'string' && c.quote.length > 0 && Number.isInteger(c.start) && c.start >= 0
        && Number.isInteger(c.end) && c.end > c.start && Array.from(c.quote).length === c.end - c.start))) return fail()
  const ids = report.risks.map(r => r.id)
  if (new Set(ids).size !== ids.length || report.status !== (ids.length ? 'REVIEW_REQUIRED' : 'NO_CONFIGURED_RISKS_DETECTED')
    || JSON.stringify(current.remaining_risk_ids) !== JSON.stringify(current.reviewed ? [] : ids)) return fail()
}

/** Preliminary form validation only; server revalidates source, version and all decisions. */
export function parseSourceReview(raw: string, context: NonNullable<ChapterSourceChecks['current']>) {
  const packet = JSON.parse(raw)
  if (context.reviewed || context.report.version !== CURRENT_SOURCE_CHECK_VERSION
    || !packet || packet.context_sha256 !== context.context_sha256 || !Array.isArray(packet.decisions)) {
    throw new Error('复核上下文不匹配或已处理，请重新读取。')
  }
  const ids = packet.decisions.map((d: { risk_id?: unknown } | null) => d?.risk_id)
  if (new Set(ids).size !== ids.length || ids.length !== context.report.risks.length
    || context.report.risks.some(r => !ids.includes(r.id))) throw new Error('必须逐项处理全部风险，不能缺项或重复。')
  for (const d of packet.decisions) {
    if (d.action !== 'KEEP_WITH_SOURCE' || d.reviewer !== 'HUMAN'
      || typeof d.reason !== 'string' || Array.from(d.reason.trim()).length < 8 || Array.from(d.reason).length > 2000
      || !Array.isArray(d.citations) || !d.citations.length) {
      throw new Error('请填写人工复核理由（8—2000 字）与原文引证；不能自动确认风险。')
    }
  }
  return packet
}

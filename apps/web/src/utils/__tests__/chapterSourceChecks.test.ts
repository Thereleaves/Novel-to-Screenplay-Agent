import { describe, expect, it } from 'vitest'
import { buildSourceReview, citationKey, parseSourceReview, sourceRiskEvidence, validateSourceChecks,
  type SourceRiskDraft } from '../chapterSourceChecks'
import { checks, packet } from './chapterSourceFixtures'

it('accepts historical absence, enabled empty boundary and current/legacy readback', () => {
  validateSourceChecks(undefined, 0)
  validateSourceChecks({ from_unit_index: 0, current: null }, 0)
  const value = checks()
  validateSourceChecks(value, 0)
  for (const version of ['structure-source-checks@v0.1', 'structure-source-checks@v0.2', 'structure-source-checks@v0.3']) {
    value.current!.report.version = version
    validateSourceChecks(value, 0)
    expect(() => parseSourceReview(JSON.stringify(packet()), value.current!)).toThrow('上下文')
  }
})

it('validates Unicode codepoint offsets rather than UTF-16 length', () => {
  const value = checks()
  value.current!.report.risks[0].citations[0] = { span_id: 'src:book:0:0', start: 0, end: 4, quote: '𠮷野来了' }
  validateSourceChecks(value, 0)
})

describe('rejects malformed source check readback', () => {
  it.each(['future_unit', 'current', 'hash', 'version', 'certification', 'publication', 'risks',
    'duplicate', 'offset', 'remaining', 'reviewed', 'status'])('%s', mutation => {
    const value = checks(), current = value.current!, report = current.report
    if (mutation === 'future_unit') value.from_unit_index = 1
    if (mutation === 'current') Object.assign(value, { current: undefined })
    if (mutation === 'hash') current.context_sha256 = 'bad'
    if (mutation === 'version') report.version = 'future'
    if (mutation === 'certification') Object.assign(report, { semantic_fidelity_certified: true })
    if (mutation === 'publication') Object.assign(report, { automatic_publication_allowed: true })
    if (mutation === 'risks') Object.assign(report, { risks: null })
    if (mutation === 'duplicate') report.risks.push(report.risks[0])
    if (mutation === 'offset') report.risks[0].citations[0].end = 100
    if (mutation === 'remaining') current.remaining_risk_ids = []
    if (mutation === 'reviewed') current.reviewed = true
    if (mutation === 'status') report.status = 'NO_CONFIGURED_RISKS_DETECTED'
    expect(() => validateSourceChecks(value, 0)).toThrow('原文风险')
  })
})

it('requires explicit, complete reasons and preserves optional narrative conditions', () => {
  const value = packet()
  Object.assign(value.decisions[0], { required_narrative_review: { explicit: 'kept for backend validation' } })
  expect(parseSourceReview(JSON.stringify(value), checks().current!)).toEqual(value)
  value.decisions[0].reason = ''
  expect(() => parseSourceReview(JSON.stringify(value), checks().current!)).toThrow('复核理由')
})

it.each(['duplicate', 'missing', 'context', 'reviewer', 'reviewed'])('rejects invalid form: %s', mutation => {
  const value = packet(), current = checks().current!
  if (mutation === 'duplicate') value.decisions.push(value.decisions[0])
  if (mutation === 'missing') value.decisions = []
  if (mutation === 'context') value.context_sha256 = 'd'.repeat(64)
  if (mutation === 'reviewer') value.decisions[0].reviewer = 'AGENT'
  if (mutation === 'reviewed') current.reviewed = true
  expect(() => parseSourceReview(JSON.stringify(value), current)).toThrow()
})

const sources = [{ id: 'src:book:0:0', normalized_text: '苏晚来到书房。' }]
function draft(): Record<string, SourceRiskDraft> {
  return { ['b'.repeat(64)]: { action: 'KEEP_WITH_SOURCE', reason: packet().decisions[0].reason,
    citationKeys: [citationKey(checks().current!.report.risks[0].citations[0])], confirmed: true } }
}

it('builds explicit form packet without rewriting source or decisions', () => {
  expect(buildSourceReview(checks().current!, sources, draft())).toEqual(packet())
})

it.each(['empty', 'correction', 'unconfirmed', 'no_evidence', 'duplicate', 'stale_evidence', 'short_reason', 'long_reason', 'astral_reason'])('blocks unsafe form submission: %s', mutation => {
  const drafts = draft(), item = drafts['b'.repeat(64)]
  if (mutation === 'empty') item.action = ''
  if (mutation === 'correction') item.action = 'NEEDS_CORRECTION'
  if (mutation === 'unconfirmed') item.confirmed = false
  if (mutation === 'no_evidence') item.citationKeys = []
  if (mutation === 'duplicate') item.citationKeys.push(item.citationKeys[0])
  if (mutation === 'stale_evidence') item.citationKeys = ['stale']
  if (mutation === 'short_reason') item.reason = '太短'
  if (mutation === 'long_reason') item.reason = '理'.repeat(2001)
  if (mutation === 'astral_reason') item.reason = '𠮷'.repeat(4) // Four codepoints, not eight characters.
  expect(() => buildSourceReview(checks().current!, sources, drafts)).toThrow()
})

it('does not approve day transitions using a plain reason or replace conditional narrative requirements', () => {
  const current = checks().current!
  current.report.risks[0].code = 'SCENE_DAY_TRANSITION_REVIEW'
  expect(() => buildSourceReview(current, sources, draft())).toThrow('叙事分层')
})

it('requires matching normalized text and rejects missing, duplicated or modified source', () => {
  const risk = checks().current!.report.risks[0]
  expect(sourceRiskEvidence(risk, sources)).toEqual(risk.citations)
  expect(sourceRiskEvidence(risk, [])).toEqual([])
  expect(sourceRiskEvidence(risk, [{ id: sources[0].id }])).toEqual([])
  expect(sourceRiskEvidence(risk, [...sources, ...sources])).toEqual([])
  expect(sourceRiskEvidence(risk, [{ ...sources[0], normalized_text: '原文已经改变。' }])).toEqual([])
  expect(() => buildSourceReview(checks().current!, [], draft())).toThrow('引证')
})

it('offers a full paragraph when a valid risk excerpt is too short; handles non-BMP offsets', () => {
  const risk = checks().current!.report.risks[0]
  risk.citations = [{ span_id: sources[0].id, start: 0, end: 2, quote: '𠮷野' }]
  const options = sourceRiskEvidence(risk, [{ id: sources[0].id, normalized_text: '𠮷野来到书房。' }])
  expect(options).toEqual([{ span_id: sources[0].id, start: 0, end: 7, quote: '𠮷野来到书房。' }])
})

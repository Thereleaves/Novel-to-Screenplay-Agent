import { useEffect, useRef, useState } from 'react'
import { readProposalReview, submitProposalDecision, type ChapterConnection, type ChapterState } from '@/services/chapterExperimentService'
import type { ChapterProposal } from '@/utils/chapterProposal'
import { reviewedState, validateReviewContext, type ReviewContext, type DecisionReceipt } from '@/utils/proposalDecision'
import ChapterCandidateView from './ChapterCandidateView'

/** Explicit operator action only. No automatic submission, retries or publication. */
export default function ChapterProposalDecision({ state, connection, proposal }: {
  state: ChapterState; connection: ChapterConnection; proposal: ChapterProposal
}) {
  const [context, setContext] = useState<ReviewContext | null>(null)
  const [receipt, setReceipt] = useState<DecisionReceipt | null>(null)
  const [candidate, setCandidate] = useState<ChapterState | null>(null)
  const [reviewer, setReviewer] = useState(''), [reason, setReason] = useState('')
  const [checks, setChecks] = useState<Record<string, boolean>>({})
  const [resolutions, setResolutions] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState(false), [error, setError] = useState('')
  const request = useRef<AbortController | null>(null)
  const key = JSON.stringify([connection.project, connection.run, connection.source, connection.native])
  useEffect(() => {
    setContext(null); setReceipt(null); setCandidate(null); setChecks({}); setResolutions({})
    setReviewer(''); setReason(''); setError(''); setBusy(false)
    return () => { request.current?.abort(); request.current = null }
  }, [state, proposal, key, connection.token])
  function showReceipt(raw: DecisionReceipt, c: ReviewContext) {
    const next = reviewedState(raw, c, proposal, state)
    setReceipt(raw); setCandidate(next)
  }
  async function load() {
    if (request.current) return
    const controller = new AbortController(); request.current = controller
    setBusy(true); setError(''); setContext(null); setReceipt(null); setCandidate(null); setChecks({}); setResolutions({})
    try {
      const c = validateReviewContext(await readProposalReview(connection, controller.signal), proposal)
      if (!controller.signal.aborted) { if (c.existing) showReceipt(c.existing, c); setContext(c) }
    } catch (e) { if (!controller.signal.aborted) setError(e instanceof Error ? e.message : '复核读取失败') }
    finally { if (request.current === controller) { request.current = null; setBusy(false) } }
  }
  async function decide(decision: 'CONFIRM' | 'REJECT') {
    if (!context || request.current || receipt) return
    const controller = new AbortController(); request.current = controller; setBusy(true); setError('')
    try {
      const raw = await submitProposalDecision(connection, { request_id: crypto.randomUUID(), source_sha256: connection.source,
        expected_revision: state.revision, context_sha256: context.context_sha256, decision, reviewer, reason,
        checks: decision === 'CONFIRM' ? checks : {}, resolutions: decision === 'CONFIRM' ? resolutions : {} }, controller.signal)
      if (!controller.signal.aborted) showReceipt(raw as DecisionReceipt, context)
    } catch (e) {
      if (!controller.signal.aborted) { setError(`${e instanceof Error ? e.message : '提交未确认'} 请读取复核记录确认是否已保存；不会自动重试。`); setContext(null) }
    } finally { if (request.current === controller) { request.current = null; setBusy(false) } }
  }
  const complete = context && context.checklist.every(i => checks[i.key] === true)
    && context.risks.filter(r => r.severity === 'REVIEW').every(r => resolutions[r.id]?.trim())
  return <section aria-label="人工提案决定">
    <h4>人工确认或拒绝（独立实验候选）</h4>
    <p>只有实际阅读原文与提案的人才能确认。确认不覆盖原稿、不发布；提交者身份仅自述，系统不认证语义正确性。</p>
    <button disabled={busy} onClick={() => { void load() }}>读取复核记录</button>
    {error && <p role="alert">{error}</p>}
    {context && !receipt && <fieldset disabled={busy}>
      <legend>待人工决定</legend>
      {context.state === 'BLOCKED' && <p role="alert">存在阻挡，不能确认；请拒绝或修订提案后重新评审。</p>}
      <label>复核者姓名<input value={reviewer} maxLength={200} onChange={e => setReviewer(e.target.value)} /></label>
      <label>决定说明<textarea value={reason} maxLength={4000} onChange={e => setReason(e.target.value)} /></label>
      {context.checklist.map(i => <label key={i.key} style={{ display: 'block' }}>
        <input type="checkbox" checked={checks[i.key] === true} onChange={e => setChecks({ ...checks, [i.key]: e.target.checked })} />{i.label}
      </label>)}
      {context.risks.map(r => <article key={r.id}><p>{r.side} · {r.code} · {r.target} · {r.severity}</p>
        {r.severity === 'REVIEW' && <label>该项复核依据<textarea value={resolutions[r.id] ?? ''} maxLength={4000}
          onChange={e => setResolutions({ ...resolutions, [r.id]: e.target.value })} /></label>}
      </article>)}
      <button disabled={!reviewer.trim() || !reason.trim()} onClick={() => { void decide('REJECT') }}>拒绝提案，保留原稿</button>
      <button disabled={context.state === 'BLOCKED' || !complete || !reviewer.trim() || !reason.trim()}
        onClick={() => { void decide('CONFIRM') }}>确认并生成独立候选版本</button>
    </fieldset>}
    {receipt && <p role="status">{receipt.decision === 'REJECT' ? '已拒绝提案；没有生成新候选。' : '已保存独立候选版本；原稿未覆盖，未正式发布。'} 记录：{receipt.decision_id}</p>}
    {candidate && <ChapterCandidateView state={candidate} />}
  </section>
}

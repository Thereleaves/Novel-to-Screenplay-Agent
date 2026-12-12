import { useState } from 'react'
import type { ChapterState } from '@/services/chapterExperimentService'

/** Explicit existing-identity decision only; server revalidates evidence and revision. */
export default function ChapterEntityIdentityReview({ state, disabled, submit }: {
  state: ChapterState; disabled: boolean; submit: (args: Record<string, unknown>) => void
}) {
  const [target, setTarget] = useState('')
  const [spanId, setSpanId] = useState('')
  const [quote, setQuote] = useState('')
  const [reason, setReason] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const snapshot = state.snapshot, core = snapshot.candidate?.structure_core
  const issues = core?.unresolved ?? []
  const issue = issues.length === 1 && issues[0].kind === 'ENTITY_UNSURE' ? issues[0] : null
  const characters = core?.structure?.characters ?? []
  const owners = issue ? characters.filter(c => c.canonical_name === issue.mention
    || (Array.isArray(c.aliases) && c.aliases.includes(issue.mention))) : []
  const known = snapshot.accepted_structure.characters
  const selected = known.find(c => c.id === target)
  const review = snapshot.candidate?.structure_review_snapshot as { source_spans?: { id: string }[] } | null
  const currentIds = Array.isArray(review?.source_spans)
    ? review.source_spans.filter(s => s && typeof s.id === 'string').map(s => s.id) : []
  const allowed = new Set([...currentIds, ...(snapshot.accepted_structure.scenes ?? []).flatMap(s => s.source_span_ids)])
  const sources = (state.source_spans ?? []).filter(s => allowed.has(s.id))
  const source = sources.find(s => s.id === spanId)
  const text = source?.normalized_text ?? source?.original_text ?? ''
  const reviewId = `structure-issue:${snapshot.project_id}:0`
  const noOtherPending = core?.pending_review_ids.every(id => id === reviewId)
  const ready = !!issue && owners.length === 1 && !!selected && noOtherPending && confirmed
    && !!reason.trim() && !!quote.trim() && text.includes(quote)
    && quote.includes(issue.mention) && quote.includes(selected.canonical_name)
  if (!issues.some(i => i.kind === 'ENTITY_UNSURE')) return null
  const evidence = issue?.span_ids?.map(id => ({ span_id: id, quote: sources.find(s => s.id === id)?.normalized_text })) ?? []
  const canCreate = issue && owners.length === 1 && owners[0].canonical_name === issue.mention
    && issue.candidates?.length === 0 && evidence.length > 0 && evidence.length <= 8
    && evidence.every(c => !!c.quote && currentIds.includes(c.span_id))
    && evidence.some(c => c.quote?.includes(issue.mention))
    && core?.pending_review_ids.every(id => id === reviewId || id === owners[0].id)
  if (canCreate && (!noOtherPending || !known.length || target === '__NEW__')) return <fieldset disabled={disabled}>
    <legend>独立人物复核 · {issue.mention}</legend>
    <p>{issue.reason}</p>
    {evidence.map(c => <p key={c.span_id}>{c.span_id} · {c.quote}</p>)}
    <label>独立人物理由<textarea value={reason} maxLength={1000} onChange={e => { setReason(e.target.value); setConfirmed(false) }} /></label>
    <label><input type="checkbox" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} />
      我已核对原段，确认该人物单独建档及其低置信度身份，后续不合并</label>
    <button disabled={!confirmed || Array.from(reason.trim()).length < 8} onClick={() => submit({ decision: {
      review_id: reviewId, local_character_id: owners[0].id, target_character_id: null, citations: evidence, reason,
    } })}>确认独立人物</button>
    {noOtherPending && known.length > 0 && <button onClick={() => { setTarget(''); setReason(''); setConfirmed(false) }}>返回复用选择</button>}
  </fieldset>
  if (!issue || owners.length !== 1 || !noOtherPending || !known.length) return <p>
    人物身份仍被阻挡：当前入口仅支持一个最终身份疑问、唯一局部人物及已有目标人物；请先处理其他结构复核，不自动合并。</p>
  return <section aria-label="跨章人物身份复核">
    <h3>跨章人物身份复核</h3>
    <p>当前称呼：{issue.mention}；局部人物：{owners[0].canonical_name} ({owners[0].id})。</p>
    <p>复用时须选择已接受人物；引用逐字匹配只证明出处，不能证明同一身份。需操作者核对身份关系。
      本操作不调用模型；保存后仍须显式继续台词归属并接受人物映射。</p>
    <label>身份复核目标<select disabled={disabled} value={target} onChange={e => {
      setTarget(e.target.value); setConfirmed(false)
    }}><option value="">请选择，不按同名自动匹配</option>{canCreate && <option value="__NEW__">独立新建（需原段复核）</option>}{known.map(c =>
      <option key={c.id} value={c.id}>{c.canonical_name} ({c.id})</option>)}</select></label>
    <label>身份引用段落<select disabled={disabled} value={spanId} onChange={e => {
      setSpanId(e.target.value); setQuote(''); setConfirmed(false)
    }}><option value="">请选择当前或已接受原文</option>{sources.map(s =>
      <option key={s.id} value={s.id}>{s.id}</option>)}</select></label>
    {source && <p style={{ whiteSpace: 'pre-wrap' }}>{text}</p>}
    <label>身份逐字证据<textarea disabled={disabled} maxLength={2000} value={quote}
      onChange={e => { setQuote(e.target.value); setConfirmed(false) }} /></label>
    <p>证据须同时包含当前称呼和目标正式姓名。暂不支持多个段落共同证明，无法满足时保留阻挡。</p>
    <label>身份判断理由<textarea disabled={disabled} maxLength={1000} value={reason}
      onChange={e => { setReason(e.target.value); setConfirmed(false) }} /></label>
    <label><input type="checkbox" disabled={disabled} checked={confirmed}
      onChange={e => setConfirmed(e.target.checked)} />我已核对原文，确认两种称呼属于同一人物</label>
    <button disabled={disabled || !ready} onClick={() => {
      if (!disabled && ready) submit({ decision: { review_id: reviewId,
        local_character_id: owners[0].id, target_character_id: target,
        citations: [{ span_id: spanId, quote }], reason } })
    }}>保存身份复核（不调用模型）</button>
  </section>
}

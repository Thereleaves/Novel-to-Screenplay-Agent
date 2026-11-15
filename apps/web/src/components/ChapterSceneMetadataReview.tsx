import { useState } from 'react'
import type { ChapterState } from '@/services/chapterExperimentService'

const times = { UNKNOWN: '未知', DAWN: '清晨', DAY: '白天', DUSK: '黄昏', NIGHT: '夜' }

/** Pre-accept decisions only. The parent remounts this form on every revision. */
export default function ChapterSceneMetadataReview({ state, disabled, submit }: {
  state: ChapterState; disabled: boolean; submit: (args: Record<string, unknown>) => void
}) {
  const [sceneId, setSceneId] = useState('')
  const [field, setField] = useState<'location' | 'time_of_day'>('time_of_day')
  const [value, setValue] = useState('')
  const [continuation, setContinuation] = useState(false)
  const [spanId, setSpanId] = useState('')
  const [quote, setQuote] = useState('')
  const [reason, setReason] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const scenes = state.snapshot.candidate?.story_structure?.scenes ?? []
  const scene = scenes.find(s => s.id === sceneId)
  const previous = state.snapshot.accepted_structure.scenes?.at(-1)
  const source = state.source_spans ?? []
  const firstSpan = source.find(s => s.id === scene?.source_span_ids[0])
  const lastSpan = source.find(s => s.id === previous?.source_span_ids.at(-1))
  const adjacent = scene === scenes[0] && !!previous && firstSpan?.chapter_index !== undefined
    && lastSpan?.paragraph_index !== undefined && firstSpan.document_id === lastSpan.document_id
    && firstSpan.chapter_index === lastSpan.chapter_index && firstSpan.paragraph_index === lastSpan.paragraph_index + 1
  const previousValue = previous?.[field]
  const canContinue = adjacent && !!previousValue && previousValue !== 'UNKNOWN'
    && (field !== 'time_of_day' || (!!scene?.location && scene.location === previous?.location))
  const ids = new Set([...(scene?.source_span_ids ?? []), ...(continuation && canContinue ? previous?.source_span_ids ?? [] : [])])
  const evidence = source.filter(s => ids.has(s.id))
  const selectedSource = evidence.find(s => s.id === spanId)
  const literal = !!quote.trim() && (selectedSource?.normalized_text ?? selectedSource?.original_text ?? '').includes(quote)
  const unknown = field === 'time_of_day' ? value === 'UNKNOWN' : !value.trim()
  const ready = !!scene && confirmed && !!reason.trim() && (field !== 'time_of_day' || !!value)
    && (unknown && !spanId && !quote ? true : literal)
    && (!continuation || (canContinue && value === previousValue && !!previous?.source_span_ids.includes(spanId)))
  function clearEvidence() { setContinuation(false); setSpanId(''); setQuote(''); setConfirmed(false) }

  if (!scenes.length) return null
  return <section aria-label="场景地点与时间复核">
    <h3>场景地点与时间复核</h3>
    <p>可保留未知，也可在接受本单元前明确修订。引用只证明文字来自原文，是否支持判断由复核人确认；
      不自动继承前场、不合并场景、不改台词或来源范围。本操作不调用模型。</p>
    <p>当前候选使用局部场景 ID，前段使用已接受的全局 ID；编号可能相同，请按处理单元与证据段区分。</p>
    {scenes.map(s => <p key={s.id}>{s.id}：{s.location ?? '地点未知'} · {times[s.time_of_day ?? 'UNKNOWN']}</p>)}
    <label>修订场景<select value={sceneId} disabled={disabled} onChange={e => {
      setSceneId(e.target.value); setValue(''); clearEvidence()
    }}><option value="">请选择场景</option>{scenes.map(s => <option key={s.id} value={s.id}>{s.id}</option>)}</select></label>
    <label>修订字段<select value={field} disabled={disabled} onChange={e => {
      setField(e.target.value as typeof field); setValue(''); clearEvidence()
    }}><option value="time_of_day">时间</option><option value="location">地点</option></select></label>
    {field === 'time_of_day' ? <label>修订后的时间<select value={value} disabled={disabled}
      onChange={e => { setValue(e.target.value); setConfirmed(false) }}>
      <option value="">请选择，不自动推断</option>{Object.entries(times).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
    </select></label> : <label>修订后的地点（留空表示未知）<input value={value} maxLength={200} disabled={disabled}
      onChange={e => { setValue(e.target.value); setConfirmed(false) }} /></label>}
    <label><input type="checkbox" checked={continuation} disabled={disabled || !canContinue}
      onChange={e => { setContinuation(e.target.checked); setSpanId(''); setQuote(''); setConfirmed(false) }} />
      明确作为同章紧邻前段的续场（不是按地点自动继承）</label>
    {canContinue && <p>可复核的前段场景：{previous?.id}；该字段已接受值：{previousValue}。需明确选择相同值并引用前段原文。</p>}
    <label>复核证据段<select value={spanId} disabled={disabled} onChange={e => { setSpanId(e.target.value); setQuote(''); setConfirmed(false) }}>
      <option value="">未知可不引用；确定值必须引用</option>{evidence.map(s => <option key={s.id} value={s.id}>{s.id}</option>)}
    </select></label>
    {selectedSource && <p style={{ whiteSpace: 'pre-wrap' }}>{selectedSource.normalized_text ?? selectedSource.original_text}</p>}
    <label>逐字证据摘录<textarea value={quote} maxLength={2000} disabled={disabled}
      onChange={e => { setQuote(e.target.value); setConfirmed(false) }} /></label>
    <label>修订或保留未知的理由<textarea value={reason} maxLength={1000} disabled={disabled}
      onChange={e => { setReason(e.target.value); setConfirmed(false) }} /></label>
    <label><input type="checkbox" checked={confirmed} disabled={disabled} onChange={e => setConfirmed(e.target.checked)} />
      我已核对原文；若为续场，已检查中间没有时间或地点转换</label>
    <button disabled={disabled || !ready} onClick={() => submit({ decision: {
      scene_id: sceneId, field, value: field === 'location' && !value.trim() ? null : value,
      citations: spanId ? [{ span_id: spanId, quote }] : [], reason,
      continuation_scene_id: continuation ? previous?.id : null,
    } })}>保存场景信息复核（不调用模型）</button>
  </section>
}

import { useState } from 'react'
import type { ChapterAction, ChapterState } from '@/services/chapterExperimentService'

/** One source-bound edit per revision, except for the atomic final trait selection. */
export default function ChapterLocalReview({ state, disabled, submit }: {
  state: ChapterState; disabled: boolean
  submit: (action: ChapterAction, args: Record<string, unknown>) => void
}) {
  const [mode, setMode] = useState('')
  const [lineId, setLineId] = useState('')
  const [spanId, setSpanId] = useState('')
  const [speaker, setSpeaker] = useState('')
  const [quote, setQuote] = useState('')
  const [reason, setReason] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [reviewer, setReviewer] = useState('HUMAN')
  const [traits, setTraits] = useState<string[]>([])
  const [cast, setCast] = useState<string[]>([])
  const local = state.local_review, candidate = state.snapshot.candidate
  const story = candidate?.story_structure
  if (!local || !story || !candidate) return null
  if (local.profile_locked) return <p>人物标签已复核并锁定。请核对人物映射后接受本单元。</p>
  const line = story.dialogues.find(d => d.id === lineId)
  const isLine = ['NON_SPOKEN_REFERENCE', 'INNER_VOICE', 'punctuation'].includes(mode)
  const source = new Map(state.source_spans?.map(s => [s.id, s.normalized_text]))
  const ids = isLine ? line?.source_span_ids ?? [] : story.scenes?.flatMap(s => s.source_span_ids) ?? []
  const citations = ids.map(id => ({ span_id: id, quote: source.get(id) }))
  const selected = citations.find(c => c.span_id === spanId)
  const scene = story.scenes?.find(s => s.source_span_ids.includes(spanId))
  const text = selected?.quote ?? ''
  const offset = text.indexOf(quote)
  const unique = !!quote.trim() && offset >= 0 && text.lastIndexOf(quote) === offset
  const start = Array.from(text.slice(0, offset)).length
  const excerpt = { span_id: spanId, text: quote, start, end: start + Array.from(quote).length }
  const tags = story.characters.flatMap(c => (c.traits ?? []).map(t =>
    ({ id: JSON.stringify([c.id, t]), name: c.canonical_name, character_id: c.id, expected_trait: t })))
  const strip = (v: string) => v.replace(/\p{P}/gu, '')
  const readyLine = line && local.line_sha256[line.id] && citations.length && citations.every(c => c.quote)
    && (mode !== 'punctuation' || (unique && !citations.some(c => c.quote?.includes(line.text))
      && strip(line.text) === strip(quote)))
    && (mode !== 'INNER_VOICE' || citations.some(c => c.quote?.includes(line.text)))
  const ready = confirmed && Array.from(reason.trim()).length >= 8 && !!mode && (isLine ? readyLine :
    !!selected?.quote && !!scene && (mode === 'traits' ? !!traits.length :
      mode === 'cast' ? JSON.stringify(cast) !== JSON.stringify(scene.cast_ids) :
        unique && !!speaker && (speaker === 'INNER_VOICE' || speaker === 'NARRATOR' || scene.cast_ids?.includes(speaker))))
  function save() {
    if (!ready || disabled || !local) return
    const common = { reviewer, reason: reason.trim() }
    const decision_id = crypto.randomUUID()
    if (isLine && line) {
      const base = { ...common, decision_id, review_id: line.id, expected_line_sha256: local.line_sha256[line.id], citations }
      if (mode === 'punctuation') submit('review_dialogue_source_text', { decision: { ...base, ...excerpt, mode: 'RESTORE_SOURCE_PUNCTUATION' } })
      else submit('review_dialogue_form', { decision: { ...base, target_form: mode } })
    } else if (mode === 'traits') {
      submit('review_character_profiles', { review: { context_fingerprint: local.profile_sha256,
        decisions: tags.filter(t => traits.includes(t.id)).map(t => ({ ...common, character_id: t.character_id,
          expected_trait: t.expected_trait, action: 'REMOVE_FROM_GLOBAL_PROFILE', citations: [selected] })) } })
    } else if (mode === 'cast') {
      submit('review_scene_metadata', { decision: { ...common, scene_id: scene?.id, field: 'cast_ids',
        expected_cast_ids: scene?.cast_ids, value: cast, citations: [selected] } })
    } else {
      const character = speaker !== 'NARRATOR' && speaker !== 'INNER_VOICE'
      submit('review_missing_excerpt', { decision: { ...common, ...excerpt, decision_id, scene_id: scene?.id,
        speaker_type: character ? 'CHARACTER' : speaker, speaker_id: character ? speaker : null } })
    }
  }
  const pending = !!candidate.pending_review_ids.length
  return <fieldset disabled={disabled} onChange={e => {
    if ((e.target as HTMLInputElement).name !== 'confirm-local') setConfirmed(false)
  }}>
    <legend>原文对照与纠错（不调用模型）</legend>
    {story.scenes?.map(s => <p key={s.id}>{s.id} · {s.summary}</p>)}
    <label>修正内容<select aria-label="修正内容" value={mode} onChange={e => {
      setMode(e.target.value); setLineId(''); setSpanId(''); setReason(''); setQuote(''); setTraits([]); setSpeaker('')
    }}>
      <option value="">请选择需要改动的内容</option>
      <option value="NON_SPOKEN_REFERENCE">改为叙述或转引（非口播）</option>
      <option value="INNER_VOICE">标记为内心话（非现场对白）</option>
      <option value="punctuation">还原原文标点（保留待确认状态）</option>
      <option value="add">从原文补录漏掉的一句</option>
      <option value="cast" disabled={pending}>修正本场人物</option>
      <option value="traits" disabled={pending || !tags.length}>移除不适合作为全局设定的人物标签（最后一步）</option>
    </select></label>
    {mode && <>
      {isLine && <label>选择原记录<select aria-label="选择原记录" value={lineId} onChange={e => {
        setLineId(e.target.value); setSpanId(''); setQuote('')
      }}><option value="">请选择</option>{story.dialogues.map(d =>
        <option key={d.id} value={d.id}>{d.id} · {d.text}</option>)}</select></label>}
      {isLine && citations.map(c => <p key={c.span_id}>{c.span_id} · {c.quote}</p>)}
      {(!isLine || mode === 'punctuation') && <>
        <label>引证原段<select aria-label="引证原段" style={{ maxWidth: '100%' }} value={spanId} onChange={e => {
          const id = e.target.value
          setSpanId(id); setQuote(''); setSpeaker('')
          setCast(story.scenes?.find(s => s.source_span_ids.includes(id))?.cast_ids ?? [])
        }}><option value="">请选择支持判断的完整原段</option>{citations.map(c =>
          <option key={c.span_id} value={c.span_id}>{c.span_id} · {c.quote?.slice(0, 42)}</option>)}</select></label>
        <p>{text}</p>
      </>}
      {(mode === 'add' || mode === 'punctuation') && <>
        <label>逐字原句<textarea maxLength={2000} value={quote} onChange={e => setQuote(e.target.value)} /></label>
        <p>请从所选段落复制能唯一定位的原句。标点还原仅允许更改标点，补录不可与已有引文重叠。</p>
      </>}
      {mode === 'add' && <label>补录形式<select aria-label="补录形式" value={speaker} onChange={e => setSpeaker(e.target.value)}>
        <option value="">请选择</option><option value="NARRATOR">叙述或转引</option><option value="INNER_VOICE">内心话</option>
        {story.characters.filter(c => scene?.cast_ids?.includes(c.id)).map(c =>
          <option key={c.id} value={c.id}>{c.canonical_name}的对白</option>)}</select></label>}
      {mode === 'traits' && <>
        <p>一次勾选由所选原段支持移除的全部标签。保存后本单元仅可做人物映射，请先完成其他修正。</p>
        {tags.map(t => <label key={t.id}><input type="checkbox" checked={traits.includes(t.id)}
          onChange={e => setTraits(e.target.checked ? [...traits, t.id] : traits.filter(id => id !== t.id))} />
          {t.name} · {t.expected_trait}</label>)}
      </>}
      {mode === 'cast' && scene && story.characters.map(c => <label key={c.id}>
        <input type="checkbox" checked={cast.includes(c.id)} disabled={story.dialogues.some(d =>
          d.scene_id === scene.id && d.speaker_id === c.id)} onChange={e =>
          setCast(e.target.checked ? [...cast, c.id] : cast.filter(id => id !== c.id))} />{c.canonical_name}</label>)}
      <label>复核来源<select aria-label="复核来源" value={reviewer} onChange={e => setReviewer(e.target.value)}>
        <option value="HUMAN">人工</option><option value="AGENT">Agent 辅助复核</option></select></label>
      <label>修正理由（至少 8 字）<textarea maxLength={1000} value={reason} onChange={e => setReason(e.target.value)} /></label>
      <label><input type="checkbox" name="confirm-local" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} />
        已逐字核对原文及修正范围</label>
      <button disabled={!ready} onClick={save}>保存本次纠错</button>
    </>}
  </fieldset>
}

import { useState } from 'react'
import type { ChapterState } from '@/services/chapterExperimentService'

export default function ChapterMentionReview({ state, disabled, submit }: {
  state: ChapterState; disabled: boolean; submit: (args: Record<string, unknown>) => void
}) {
  const [name, setName] = useState('')
  const [target, setTarget] = useState('')
  const [reason, setReason] = useState('')
  const [refs, setRefs] = useState<string[]>([])
  const [removed, setRemoved] = useState(false)
  const [confirmed, setConfirmed] = useState(false)
  const core = state.snapshot.candidate?.structure_core
  const issues = core?.unresolved.filter(i => i.kind === 'ENTITY_UNSURE' && i.candidates?.length === 0) ?? []
  const people = core?.structure?.characters ?? []
  const owners = people.filter(c => c.canonical_name === name || c.aliases?.includes(name))
  const person = people.find(c => c.id === target)
  const ids = new Set(core?.structure?.scenes?.flatMap(s => s.source_span_ids))
  const earlier = new Set(state.snapshot.accepted_structure.scenes?.flatMap(s => s.source_span_ids))
  const sources = state.source_spans?.filter(s => s.normalized_text && (ids.has(s.id) || earlier.has(s.id))
    && (s.normalized_text.includes(name) || (ids.has(s.id) && person && s.normalized_text.includes(person.canonical_name)))) ?? []
  const selected = sources.filter(s => refs.includes(s.id))
  const ready = confirmed && person && Array.from(reason.trim()).length >= 8 && selected.length <= 12
    && selected.some(s => s.normalized_text?.includes(name))
    && selected.some(s => ids.has(s.id) && s.normalized_text?.includes(person.canonical_name))
  if (!issues.length || !people.length) return null
  return <fieldset disabled={disabled} onChange={e => {
    if ((e.target as HTMLInputElement).name !== 'confirm-mention') setConfirmed(false)
  }}><legend>逐项核对本单元的称呼</legend>
    <p>仅处理本单元称呼。仍需逐项确认低置信度记录，接受时另选跨章人物对应。</p>
    <label>待核对称呼<select aria-label="待核对称呼" value={name} onChange={e => {
      setName(e.target.value); setTarget(''); setRefs([]); setRemoved(false); setReason('')
    }}><option value="">请选择</option>{[...new Set(issues.map(i => i.mention))].map(n => <option key={n}>{n}</option>)}</select></label>
    {name && <>
      {issues.filter(i => i.mention === name).map((i, j) => <p key={j}>{i.reason} · {i.span_ids?.join('、')}</p>)}
      <label>本单元对应人物<select aria-label="本单元对应人物" value={target} onChange={e => { setTarget(e.target.value); setRefs([]) }}>
        <option value="">请选择</option>{(owners.length ? owners : people).map(c =>
          <option key={c.id} value={c.id}>{c.canonical_name}</option>)}</select></label>
      {owners.length === 1 ? <label><input type="checkbox" checked={removed} onChange={e => setRemoved(e.target.checked)} />
        本单元仅提及该称呼，从所有本单元出场名单移除该称呼，保留人物</label>
        : <p>该称呼没有单独档案。确认后将本单元所有同名出场记录关联至所选人物。</p>}
      {target && <details open><summary>选取称呼和人物的原文依据（最多 12 段）</summary>
        {sources.map(s => <label key={s.id} style={{ display: 'block' }}>
          <input type="checkbox" aria-label={'称呼引证 ' + s.id} checked={refs.includes(s.id)} onChange={e =>
            setRefs(e.target.checked ? [...refs, s.id] : refs.filter(id => id !== s.id))} />
          {s.id} · {s.normalized_text}</label>)}</details>}
      <label>称呼判断理由<textarea maxLength={1000} value={reason} onChange={e => setReason(e.target.value)} /></label>
      <label><input type="checkbox" name="confirm-mention" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} />
        已核对该称呼在本单元的全部用法及对应关系</label>
      <button disabled={!ready} onClick={() => submit({ mention_decision: {
        mention: name, local_character_id: target, source_ids: refs, reason, reference_only: removed,
      } })}>保存称呼核对</button>
    </>}
  </fieldset>
}

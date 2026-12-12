import { useState } from 'react'
import type { ChapterState } from '@/services/chapterExperimentService'
import { buildRestatement, restatementContext, sceneSources, type RestatementDraft } from '@/utils/chapterRestatement'

export default function ChapterStructureRestatement(props: {
  state: ChapterState; disabled: boolean; submit: (args: Record<string, unknown>) => void
}) {
  try {
    restatementContext(props.state)
  } catch (error) {
    return <p>单场结构纠错不可用：{(error as Error).message}</p>
  }
  return <RestatementForm {...props} />
}

function RestatementForm({ state, disabled, submit }: {
  state: ChapterState; disabled: boolean; submit: (args: Record<string, unknown>) => void
}) {
  const context = restatementContext(state)
  function initial(index: number): RestatementDraft {
    return { sceneIndex: index, summary: context.scenes[index].summary,
      location: context.scenes[index].location ?? '', reason: '', spanIds: [], confirmed: false, characters: {} }
  }
  const [draft, setDraft] = useState(() => initial(0))
  const [error, setError] = useState('')
  const scene = context.scenes[draft.sceneIndex]
  function edit(patch: Partial<RestatementDraft>) {
    setDraft(old => ({ ...old, ...patch, confirmed: false,
      characters: Object.fromEntries(Object.entries(patch.characters ?? old.characters)
        .map(([id, value]) => [id, { ...value, confirmed: false }])) }))
    setError('')
  }
  return <details>
    <summary>台词归属前：单场结构纠错</summary>
    <p>请在普通结构确认和来源风险确认之前操作。本入口不拆场、不并场、不增删人物、不改变原文范围。</p>
    <p>提交后：时间统一恢复为 UNKNOWN（未知），旧要点清空，并重新检查来源风险；不调用模型，不接受单元，不发布产物。</p>
    <fieldset disabled={disabled}>
      <label>重述场景<select value={draft.sceneIndex} onChange={e => { setDraft(initial(Number(e.target.value))); setError('') }}>
        {context.scenes.map((s, i) => <option key={i} value={i}>第 {i + 1} 场：{s.summary}</option>)}
      </select></label>
      <p>保留原文范围：{scene.start_span_id} — {scene.end_span_id}；原时间：{scene.time_of_day}；将清空 {scene.beats.length} 条旧要点。</p>
      <p>保留人物：{scene.cast_mentions.join('、') || '无'}</p>
      <label>修正后的场景概述<textarea value={draft.summary} onChange={e => edit({ summary: e.target.value })} /></label>
      <label>修正后的地点（未知留空）<input value={draft.location} onChange={e => edit({ location: e.target.value })} /></label>
      <label>结构修订理由<textarea value={draft.reason} onChange={e => edit({ reason: e.target.value })} /></label>
      <p>选择支持修订与原人物归属的原文段（须含本场首段，最多 8 段）。引证只证明来源，不自动证明语义正确。</p>
      {sceneSources(context, draft.sceneIndex).map((s, i) => <div key={s.id}>
        <label><input type="checkbox" checked={draft.spanIds.includes(s.id)}
          onChange={e => edit({ spanIds: e.target.checked ? [...draft.spanIds, s.id] : draft.spanIds.filter(id => id !== s.id) })} />结构引证 {i + 1}</label>
        <p>{s.id}：{s.normalized_text}</p>
      </div>)}
      {context.pending.map(c => <div key={c.id}>
        <p>低置信度人物：{c.canonical_name}。需在本次修订中单独确认身份，不等于确认所有场景出场。</p>
        <label>{c.canonical_name}身份确认理由<input value={draft.characters[c.id]?.reason ?? ''}
          onChange={e => edit({ characters: { ...draft.characters, [c.id]: { reason: e.target.value, confirmed: false } } })} /></label>
        <label><input type="checkbox" checked={draft.characters[c.id]?.confirmed ?? false} onChange={e => {
          setDraft(old => ({ ...old, confirmed: false, characters: { ...old.characters,
            [c.id]: { reason: old.characters[c.id]?.reason ?? '', confirmed: e.target.checked } } }))
          setError('')
        }} />我已核对{c.canonical_name}的身份引证</label>
      </div>)}
      <label><input type="checkbox" checked={draft.confirmed} onChange={e => { setDraft(old => ({ ...old, confirmed: e.target.checked })); setError('') }} />我确认原文范围和人物不变，并接受时间恢复未知、旧要点清空</label>
      <button onClick={() => {
        try { const decision = buildRestatement(state, draft); setError(''); submit({ decision }) }
        catch (err) { setError((err as Error).message) }
      }}>提交单场结构修订（不调用模型）</button>
      {error && <p role="alert">{error}</p>}
    </fieldset>
  </details>
}

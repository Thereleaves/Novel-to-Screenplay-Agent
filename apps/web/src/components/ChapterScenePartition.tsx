import { useState } from 'react'
import type { ChapterState } from '@/services/chapterExperimentService'
import { restatementContext } from '@/utils/chapterRestatement'
import { buildPartition, partitionContext, partitionGroups, type PartitionDraft, type PartitionPartDraft } from '@/utils/chapterPartition'

interface Props { state: ChapterState; disabled: boolean; submit: (args: Record<string, unknown>) => void }
const emptyPart = (): PartitionPartDraft => ({ summary: '', location: '', reason: '', spanIds: [], castIds: [] })
const initial = (sceneIndex = 0): PartitionDraft => ({ sceneIndex, cutBeforeIds: [], parts: [], reason: '', confirmed: false, characters: {} })

export default function ChapterScenePartition(props: Props) {
  try { restatementContext(props.state) }
  catch (error) { return <p>按段落拆场不可用：{(error as Error).message}</p> }
  return <PartitionForm {...props} />
}

function PartitionForm({ state, disabled, submit }: Props) {
  const [draft, setDraft] = useState(initial)
  const [error, setError] = useState('')
  const scenes = restatementContext(state).scenes
  let context: ReturnType<typeof partitionContext> | undefined
  let unavailable = ''
  try { context = partitionContext(state, draft.sceneIndex) }
  catch (err) { unavailable = (err as Error).message }
  const groups = context && draft.cutBeforeIds.length ? partitionGroups(state, draft.sceneIndex, draft.cutBeforeIds) : []
  function edit(patch: Partial<PartitionDraft>) {
    setDraft(old => ({ ...old, ...patch, confirmed: false,
      characters: Object.fromEntries(Object.entries(patch.characters ?? old.characters).map(([id, c]) => [id, { ...c, confirmed: false }])) }))
    setError('')
  }
  function editPart(index: number, patch: Partial<PartitionPartDraft>) {
    edit({ parts: draft.parts.map((p, i) => i === index ? { ...p, ...patch } : p) })
  }
  return <details>
    <summary>台词归属前：按段落拆场</summary>
    <p>在结构确认和来源复核之前操作。仅拆一个原场，不合并、不增删角色；原文逐段保留且不重排。切分点仅是人工建议，服务端会拒绝截断跨段引号。</p>
    <p>各新场时间恢复 UNKNOWN（未知），旧要点清空；需重新核对来源风险。引证不代表语义认证。低置信度人物确认成功后边界锁定，请一次填全本次拆分。</p>
    <fieldset disabled={disabled}>
      <label>待拆原场<select value={draft.sceneIndex} onChange={e => { setDraft(initial(Number(e.target.value))); setError('') }}>
        {scenes.map((s, i) => <option value={i} key={i}>第 {i + 1} 场：{s.summary}</option>)}
      </select></label>
      {unavailable && <p>{unavailable}</p>}
      {context && <>
        <p>在下列段落之前开始新场。修改切分点会清空各新场草稿、理由及确认，避免旧内容绑定到新范围。</p>
        {context.sources.map((s, i) => <div key={s.id}>
          {i > 0 && <label><input type="checkbox" checked={draft.cutBeforeIds.includes(s.id)} onChange={e => {
            const cuts = e.target.checked ? [...draft.cutBeforeIds, s.id] : draft.cutBeforeIds.filter(id => id !== s.id)
            if (cuts.length > 29) { setError('一次最多拆为 30 场。'); return }
            const parts = cuts.length ? partitionGroups(state, draft.sceneIndex, cuts).map(emptyPart) : []
            setDraft({ ...initial(draft.sceneIndex), cutBeforeIds: cuts, parts }); setError('')
          }} />在原段 {i + 1} 前拆场</label>}
          <p>原段 {i + 1} · {s.id}：{s.normalized_text}</p>
        </div>)}
        {groups.map((sources, index) => {
          const part = draft.parts[index]
          return <fieldset key={sources[0].id}>
            <legend>新场 {index + 1} · {sources.length} 个原段</legend>
            <p>完整范围：{sources[0].id} — {sources[sources.length - 1].id}</p>
            <label>新场 {index + 1} 概述<textarea value={part.summary} onChange={e => editPart(index, { summary: e.target.value })} /></label>
            <label>新场 {index + 1} 地点（未知留空）<input value={part.location} onChange={e => editPart(index, { location: e.target.value })} /></label>
            <label>新场 {index + 1} 分场依据<textarea value={part.reason} onChange={e => editPart(index, { reason: e.target.value })} /></label>
            <p>逐项选择本场引证（含首段，最多 8 段）与出场人物。全部不选人物表示本场无原角色出场，仍需最终确认。</p>
            {sources.map((s, i) => <label key={s.id}><input type="checkbox" checked={part.spanIds.includes(s.id)}
              onChange={e => editPart(index, { spanIds: e.target.checked ? [...part.spanIds, s.id] : part.spanIds.filter(id => id !== s.id) })} />新场 {index + 1} 引证 {i + 1}：{s.normalized_text}</label>)}
            {context!.cast.map(c => <label key={c.id}><input type="checkbox" checked={part.castIds.includes(c.id)}
              onChange={e => editPart(index, { castIds: e.target.checked ? [...part.castIds, c.id] : part.castIds.filter(id => id !== c.id) })} />新场 {index + 1} 出场人物：{c.canonical_name}</label>)}
          </fieldset>
        })}
        {context.pending.map(c => <div key={c.id}>
          <p>低置信度人物身份确认：{c.canonical_name}。将使用已选新场引证中包含该姓名的段落，不等于确认所有新场出场。</p>
          <label>拆场：{c.canonical_name}身份理由<input value={draft.characters[c.id]?.reason ?? ''}
            onChange={e => edit({ characters: { ...draft.characters, [c.id]: { reason: e.target.value, confirmed: false } } })} /></label>
          <label><input type="checkbox" checked={draft.characters[c.id]?.confirmed ?? false} onChange={e => {
            setDraft(old => ({ ...old, confirmed: false, characters: { ...old.characters,
              [c.id]: { reason: old.characters[c.id]?.reason ?? '', confirmed: e.target.checked } } })); setError('')
          }} />拆场：我已核对{c.canonical_name}身份</label>
        </div>)}
        <label>整体拆场理由<textarea value={draft.reason} onChange={e => edit({ reason: e.target.value })} /></label>
        <label><input type="checkbox" checked={draft.confirmed} onChange={e => {
          setDraft(old => ({ ...old, confirmed: e.target.checked })); setError('')
        }} />我已逐场核对覆盖、人物与引证，确认时间恢复未知、旧要点清空</label>
        <button onClick={() => {
          try { const decision = buildPartition(state, draft); setError(''); submit({ decision }) }
          catch (err) { setError((err as Error).message) }
        }}>提交按段落拆场（不调用模型）</button>
      </>}
      {error && <p role="alert">{error}</p>}
    </fieldset>
  </details>
}

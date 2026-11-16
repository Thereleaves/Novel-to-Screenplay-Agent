import { useState } from 'react'
import type { ChapterState } from '@/services/chapterExperimentService'

export default function ChapterSceneBeatReview({ state, disabled, submit }: {
  state: ChapterState; disabled: boolean; submit: (args: Record<string, unknown>) => void
}) {
  const [sceneId, setScene] = useState(''), [beat, setBeat] = useState('')
  const [spanId, setSpan] = useState(''), [reason, setReason] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const snapshot = state.snapshot
  const scenes = snapshot.accepted_structure.scenes ?? []
  const scene = scenes.find(s => s.id === sceneId)
  const sources = state.source_spans?.filter(s => scene?.source_span_ids.includes(s.id)) ?? []
  const source = sources.find(s => s.id === spanId)
  const quote = source?.normalized_text ?? source?.original_text ?? ''
  const before = beat === '' ? undefined : scene?.beats?.[Number(beat)]
  if (snapshot.status !== 'COMPLETE_ANALYSIS' || snapshot.error || snapshot.generation_outcome) return null
  const ready = before !== undefined && !!quote.trim() && before !== quote && !!reason.trim() && confirmed
  return <section aria-label="场景要点复核">
    <h3>生成前：场景要点复核</h3>
    <p>仅用本场景完整原文段落替换指定要点，不改台词、人物或分场。不调用模型；逐字匹配不代表语义正确。</p>
    <label>要点所属场景<select disabled={disabled} value={sceneId} onChange={e => {
      setScene(e.target.value); setBeat(''); setSpan(''); setConfirmed(false)
    }}><option value="">请选择</option>{scenes.map(s => <option key={s.id} value={s.id}>{s.id} · {s.location}</option>)}</select></label>
    <label>待修正要点<select disabled={disabled} value={beat} onChange={e => { setBeat(e.target.value); setConfirmed(false) }}>
      <option value="">请选择</option>{scene?.beats?.map((b, i) => <option key={i} value={i}>{i + 1}：{b}</option>)}</select></label>
    <label>替换原文段落<select disabled={disabled} value={spanId} onChange={e => { setSpan(e.target.value); setConfirmed(false) }}>
      <option value="">请选择</option>{sources.map(s => <option key={s.id} value={s.id}>{s.id}</option>)}</select></label>
    <p>修改前：{before ?? '未选择'}</p><p style={{ whiteSpace: 'pre-wrap' }}>替换为：{quote || '未选择'}</p>
    <label>要点复核理由<textarea disabled={disabled} value={reason} maxLength={1000}
      onChange={e => { setReason(e.target.value); setConfirmed(false) }} /></label>
    <label><input type="checkbox" disabled={disabled} checked={confirmed} onChange={e => setConfirmed(e.target.checked)} />
      我已核对原文，确认替换此要点</label>
    <button disabled={disabled || !ready} onClick={() => {
      if (!disabled && ready) submit({ decision: { scene_id: sceneId, beat_index: Number(beat), before,
        span_id: spanId, quote, reason } })
    }}>保存要点复核（不调用模型）</button>
  </section>
}

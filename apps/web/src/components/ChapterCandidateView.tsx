import { useEffect, useRef, useState } from 'react'
import type { ChapterState } from '@/services/chapterExperimentService'
import { candidateJson, candidateParagraphs, readCandidate } from '@/utils/chapterCandidate'
import { downloadFile } from '@/utils/exporter'
import DialogueReviewImport from './DialogueReviewImport'

export default function ChapterCandidateView({ state }: { state: ChapterState }) {
  const [role, setRole] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const generation = useRef(0)
  useEffect(() => {
    generation.current += 1; setRole(''); setBusy(false); setMessage('')
    return () => { generation.current += 1 }
  }, [state])
  let candidate, paragraphs
  try {
    candidate = readCandidate(state)
    paragraphs = candidateParagraphs(state, role || undefined)
  } catch {
    return <p role="alert">候选不完整或与运行不一致，不能展示或导出。请重新读取。</p>
  }
  async function save(format: 'json' | 'docx') {
    const current = generation.current
    setBusy(true); setMessage('')
    try {
      const content = format === 'json' ? candidateJson(state)
        : await (await import('@/utils/chapterCandidateDocx')).chapterCandidateDocx(state, role || undefined)
      if (current !== generation.current) return
      const origin = state.continuation_source ? 'continuation_view' : state.generation_source ? 'generation_view' : state.replay_source ? 'replay_view' : 'r'
      downloadFile(content, `实验候选_${format === 'json' ? '完整数据' : role || '剧本'}_${state.snapshot.run_id}_${origin}${state.revision}${state.reviewed_version ? '_' + state.reviewed_version.version_id.slice(-12) : ''}`, format)
      setMessage('已发起本地下载；未发布或修改服务器结果。')
    } catch (error) {
      if (current === generation.current) setMessage(error instanceof Error ? error.message : '导出失败')
    } finally { if (current === generation.current) setBusy(false) }
  }
  return <section aria-label="候选阅读与导出">
    <label>阅读范围<select value={role} disabled={busy} onChange={e => { setRole(e.target.value); setMessage('') }}>
      <option value="">完整剧本及校验报告</option>
      {candidate.rolebooks.map(book => <option key={book.character_id} value={book.character_id}>
        {state.snapshot.accepted_structure.characters.find(c => c.id === book.character_id)?.canonical_name ?? book.character_id} 角色本
      </option>)}
    </select></label>
    <p>Word 导出当前阅读范围；JSON 导出完整候选和来源信息。两者均不代表正式发布或人工内容签收。</p>
    <button disabled={busy} onClick={() => { void save('docx') }}>下载候选 Word</button>
    <button disabled={busy} onClick={() => { void save('json') }}>下载完整候选 JSON</button>
    {message && <p role="status">{message}</p>}
    <DialogueReviewImport candidate={candidate} runId={state.snapshot.run_id} />
    <article style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>
      {paragraphs.map((item, index) => item.heading ? <h3 key={index}>{item.text}</h3> : <p key={index}>{item.text}</p>)}
    </article>
  </section>
}

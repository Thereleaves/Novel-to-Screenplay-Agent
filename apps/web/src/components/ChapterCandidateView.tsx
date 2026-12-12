import { useEffect, useRef, useState } from 'react'
import type { ChapterState } from '@/services/chapterExperimentService'
import { candidateJson, candidateParagraphs, readCandidate, type CandidateParagraph } from '@/utils/chapterCandidate'
import { downloadFile } from '@/utils/exporter'
import { performanceParagraphs } from '@/utils/chapterPerformance'
import DialogueReviewImport from './DialogueReviewImport'

export default function ChapterCandidateView({ state, native = false, rolebook = false }: { state: ChapterState; native?: boolean; rolebook?: boolean }) {
  const [align, setAlign] = useState(false)
  const [role, setRole] = useState('')
  const [mode, setMode] = useState<'reading' | 'performance'>('reading')
  const [imported, setImported] = useState<{ state: ChapterState; review: ChapterState['performance_review'] } | null>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const generation = useRef(0)
  useEffect(() => {
    generation.current += 1; setAlign(false); setRole(''); setMode('reading'); setImported(null); setBusy(false); setMessage('')
    return () => { generation.current += 1 }
  }, [state])
  useEffect(() => {
    if (rolebook) {
      try { setRole(readCandidate(state).rolebooks[0]?.character_id ?? '') } catch { /* checked below */ }
    }
  }, [state, rolebook])
  let candidate
  let paragraphs: CandidateParagraph[]
  try {
    candidate = readCandidate(state)
    paragraphs = candidateParagraphs(state, role || undefined, align)
  } catch {
    return <p role="alert">候选不完整或与运行不一致，不能展示或导出。请重新读取。</p>
  }
  const exportState = imported?.state === state ? { ...state, performance_review: imported.review } : state
  let performanceError = ''
  try {
    const performance = performanceParagraphs(exportState, role || undefined)
    if (mode === 'performance') paragraphs = performance
  } catch (error) {
    performanceError = error instanceof Error ? error.message : '表演稿复核无效'
    if (mode === 'performance') paragraphs = []
  }
  async function importReview(file?: File) {
    const current = ++generation.current
    setImported(null); setMode('reading'); setMessage('')
    if (!file) return
    setBusy(true)
    try {
      if (file.size > 2_000_000) throw new Error('复核文件超过 2 MB')
      const value = JSON.parse(await file.text())
      const review = value?.performance_review ?? value
      performanceParagraphs({ ...state, performance_review: review })
      if (current !== generation.current) return
      setImported({ state, review }); setMode('performance')
      setMessage('本地复核记录已匹配；未认证文件来源或改写语义，不代表人工签收。')
    } catch (error) {
      if (current === generation.current) setMessage(error instanceof Error ? error.message : '复核文件无法读取')
    } finally { if (current === generation.current) setBusy(false) }
  }
  async function save(format: 'json' | 'docx') {
    if (busy || (format === 'docx' && mode === 'performance' && performanceError)) return
    const current = generation.current
    setBusy(true); setMessage('')
    try {
      const content = format === 'json' ? candidateJson(state)
        : align && !role && mode === 'reading' && !state.reading_review
          ? await (await import('@/utils/chapterCandidateDocx')).candidateParagraphsDocx(paragraphs)
          : await (await import('@/utils/chapterCandidateDocx')).chapterCandidateDocx(exportState, role || undefined, mode)
      if (current !== generation.current) return
      const origin = state.continuation_source ? 'continuation_view' : state.generation_source ? 'generation_view' : state.replay_source ? 'replay_view' : 'r'
      downloadFile(content, `${native ? '全文候选' : '实验候选'}_${format === 'json' ? '完整数据' : `${mode === 'performance' ? '表演稿' : '阅读稿'}_${role || '剧本'}`}_${state.snapshot.run_id}_${origin}${state.revision}${state.reviewed_version ? '_' + state.reviewed_version.version_id.slice(-12) : ''}`, format)
      setMessage('已发起本地下载；未发布或修改服务器结果。')
    } catch (error) {
      if (current === generation.current) setMessage(error instanceof Error ? error.message : '导出失败')
    } finally { if (current === generation.current) setBusy(false) }
  }
  return <section aria-label="候选阅读与导出">
    <label>稿件模式<select value={mode} disabled={busy} onChange={e => { setMode(e.target.value as 'reading' | 'performance'); setMessage('') }}>
      <option value="reading">阅读稿（保留原候选）</option>
      <option value="performance">表演稿（需改编复核）</option>
    </select></label>
    <label>阅读范围<select aria-label="阅读范围" value={role} disabled={busy} onChange={e => { setRole(e.target.value); setMessage('') }}>
      <option value="">完整剧本及校验报告</option>
      {candidate.rolebooks.map(book => <option key={book.character_id} value={book.character_id}>
        {state.snapshot.accepted_structure.characters.find(c => c.id === book.character_id)?.canonical_name ?? book.character_id} 角色本
      </option>)}
    </select></label>
    {mode === 'reading' && !role && !state.reading_review && <label>
      <input type="checkbox" checked={align} disabled={busy} onChange={e => { setAlign(e.target.checked); setMessage('') }} />
      按原文整理同段顺序和内心话引号，标出叙述与转引（仅完整阅读稿，调整记录见附录）
    </label>}
    <p>Word 导出当前模式和阅读范围；JSON 始终导出原完整候选和来源，不包含本地导入的表演改编。两者均不代表正式发布或人工内容签收。</p>
    <label>导入表演稿复核 JSON<input type="file" accept=".json,application/json" disabled={busy} onChange={e => {
      void importReview(e.target.files?.[0]); e.target.value = ''
    }} /></label>
    <p>支持独立 performance_review 对象或含该字段的状态文件（最多 2 MB）。仅使用复核记录，其他字段不会覆盖当前候选；仅在浏览器使用，切换运行或刷新后清除，不上传、不调用模型。匹配校验不证明改编质量或文件真实性。</p>
    {imported?.state === state && <button disabled={busy} onClick={() => { setImported(null); setMode('reading'); setMessage('已清除本地复核记录') }}>清除本地表演复核</button>}
    {mode === 'performance' && performanceError && <p role="alert">{performanceError}。可切回阅读稿，或导入与当前候选匹配的改编复核记录。</p>}
    <button disabled={busy || (mode === 'performance' && !!performanceError)} onClick={() => { void save('docx') }}>下载候选 Word</button>
    <button disabled={busy} onClick={() => { void save('json') }}>下载完整候选 JSON</button>
    {message && <p role="status">{message}</p>}
    <DialogueReviewImport candidate={candidate} runId={state.snapshot.run_id} />
    <article style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>
      {paragraphs.map((item, index) => item.heading ? <h3 key={index}>{item.text}</h3> : <p key={index}>{item.text}</p>)}
    </article>
  </section>
}

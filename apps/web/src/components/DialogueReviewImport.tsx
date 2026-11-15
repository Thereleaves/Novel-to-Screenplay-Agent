import { useEffect, useRef, useState } from 'react'
import type { ChapterCandidate } from '@/utils/chapterCandidate'
import { inspectDialogueReview, type ImportedReview } from '@/utils/dialogueReviewImport'

/** Local display only. Imported files never become quality or publication state. */
export default function DialogueReviewImport({ candidate, runId }: { candidate: ChapterCandidate; runId: string }) {
  const [result, setResult] = useState<ImportedReview | null>(null)
  const [message, setMessage] = useState('')
  const epoch = useRef(0)
  useEffect(() => {
    epoch.current++; setResult(null); setMessage('')
    return () => { epoch.current++ }
  }, [candidate, runId])
  async function read(file?: File) {
    const current = ++epoch.current
    setResult(null); setMessage('')
    if (!file) return
    try {
      if (file.size > 2_000_000) throw new Error('报告超过 2 MB，请使用独立离线报告查看。')
      const value = inspectDialogueReview(JSON.parse(await file.text()), candidate, runId)
      if (epoch.current === current) setResult(value)
    } catch {
      if (epoch.current === current) setMessage('无法读取：请使用导出的 review.json（不超过 2 MB），不能使用 HTML 或回执文件。')
    }
  }
  return <section aria-label="离线台词诊断来源核对">
    <h3>离线台词诊断（本地只读）</h3>
    <p>选择 export_dialogue_review.py 或 export_chapter_diagnostic.py 导出的 review.json。文件只在浏览器读取，不上传、不保存到运行、不调用模型。</p>
    <p>此处不验证证据目录或文件真实性。身份和台词匹配也不代表原文、规则、人物身份或完整语义已验证；不改变评分、复核或发布状态。</p>
    <label>选择离线诊断 JSON<input type="file" accept=".json,application/json" onChange={e => {
      void read(e.target.files?.[0]); e.target.value = ''
    }} /></label>
    {message && <p role="alert">{message}</p>}
    {result && <div style={{ overflowWrap: 'anywhere' }}>
      <p>{result.mode}</p>
      <p>文件声明来源：{result.source}（未认证的本地文件）</p>
      {result.cases.map(row => <details key={row.id}>
        <summary>{row.id} — {row.matches.length ? `候选身份及台词匹配：${row.matches.join('、')}；原文与规则未核验`
          : '不属于当前候选或台词不一致，不能作为当前候选结论'}</summary>
        <p>以下仅展示文件自述，不代表系统认可。BLOCKED 是模型诊断；待复核不是通过。</p>
        <pre style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{row.raw}</pre>
      </details>)}
    </div>}
  </section>
}

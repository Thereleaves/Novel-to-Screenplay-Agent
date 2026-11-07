import { useEffect, useRef, useState } from 'react'
import ChapterWorkbench from '@/components/ChapterWorkbench'
import { importChapterText, readChapterDiagnostic, type ChapterConnection, type ChapterDiagnostic } from '@/services/chapterExperimentService'

const labels: Record<string, string> = {
  PENDING: '待执行', RUNNING: '检查点记录执行中', FAILED: '失败，需显式处理',
  WAITING_REVIEW: '待确认；有待复核项时禁止接受', COMPLETE_ANALYSIS: '章节分析完成（不是剧本生成完成）',
}

export default function ChapterExperiment() {
  const [connection, setConnection] = useState<ChapterConnection>({ project: '', run: '', source: '', token: '' })
  const [result, setResult] = useState<ChapterDiagnostic | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [sourceText, setSourceText] = useState('')
  const [importNotice, setImportNotice] = useState('')
  const importId = useRef<string | null>(null)
  const request = useRef<AbortController | null>(null)
  useEffect(() => () => request.current?.abort(), [])

  async function importSource() {
    if (request.current) return
    const controller = new AbortController()
    request.current = controller
    setBusy(true); setError(''); setResult(null); setImportNotice('')
    importId.current ??= crypto.randomUUID()
    try {
      const imported = await importChapterText(connection, sourceText, importId.current, controller.signal)
      if (!controller.signal.aborted) {
        setConnection({ ...connection, source: imported.source })
        setImportNotice(`原文已保存，识别到 ${imported.chapters} 章；未分析、未调用模型。原文摘要已填入。`)
      }
    } catch (cause) {
      if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : '导入未确认，请核对运行。')
    } finally {
      request.current = null
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  async function refresh() {
    if (request.current) return
    const controller = new AbortController()
    request.current = controller
    setBusy(true); setError(''); setResult(null)
    try {
      const next = await readChapterDiagnostic(connection, controller.signal)
      if (!controller.signal.aborted) setResult(next)
    } catch (cause) {
      if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : '读取失败；未自动重试。')
    } finally {
      request.current = null
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  return <main style={{ maxWidth: 800, margin: '32px auto', padding: 24 }}>
    <h1>跨章实验：原文导入与诊断</h1>
    <p>独立实验，不是正式剧本产物。分析、复核及生成候选需显式操作；本页不正式发布或解除占用。</p>
    <p>令牌仅保留在当前页面内存，不写入地址或浏览器存储。仅连接可信本机实验服务。</p>
    <form onSubmit={event => { event.preventDefault(); void refresh() }}>
      {([['project', '项目 ID'], ['run', '运行 ID'], ['source', '原文 SHA256'], ['token', '访问令牌']] as const).map(([key, label]) =>
        <label key={key} style={{ display: 'block', marginBottom: 12 }}>{label}
          <input aria-label={label} type={key === 'token' ? 'password' : 'text'} autoComplete="off"
            disabled={busy} value={connection[key]} style={{ display: 'block', width: '100%' }}
            onChange={event => { setConnection({ ...connection, [key]: event.target.value }); setResult(null); setError(''); setImportNotice(''); importId.current = null }} />
        </label>)}
      <button type="submit" disabled={busy}>{busy ? '读取中…' : '读取状态'}</button>
      <button type="button" disabled={busy} onClick={() => {
        setConnection({ project: '', run: '', source: '', token: '' }); setResult(null); setError(''); setSourceText(''); setImportNotice(''); importId.current = null
      }}>清除连接信息</button>
    </form>
    <section aria-label="原文导入">
      <h2>新建实验运行</h2>
      <p>填写项目、全新的运行 ID 和令牌，粘贴带章节标题的原文。默认每章最多6000字符，超长拒绝，不截断。</p>
      <label>小说原文<textarea aria-label="小说原文" disabled={busy} value={sourceText}
        rows={6} style={{ display: 'block', width: '100%' }} onChange={event => {
          setSourceText(event.target.value); importId.current = null; setImportNotice('')
        }} /></label>
      <button type="button" disabled={busy} onClick={() => { void importSource() }}>保存原文（不调用模型）</button>
      {importNotice && <p role="status">{importNotice}</p>}
    </section>
    {error && <p role="alert">{error}</p>}
    {result && <section aria-label="实验诊断结果">
      <p>已保存版本：{result.revision}；已接受章节：{result.accepted_chapters}</p>
      <p>检查点状态：{labels[result.checkpoint_status]}</p>
      <p>{result.execution_state === 'CLAIMED'
        ? '运行已被占用；无法判断执行进程是否仍存活，请勿自动重试。'
        : '当前没有执行占用；这不表示剧本或校验已完成。'}</p>
      {result.active_request && <p>占用请求：{result.active_request.request_id}</p>}
      <p>本页仅展示读取时的状态，不自动轮询、重试或发布产物。</p>
    </section>}
    <ChapterWorkbench connection={connection} disabled={busy} onBusyChange={setBusy} />
  </main>
}

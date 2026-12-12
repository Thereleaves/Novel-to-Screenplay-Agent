import { useCallback, useEffect, useRef, useState } from 'react'
import ChapterWorkbench from '@/components/ChapterWorkbench'
import { importChapterText, readChapterDiagnostic, type ChapterConnection, type ChapterDiagnostic } from '@/services/chapterExperimentService'

const labels: Record<string, string> = {
  PENDING: '待执行', RUNNING: '检查点记录执行中', FAILED: '失败，需显式处理',
  WAITING_REVIEW: '待确认；有待复核项时禁止接受', COMPLETE_ANALYSIS: '章节分析完成（不是剧本生成完成）',
}

// Explicit allowlist for the parent page's in-memory resume record. Never include a token.
export interface ChapterDraft {
  project: string
  run: string
  source: string
  text: string
  importRequestId: string | null
  splitLongChapters?: boolean
  unitLimit?: number
}

export default function ChapterExperiment({ initialDraft, onDraftChange, onBusyChange }: {
  initialDraft?: ChapterDraft
  onDraftChange?: (draft: ChapterDraft) => void
  onBusyChange?: (busy: boolean) => void
} = {}) {
  const [connection, setConnection] = useState<ChapterConnection>(() => ({
    project: initialDraft?.project ?? '', run: initialDraft?.run ?? '',
    source: initialDraft?.source ?? '', token: '',
  }))
  const [result, setResult] = useState<ChapterDiagnostic | null>(null)
  const [error, setError] = useState('')
  const [busy, setLocalBusy] = useState(false)
  const setBusy = useCallback((value: boolean) => {
    setLocalBusy(value); onBusyChange?.(value)
  }, [onBusyChange])
  const [sourceText, setSourceText] = useState(initialDraft?.text ?? '')
  const [splitLongChapters, setSplitLongChapters] = useState(initialDraft?.splitLongChapters ?? false)
  const [unitLimit, setUnitLimit] = useState(initialDraft?.unitLimit ?? 6000)
  const [importNotice, setImportNotice] = useState('')
  const [importId, setImportId] = useState<string | null>(initialDraft?.importRequestId ?? null)
  const request = useRef<AbortController | null>(null)
  useEffect(() => () => request.current?.abort(), [])
  const { project, run, source } = connection
  useEffect(() => {
    onDraftChange?.({ project, run, source, text: sourceText, importRequestId: importId, splitLongChapters, unitLimit })
  }, [project, run, source, sourceText, importId, splitLongChapters, unitLimit, onDraftChange])

  async function importSource() {
    if (request.current) return
    const controller = new AbortController()
    request.current = controller
    setBusy(true); setError(''); setResult(null); setImportNotice('')
    const requestId = importId ?? crypto.randomUUID()
    setImportId(requestId)
    try {
      const imported = await importChapterText(connection, sourceText, requestId, controller.signal, splitLongChapters, unitLimit)
      if (!controller.signal.aborted) {
        setConnection({ ...connection, source: imported.source })
        setImportNotice(`原文已保存，识别到 ${imported.chapters} 章；${imported.units ? `分为 ${imported.units} 个处理单元；` : ''}未分析、未调用模型。原文摘要已填入。`)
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

  return <section aria-label="跨章实验工作区" style={{ maxWidth: 800, margin: '32px auto', padding: 24 }}>
    <h1>跨章实验：原文导入与诊断</h1>
    <p>独立实验，不是正式剧本产物。分析、复核及生成候选需显式操作；本页不正式发布或解除占用。</p>
    <p>令牌仅保留在当前页面内存，不写入地址或浏览器存储。仅连接可信本机实验服务。</p>
    {initialDraft && <p>已带入当前项目及文本副本；与单章原文、运行和正式产物隔离。关闭窗口不会取消已提交的服务端任务。
      本页内可重新打开恢复运行信息，需重输令牌。离开或刷新页面前请记录运行 ID 与原文 SHA256。</p>}
    <form onSubmit={event => { event.preventDefault(); void refresh() }}>
      {([['project', '项目 ID'], ['run', '运行 ID'], ['source', '原文 SHA256'], ['token', '访问令牌']] as const).map(([key, label]) =>
        <label key={key} style={{ display: 'block', marginBottom: 12 }}>{label}
          <input aria-label={label} type={key === 'token' ? 'password' : 'text'} autoComplete="off"
            disabled={busy} readOnly={!!initialDraft && key === 'project'} value={connection[key]} style={{ display: 'block', width: '100%' }}
            onChange={event => {
              setConnection({ ...connection, [key]: event.target.value }); setResult(null); setError(''); setImportNotice('')
              // Re-entering a token must preserve an uncertain import for an explicit retry.
              if (key !== 'token') setImportId(null)
            }} />
        </label>)}
      <button type="submit" disabled={busy}>{busy ? '读取中…' : '读取状态'}</button>
      <button type="button" disabled={busy} onClick={() => {
        setConnection({ project: initialDraft?.project ?? '', run: initialDraft ? `run:chapter:${crypto.randomUUID()}` : '', source: '', token: '' })
        setResult(null); setError(''); setSourceText(''); setImportNotice(''); setImportId(null)
        setSplitLongChapters(false); setUnitLimit(6000)
      }}>清除连接信息</button>
    </form>
    <section aria-label="原文导入">
      <h2>新建实验运行</h2>
      <p>填写项目 ID、全新的运行 ID 和访问令牌，粘贴带章节标题的原文。最多20万字符，默认每章最多6000字符，超长拒绝，不截断。</p>
      <label><input type="checkbox" checked={splitLongChapters} disabled={busy} onChange={event => {
        setSplitLongChapters(event.target.checked); setImportId(null); setImportNotice('')
      }} />按段落拆分长章</label>
      {splitLongChapters && <label>每单元字符上限<select aria-label="每单元字符上限" value={unitLimit} disabled={busy}
        onChange={event => { setUnitLimit(Number(event.target.value)); setImportId(null); setImportNotice('') }}>
        {[2000, 2400, 3000, 6000].map(n => <option key={n} value={n}>{n}</option>)}
      </select></label>}
      <p>可选：按完整段落及支持识别的引号边界分段，默认每单元最多6000字符；保留原始章节与段落 ID。
        单段/跨段引语仍超长或引号不明时拒绝。每单元仍需显式分析、复核和人物映射；不是语义分场或无限容量。</p>
      <label>小说原文<textarea aria-label="小说原文" disabled={busy} value={sourceText}
        rows={6} style={{ display: 'block', width: '100%' }} onChange={event => {
          setSourceText(event.target.value); setImportId(null); setImportNotice('')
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
  </section>
}

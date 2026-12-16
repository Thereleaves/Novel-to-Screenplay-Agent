import { useCallback, useEffect, useState } from 'react'
import { Alert, Button, Card, Col, Empty, Input, Row, Select, Space, Spin, Steps, Tag, Typography, Upload } from 'antd'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import ChapterWorkbench from '@/components/ChapterWorkbench'
import ChapterCandidateView from '@/components/ChapterCandidateView'
import FullTextDraft from '@/components/FullTextDraft'
import { readChapterDiagnostic, readChapterState, type ChapterConnection, type ChapterState } from '@/services/chapterExperimentService'
import { candidateParagraphs } from '@/utils/chapterCandidate'
import './FullTextPage.css'

const titles: Record<string, string> = { scoring: 'AI 台词评分', import: '导入全文与分段', review: '全文生成与集中复核',
  screenplay: '完整剧本', rolebook: '角色本', compare: '原文—全文剧本对照' }

export default function FullTextPage() {
  const { projectId = '', stage = 'import' } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  const [text, setText] = useState<string>((location.state as { text?: string } | null)?.text ?? '')
  const [limit, setLimit] = useState(2400)
  const [connection, setConnection] = useState<ChapterConnection | null>(null)
  const [view, setView] = useState<ChapterState | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [draftReady, setDraftReady] = useState(false)
  const scoring = stage === 'scoring'
  const [preferredMode, setMode] = useState<'draft' | 'strict'>(() => sessionStorage.getItem(`fulltext-mode:${projectId}`) === 'strict' ? 'strict' : 'draft')
  const mode = scoring ? 'draft' : preferredMode
  const updateView = useCallback((next: ChapterState) => setView(next), [])
  const read = useCallback(async (signal?: AbortSignal) => {
    setLoading(true); setError('')
    try {
      const response = await fetch(`/api/projects/${encodeURIComponent(projectId)}/fulltext`, { signal, cache: 'no-store' })
      if (!response.ok) throw new Error('无法读取全文项目，请确认主应用服务已更新。')
      const data = await response.json() as { connection: ChapterConnection | null }
      if (signal?.aborted) return
      setConnection(data.connection)
      if (data.connection && !scoring) {
        const diagnostic = await readChapterDiagnostic(data.connection, signal)
        if (diagnostic.execution_state !== 'IDLE') throw new Error('服务器正在执行此运行。请稍后读取状态；不会重复提交或自动解除占用。')
        const next = await readChapterState(data.connection, signal)
        if (!signal?.aborted) setView(next)
      } else setView(null)
    } catch (cause) {
      if (!signal?.aborted) setError(cause instanceof Error ? cause.message : '读取失败，请稍后重新读取')
    } finally { if (!signal?.aborted) setLoading(false) }
  }, [projectId, scoring])
  useEffect(() => { const controller = new AbortController(); void read(controller.signal); return () => controller.abort() }, [read])
  useEffect(() => {
    if (!busy) return
    const guard = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = '' }
    window.addEventListener('beforeunload', guard)
    return () => window.removeEventListener('beforeunload', guard)
  }, [busy])

  async function save() {
    if (busy || connection) return
    setBusy(true); setError('')
    try {
      const response = await fetch(`/api/projects/${encodeURIComponent(projectId)}/fulltext`, {
        method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, unit_limit: limit }),
      })
      if (!response.ok) {
        const detail = (await response.json()).detail
        throw new Error(typeof detail === 'string' ? detail : '无法保存原文，请检查段落与引号；未调用模型。')
      }
      await read()
      navigate(`/projects/${projectId}/fulltext/review`)
    } catch (cause) { setError(cause instanceof Error ? cause.message : '保存结果不确定，请读取已有状态') }
    finally { setBusy(false) }
  }

  const units = view?.snapshot.analysis_units
  const ready = view?.snapshot.generation_outcome === 'READY_CANDIDATE'
  const allAccepted = !!view && view.snapshot.accepted_chapters === view.snapshot.chapter_count
  const current = ready ? 3 : allAccepted ? 2 : connection ? 1 : 0
  let paragraphs: ReturnType<typeof candidateParagraphs> = []
  if (ready && view && stage === 'compare') { try { paragraphs = candidateParagraphs(view) } catch { /* export validates separately */ } }

  return <div className="page-container fulltext-workspace">
    <Space style={{ width: '100%', justifyContent: 'space-between', marginBottom: 20 }}>
      <h1 className="page-title" style={{ margin: 0 }}>{titles[stage] ?? '全文工作区'}</h1>
      <Button disabled={busy || loading} onClick={() => { void read() }}>读取已保存状态</Button>
    </Space>
    {!scoring && <Card style={{ marginBottom: 20 }}>
      <Steps current={mode === 'strict' ? current : draftReady ? (stage === 'review' ? 2 : 3) : connection ? 1 : 0} items={mode === 'strict'
        ? [{ title: '导入与分段' }, { title: '逐单元复核' }, { title: '全文生成' }, { title: '阅读与导出' }]
        : [{ title: '导入全文' }, { title: '一键生成初稿' }, { title: '集中调整' }, { title: '导出剧本与角色本' }]} />
      <Space wrap style={{ marginTop: 18 }}>
        <Tag color="blue">按原段落分段 · {units?.max_unit_chars ?? limit} 字符</Tag>
        {units && <Tag color="cyan">{units.units.length} 个后台处理单元</Tag>}
        {view && mode === 'strict' && <Tag>严格复核版本 {view.revision} · 已接受 {units?.accepted_units} 单元</Tag>}
        {ready && mode === 'strict' && <Tag color="green">全文候选已保存</Tag>}
      </Space>
      <Typography.Paragraph type="secondary" style={{ margin: '12px 0 0' }}>
        原文、复核记录和剧本保存在答辩服务器。刷新后可恢复进度。生成中断时，点击「继续未完成单元」可从上次保存处接着生成。
      </Typography.Paragraph>
      {connection && <details><summary>查看运行标识与原文摘要</summary><p>{connection.run}</p><p>{connection.source}</p></details>}
    </Card>}
    {error && <Alert type="error" showIcon message={error} style={{ marginBottom: 20 }} />}
    {connection && !scoring && <Space style={{ marginBottom: 20 }}><span>生成方式</span><Select aria-label="全文生成方式" disabled={busy} value={mode} style={{ width: 280 }}
      onChange={value => { setMode(value); sessionStorage.setItem(`fulltext-mode:${projectId}`, value) }} options={[
        { value: 'draft', label: '快速初稿：先全文，后集中调整' }, { value: 'strict', label: '严格模式：逐单元确认后生成' }]} /></Space>}
    {loading ? <Spin tip="正在恢复全文运行…" /> : <>
      {stage === 'import' && <Card title={connection ? '原文已保存，不重复导入' : '导入小说全文'}>
        {connection ? <><p>此项目已有全文原文，可直接开始生成；旧复核记录保留在严格模式。</p>
          <Button type="primary" onClick={() => navigate(`/projects/${projectId}/fulltext/review`)}>进入全文生成</Button></> :
          <Space direction="vertical" size="middle" style={{ width: '100%' }}>
            <Upload accept=".txt" maxCount={1} showUploadList={false} beforeUpload={async file => {
              if (file.size > 2_000_000) { setError('请选择 2 MB 以内的 UTF-8 TXT'); return false }
              setText(await file.text()); setError(''); return false
            }}><Button disabled={busy}>选择 UTF-8 小说 TXT</Button></Upload>
            <label>每单元字符上限 <Select aria-label="每单元字符上限" value={limit} disabled={busy}
              onChange={setLimit} options={[2000, 2400, 3000, 6000].map(value => ({ value, label: String(value) }))} /></label>
            <Input.TextArea aria-label="小说全文" value={text} disabled={busy} rows={12} onChange={e => setText(e.target.value)} placeholder="粘贴完整原文，保留段落" />
            <Typography.Text type="secondary">{Array.from(text).length} 字符；按完整段落和引号边界拆分，不截断原文。</Typography.Text>
            <Button type="primary" loading={busy} disabled={!text.trim()} onClick={() => { void save() }}>保存全文并建立分段（不调用模型）</Button>
          </Space>}
      </Card>}
      {stage !== 'import' && !connection && <Empty description="尚未保存全文"><Button onClick={() => navigate(`/projects/${projectId}/fulltext/import`)}>导入全文</Button></Empty>}
      {stage !== 'import' && connection && mode === 'draft' && <FullTextDraft key={projectId} projectId={projectId} source={connection.source} stage={stage} onReady={setDraftReady} />}
      {mode === 'strict' && stage === 'review' && connection && view && <Card>
        <ChapterWorkbench connection={connection} initialState={view} disabled={busy} onBusyChange={setBusy} onStateChange={updateView} />
      </Card>}
      {mode === 'strict' && ['screenplay', 'rolebook', 'compare'].includes(stage) && connection && !ready &&
        <Empty description="全文尚未生成完成，请先逐单元复核并生成"><Button onClick={() => navigate(`/projects/${projectId}/fulltext/review`)}>继续复核与生成</Button></Empty>}
      {mode === 'strict' && ready && view && (stage === 'screenplay' || stage === 'rolebook') && <Card>
        <ChapterCandidateView key={stage} state={view} native rolebook={stage === 'rolebook'} />
      </Card>}
      {mode === 'strict' && ready && view && stage === 'compare' && <Row gutter={20}>
        <Col span={12}><Card title="完整原文">{view.source_spans?.map(span => <details key={span.id} open>
          <summary>{span.id}</summary><p>{span.original_text}</p></details>)}</Card></Col>
        <Col span={12}><Card title="全文候选及校验说明">{paragraphs.map((item, i) => item.heading ? <h3 key={i}>{item.text}</h3> : <p key={i}>{item.text}</p>)}</Card></Col>
      </Row>}
    </>}
  </div>
}

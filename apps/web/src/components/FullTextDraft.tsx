import './RehearsalDraft.css'
import { useCallback, useEffect, useState } from 'react'
import { Alert, Button, Card, Checkbox, Input, Modal, Progress, Select, Space, Spin, Tag, Typography } from 'antd'
import type { CandidateParagraph } from '@/utils/chapterCandidate'
import { downloadFile } from '@/utils/exporter'
import { useStore } from '@/store/useStore'
import DraftPolish, { DialogueMark, type Polish } from './DraftPolish'

type Block = { id: string; kind: 'action' | 'dialogue' | 'inner_voice' | 'narration'; speaker: string; text: string; source_ids: string[]; concern: string; reviewed: boolean }
type Draft = { revision: number; status: string; total: number; error: string; started_at: number; finished_at?: number;
  phase?: string; step_seconds?: number; step_limit?: number; cast_from_project?: string
  casting?: { roles: string[] } | null
  polish?: Polish
  units: { scenes: { title: string; blocks: Block[] }[]; character_notes: string[] }[];
  source_spans: { id: string; original_text: string; chapter_index: number; paragraph_index: number }[]; edits: unknown[] }

export default function FullTextDraft({ projectId, source, stage, onReady }: { projectId: string; source: string; stage: string; onReady: (ready: boolean) => void }) {
  const [draft, setDraft] = useState<Draft | null>(null)
  const [lastRead, setLastRead] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [consent, setConsent] = useState(false)
  const [reuseCast, setReuseCast] = useState(false)
  const matching = useStore(state => state.projects.find(p =>
    p.id !== projectId && p.status === 'screenplay_ready' && p.draftSummary?.sourceHash === source
    && p.draftSummary.scored > 0 && p.draftSummary.scored === p.draftSummary.lines))
  const canReuse = matching && draft && ['FAILED', 'INTERRUPTED'].includes(draft.status)
    && !draft.units.length && !draft.casting
  const [role, setRole] = useState('')
  const [includeNotes, setIncludeNotes] = useState(false)
  const [issuesOnly, setIssuesOnly] = useState(false)
  const [edit, setEdit] = useState<Block | null>(null)
  const [editVersion, setEditVersion] = useState(0)
  const [radius, setRadius] = useState(2)
  const [note, setNote] = useState('')
  const [reviewer, setReviewer] = useState('HUMAN')
  const endpoint = `/api/projects/${encodeURIComponent(projectId)}/draft`
  const request = useCallback(async (suffix = '', options?: RequestInit, signal?: AbortSignal) => {
    const response = await fetch(endpoint + suffix, { cache: 'no-store', ...options, signal })
    const data = await response.json()
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '操作未完成，请重新读取状态')
    if (!signal?.aborted) {
      const next: Draft | null = data.draft
      // Manual refresh and polling can finish in the opposite order.
      setDraft(previous => previous && next && previous.revision > next.revision ? previous : next)
      setLastRead(new Date().toLocaleTimeString('zh-CN', { hour12: false }))
      setError('')
    }
    return data.draft as Draft | null
  }, [endpoint])
  useEffect(() => {
    const controller = new AbortController()
    setDraft(null); setEdit(null)
    void request('', undefined, controller.signal).catch(e => { if (!controller.signal.aborted) setError(String(e.message)) })
    return () => controller.abort()
  }, [request])
  const polishing = draft?.polish?.status === 'RUNNING'
  useEffect(() => {
    if (draft?.status !== 'RUNNING' && !polishing) return
    let pending: AbortController | undefined
    let disposed = false
    const timer = window.setInterval(() => {
      if (pending) return
      const controller = new AbortController()
      pending = controller
      const timeout = window.setTimeout(() => controller.abort(), 15000)
      void request('', undefined, controller.signal).catch(() => {
        if (!disposed) setError('暂时读不到最新进度，正在重新连接。无需重新生成。')
      }).finally(() => {
        window.clearTimeout(timeout)
        pending = undefined
      })
    }, 2000)
    return () => { disposed = true; window.clearInterval(timer); pending?.abort() }
  }, [draft?.status, polishing, request])
  async function submitReview(path: string, body: Record<string, unknown>) {
    if (!draft || busy || polishing) return
    setBusy(true)
    try {
      await request(path, { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...body, revision: draft.revision, source_sha256: source }) })
    } catch (e) {
      setError(e instanceof Error ? e.message : '请读取初稿进度核对结果。')
    } finally { setBusy(false) }
  }
  async function start() {
    setBusy(true)
    try { await request('/start', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ source_sha256: source, consent, retry: !!draft,
        ...(reuseCast && canReuse && { cast_from_project: matching.id }),
      }) }); setConsent(false); setReuseCast(false) }
    catch (e) { setError(e instanceof Error ? e.message : '提交结果不确定，请先读取状态') }
    finally { setBusy(false) }
  }
  async function save() {
    if (!edit) return
    setBusy(true)
    try {
      await request('', { method: 'PATCH', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ revision: editVersion, block_id: edit.id, text: edit.text, speaker: edit.speaker,
          kind: edit.kind, reviewer, note }) })
      setEdit(null)
    } catch (e) { setError(e instanceof Error ? e.message : '保存失败') }
    finally { setBusy(false) }
  }
  const scenes = draft?.units.flatMap(u => u.scenes) ?? []
  const blocks = scenes.flatMap(s => s.blocks)
  const roles = [...new Set(blocks.filter(b => b.kind === 'dialogue' || b.kind === 'inner_voice').map(b => b.speaker).filter(Boolean))]
  const ready = draft?.status === 'READY'
  const cited = new Set(edit?.source_ids)
  const sourceSpans = draft?.source_spans ?? []
  const around = new Set<number>()
  let hasMore = false
  sourceSpans.forEach((span, index) => {
    if (!cited.has(span.id)) return
    for (let i = Math.max(0, index - radius); i <= Math.min(sourceSpans.length - 1, index + radius); i++) {
      if (sourceSpans[i].chapter_index === span.chapter_index) around.add(i)
    }
  })
  for (const i of around) {
    hasMore ||= [i - 1, i + 1].some(j => sourceSpans[j]?.chapter_index === sourceSpans[i].chapter_index && !around.has(j))
  }
  useEffect(() => { onReady(ready); return () => onReady(false) }, [ready, onReady])
  const running = draft?.status === 'RUNNING'
  const remaining = blocks.filter(b => !b.reviewed).length
  const visibleScenes = scenes.map((scene, i) => ({
    title: scene.title, number: i + 1,
    shown: scene.blocks.filter(b => (!role || b.speaker === role) && (!issuesOnly || (!!b.concern && !b.reviewed))),
  })).filter(scene => scene.shown.length > 0)
  async function exportWord() {
    if (!draft || !ready) return
    setBusy(true)
    try {
      const paragraphs: CandidateParagraph[] = [{ text: role ? role + '角色本' : '剧本', heading: 'title' }]
      visibleScenes.forEach(scene => {
        paragraphs.push({text: `第${scene.number}场 ${scene.title}`, heading:'section'})
        scene.shown.forEach(b => {
          if (b.kind === 'action') {
            paragraphs.push({text: '【动作】' + b.text, kind: 'direction'})
          } else {
            paragraphs.push({text: b.speaker || '叙述', kind:'speaker'})
            paragraphs.push({text:b.text,kind:b.kind === 'dialogue' ? 'dialogue' : 'narrative'})
          }
          if (includeNotes && b.concern && !b.reviewed) paragraphs.push({ text: `待复核：${b.concern}` })
        })
      })
      if (includeNotes) paragraphs.push({ text: '原段索引', heading: 'section', appendix: true })
      if (includeNotes) visibleScenes.flatMap(scene=>scene.shown).forEach(b => paragraphs.push({ text: `${b.id} · ${b.source_ids.join('、')}` }))
      const { candidateParagraphsDocx } = await import('@/utils/chapterCandidateDocx')
      downloadFile(await candidateParagraphsDocx(paragraphs), `剧本_${role || '完整剧本'}_v${draft.revision}`, 'docx')
    } catch (e) { setError(e instanceof Error ? e.message : '导出失败') }
    finally { setBusy(false) }
  }
  return <Space direction="vertical" size="middle" style={{ width: '100%' }}>
    {error && <Alert type="error" message={error} showIcon />}
    {matching && draft && (!ready || !draft.polish) && <Alert type="info" showIcon
      message={'同一份原文已有评分记录 · ' + matching.name}
      description="可直接查看另一份初稿的评分。各项目独立保存，不会复制台词或分数。"
      action={<Button href={'/projects/' + encodeURIComponent(matching.id) + '/fulltext/scoring'}
        target="_blank" rel="noreferrer">查看已评分版本</Button>} />}
    {(!ready || stage !== 'scoring') && <Card title={ready ? '全文初稿已保存' : '先生成全文，再集中调整'}>
      {!ready && <p>全文初稿完成后即可逐句评分。已有原文和已完成单元会保留。</p>}
      {draft?.error && <Alert type="warning" message={draft.error} showIcon />}
      {draft && <>
        {running && <Space>
          <Spin size="small" />
          <strong>{draft.units.length === draft.total ? '正在整理完整初稿'
            : !draft.casting && !draft.units.length ? '正在梳理全文人物和称谓'
            : '第 ' + (draft.units.length + 1) + ' 单元 · ' + (draft.phase ?? '生成中')}</strong>
          {draft.step_seconds != null && <Tag>当前步骤已等待 {draft.step_seconds} 秒</Tag>}
          <Typography.Text type="secondary">最近读取进度 {lastRead}</Typography.Text>
        </Space>}
        {(!running || draft.units.length > 0) && <Progress percent={Math.round(draft.units.length / draft.total * 100)} status={draft.status === 'FAILED' ? 'exception' : running ? 'active' : 'normal'} />}
        <p>已保存 {draft.units.length}/{draft.total} 个单元 · {scenes.length} 场 · 版本 {draft.revision}
          {draft.finished_at ? ` · 经过 ${Math.round(draft.finished_at - draft.started_at)} 秒（含中断等待）` : ''}</p></>}
      {canReuse && <div style={{ marginBottom: 12 }}>
        <Checkbox checked={reuseCast} disabled={busy} onChange={e => setReuseCast(e.target.checked)}>
          复用「{matching.name}」的角色表，跳过人物梳理。后续生成仍会调用模型。
        </Checkbox>
      </div>}
      {draft?.cast_from_project && <p>本次继续生成沿用了同原文项目的角色表。</p>}
      {!ready && !running && <Space wrap>
        <Checkbox checked={consent} onChange={e => setConsent(e.target.checked)}>同意使用现有账本额度生成全文初稿</Checkbox>
        <Button type="primary" loading={busy} disabled={!consent} onClick={() => void start()}>{draft ? '继续未完成单元' : '一键生成全文初稿'}</Button>
      </Space>}
      {running && <Alert type="info" message={draft?.step_limit
        ? '每次模型请求最多等待 ' + draft.step_limit + ' 秒。超时会保留进度，不会自动重新提交。刷新可查看最新状态。'
        : '每完成一个单元就保存进度。刷新不会重复生成。'} />}
      <Button style={{ marginTop: 12 }} disabled={busy} onClick={() => void request().catch(e => setError(e.message))}>读取初稿进度</Button>
    </Card>}
    {ready && <>
      <DraftPolish key={endpoint} scenes={scenes} spans={draft.source_spans} job={draft.polish}
        busy={busy} lastRead={lastRead} submit={submitReview} />
      {stage !== 'scoring' && <><Card title="完整初稿与集中复核">
        <Space wrap>
          <Tag color="green">全文初稿已完成</Tag><Tag>{remaining} 块待复核</Tag>
          <Select aria-label="初稿阅读范围" value={role} onChange={setRole} style={{ minWidth: 200 }} options={[{ value: '', label: '完整剧本' }, ...roles.map(r => ({ value: r, label: `${r}角色本` }))]} />
          <Checkbox checked={issuesOnly} onChange={e => setIssuesOnly(e.target.checked)}>只看标记的疑点</Checkbox>
          <Checkbox checked={includeNotes} onChange={e => setIncludeNotes(e.target.checked)}>Word 附复核提示和原段索引</Checkbox>
          <Button type="primary" disabled={busy || !visibleScenes.length} onClick={() => void exportWord()}>导出当前剧本 Word</Button>
          <Button onClick={() => downloadFile(JSON.stringify(draft, null, 2), `全文初稿及复核_v${draft.revision}`, 'json')}>导出完整数据</Button>
        </Space>
        {stage === 'rolebook' && !role && <p>选择上方人物即可阅读和导出该角色本。</p>}
        <p>点击任一段“对照与调整”查看原文、修订内容和说话人。保存后全文与角色本同步更新。</p>
        {draft.units.flatMap(u => u.character_notes).map((n, i) => <Alert key={i} type="info" message={`人物建议：${n}`} style={{ marginBottom: 6 }} />)}
      </Card>
      {visibleScenes.map(({title, number, shown}) => {
        return <Card key={number} title={`第${number}场 ${title}`}>
          {shown.map(b => <div key={b.id} className={b.kind === 'action' ? 'rehearsal-direction' : 'rehearsal-line'}>
            <Typography.Text strong>{b.kind === 'action' ? '【动作】' : b.speaker || '叙述'}{b.kind === 'inner_voice' ? '（内心）' : ''}</Typography.Text>
            <Typography.Paragraph style={{ whiteSpace: 'pre-wrap' }}>{b.text}</Typography.Paragraph>
            {b.kind === 'dialogue' && <DialogueMark row={draft.polish?.results[number]} id={b.id} />}
            {b.concern && !b.reviewed && <Tag color="orange">待复核：{b.concern}</Tag>}
            <Button size="small" disabled={busy || polishing} onClick={() => { setRadius(2); setEdit({ ...b }); setEditVersion(draft.revision); setNote(''); setReviewer('HUMAN') }}>对照与调整</Button>
            {b.reviewed && <Tag>已复核</Tag>}
            {stage === 'compare' && <blockquote>{draft.source_spans.filter(s => b.source_ids.includes(s.id)).map(s => <p key={s.id}>{s.original_text}</p>)}</blockquote>}
          </div>)}
        </Card>
      })}
      </>}
    </>}
    <Modal title="原文对照与修改" open={!!edit} onCancel={() => setEdit(null)} onOk={() => void save()} confirmLoading={busy} okButtonProps={{ disabled: !note.trim() || !edit?.text.trim() }} okText="保存修改" cancelText="取消" width={1040}>
      {edit && <div className="draft-compare-columns">
                <section aria-label="小说原文" className="draft-source-pane">
          <h3>小说原文与上下文</h3>
          <Space wrap>{hasMore && <Button size="small" onClick={() => setRadius(r => r + 2)}>前后各多看两段</Button>}
            {radius > 2 && <Button size="small" onClick={() => setRadius(2)}>收起上下文</Button>}</Space>
          {sourceSpans.filter((_, i) => around.has(i)).map(s => <div key={s.id} style={{ padding: '8px 10px', marginTop: 8, background: cited.has(s.id) ? 'rgba(94,125,230,.16)' : undefined }}>
            <Tag color={cited.has(s.id) ? 'blue' : undefined}>{cited.has(s.id) ? '当前引用' : '上下文'} · 第 {s.chapter_index + 1} 章 · 第 {s.paragraph_index + 1} 段</Tag>
            <p style={{ whiteSpace: 'pre-wrap', lineHeight: 1.85 }}>{s.original_text}</p>
          </div>)}
        </section>
        <Space direction="vertical" style={{ width: '100%' }}>
        <h3>剧本初稿</h3>
        <label>说话人<Input aria-label="初稿说话人" value={edit.speaker} onChange={e => setEdit({ ...edit, speaker: e.target.value })} /></label>
        <Select aria-label="初稿内容类型" value={edit.kind} onChange={kind => setEdit({ ...edit, kind })} options={[
          { value: 'action', label: '动作' }, { value: 'dialogue', label: '对白' }, { value: 'inner_voice', label: '内心话' }, { value: 'narration', label: '叙述' }]} />
        <Input.TextArea aria-label="初稿修订内容" rows={6} value={edit.text} onChange={e => setEdit({ ...edit, text: e.target.value })} />
        <Select aria-label="初稿复核来源" value={reviewer} onChange={setReviewer} options={[{ value: 'HUMAN', label: '人工复核' }, { value: 'AGENT', label: 'Agent 辅助复核' }]} />
        <Input aria-label="初稿复核说明" placeholder="填写复核依据或修改说明" value={note} onChange={e => setNote(e.target.value)} />
      </Space></div>}
    </Modal>
  </Space>
}

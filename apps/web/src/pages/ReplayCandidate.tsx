import { useEffect, useRef, useState } from 'react'
import ChapterCandidateView from '@/components/ChapterCandidateView'
import type { ChapterState } from '@/services/chapterExperimentService'
import { readCandidate } from '@/utils/chapterCandidate'

/** Separate read-only view. No import, command, quality decision or publish path. */
export default function ReplayCandidate({ kind = 'replay' }: { kind?: 'replay' | 'generation' }) {
  const generated = kind === 'generation'
  const [token, setToken] = useState('')
  const [state, setState] = useState<ChapterState | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const request = useRef<AbortController | null>(null)
  useEffect(() => () => request.current?.abort(), [])
  function clear() {
    request.current?.abort(); request.current = null
    setState(null); setError(''); setBusy(false)
  }
  async function read() {
    if (request.current) return
    setState(null); setError('')
    if (token.length < 32 || !/^[\x20-\x7e]+$/.test(token)) {
      setError('请填写至少32位的有效访问令牌。'); return
    }
    const controller = new AbortController()
    request.current = controller; setBusy(true)
    try {
      const response = await fetch(`/experimental/chapters/${generated ? 'generation' : 'replay'}-view`, {
        headers: { 'X-Chapter-Token': token }, signal: controller.signal,
        credentials: 'omit', cache: 'no-store', redirect: 'error',
      })
      if (!response.ok) throw new Error('读取未获确认；请检查令牌和只读服务。')
      const value: ChapterState = await response.json()
      if (!(generated ? (value.generation_source || value.continuation_source) && !value.replay_source
        : value.replay_source && !value.generation_source && !value.continuation_source)
        || !value.snapshot || value.snapshot.status !== (generated
          ? value.continuation_source ? 'SAVED_CONTINUATION' : 'SAVED_GENERATION' : 'OFFLINE_REPLAY')
        || !/^[a-f0-9]{64}$/.test(value.snapshot.source_sha256)
        || !Array.isArray(value.source_spans) || !value.source_spans.length
        || !Array.isArray(value.snapshot.accepted_structure?.characters)) {
        throw new Error('保存候选来源不完整，禁止展示或导出')
      }
      readCandidate(value)
      if (!controller.signal.aborted) setState(value)
    } catch {
      if (!controller.signal.aborted) setError('无法验证保存候选；请核对令牌、冻结证据和只读服务，未自动重试。')
    } finally {
      if (request.current === controller) { request.current = null; setBusy(false) }
    }
  }
  return <main style={{ padding: 24, maxWidth: 1100, margin: 'auto' }}>
    <h1>{generated ? '在线生成保存文件 · 只读验收' : '真实响应离线重放 · 只读验收'}</h1>
    <p>{generated ? '读取已保存的真实在线生成结果，不是新的数据库检查点。' : '不是新的在线生成成功，'}不提供生成、确认或发布操作。读取不调用模型，刷新不会保存令牌。</p>
    <label>访问令牌<input type="password" autoComplete="off" value={token}
      onChange={e => { clear(); setToken(e.target.value) }} /></label>
    <button disabled={busy} onClick={() => { void read() }}>{generated ? '读取生成候选' : '读取重放候选'}</button>
    <button onClick={() => { clear(); setToken('') }}>清除连接信息</button>
    {error && <p role="alert">{error}</p>}
    {state && <>
      <p>项目：{state.snapshot.project_id}；运行：{state.snapshot.run_id}</p>
      <p>原文 SHA256：{state.snapshot.source_sha256}</p>
      <ChapterCandidateView state={state} />
    </>}
  </main>
}

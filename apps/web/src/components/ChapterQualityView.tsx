import { useEffect, useRef, useState } from 'react'
import { readChapterQuality, type ChapterConnection, type ChapterState } from '@/services/chapterExperimentService'
import { validateChapterQuality, type ChapterQuality } from '@/utils/chapterQuality'
import QualityReportDetails from './QualityReportDetails'
import LiteralDialogueComparison from './LiteralDialogueComparison'
import { readCandidate } from '@/utils/chapterCandidate'

export default function ChapterQualityView({ state, connection }: { state: ChapterState; connection: ChapterConnection }) {
  const [result, setResult] = useState<{ state: ChapterState; key: string; data?: ChapterQuality; error?: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const request = useRef<AbortController | null>(null)
  const key = JSON.stringify([connection.project, connection.run, connection.source, connection.native])
  useEffect(() => {
    setResult(null); setBusy(false)
    return () => { request.current?.abort(); request.current = null }
  }, [state, key, connection.token])
  async function load() {
    if (request.current) return
    const controller = new AbortController()
    request.current = controller; setBusy(true); setResult(null)
    try {
      const raw = await readChapterQuality(connection, controller.signal)
      if (!controller.signal.aborted) setResult({ state, key, data: validateChapterQuality(raw, state, connection) })
    } catch (error) {
      if (!controller.signal.aborted) setResult({ state, key, error: error instanceof Error ? error.message : '评分读取失败' })
    } finally {
      if (request.current === controller) { request.current = null; setBusy(false) }
    }
  }
  const visible = result?.state === state && result.key === key ? result : null
  return <section aria-label="台词质量只读复核" style={{ overflowWrap: 'anywhere' }}>
    <h3>台词质量（实验评审）</h3>
    <p>仅读取已保存报告，不调用模型、不改写或发布。分数是模型意见，不是语义保真认证；所有建议都需人工复核。</p>
    <button disabled={busy} onClick={() => { void load() }}>{busy ? '正在读取评分…' : '读取已保存评分'}</button>
    {!visible && !busy && <p>尚未读取评分；不代表已评分或已通过。</p>}
    {visible?.error && <p role="alert">{visible.error}</p>}
    {visible?.data && <>
      <p role="status">{visible.data.status === 'NOT_APPLICABLE' ? '不适用：全部场景均无台词' : visible.data.status === 'NOT_ASSESSED' ? '未评分' : visible.data.status === 'PARTIALLY_ASSESSED'
        ? '部分场景已评分，仍需人工复核' : '已读取所有场景评分，仍需人工复核'}</p>
      <p>未评分场景：{visible.data.unassessed_scene_ids.join('、') || '无'}</p>
      <p>无台词场景（不适用，不计为零分或满分）：{visible.data.no_dialogue_scene_ids?.join('、') || '无'}</p>
      {visible.data.reports.map(report => <article key={report.scene_id}>
        <h4>场景：{report.scene_id}</h4>
        <LiteralDialogueComparison source={state.snapshot.accepted_structure?.dialogues} sceneId={report.scene_id}
          label="保存原稿" lines={(readCandidate(state).screenplay.scenes?.find(scene => scene.source_scene_id === report.scene_id)?.blocks ?? [])
            .filter(block => block.block_type === 'DIALOGUE')
            .map(block => ({ line_id: block.line_id!, speaker_id: block.speaker_id!, text: block.text! }))} />
        <QualityReportDetails report={report} findings={visible.data?.review_findings?.find(row => row.scene_id === report.scene_id)?.findings} />
      </article>)}
    </>}
  </section>
}

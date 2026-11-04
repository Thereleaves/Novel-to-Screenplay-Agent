import { useEffect, useRef, useState } from 'react'
import { Alert, Button, Card, Select, Space, Spin, Typography } from 'antd'
import { useStore } from '@/store/useStore'
import { loadStructureReview, saveStructureDecision, continueReviewedStructure } from '@/services/structureReviewService'
import type { StructureReviewVM } from '@/services/structureReviewService'

export default function StructureReviewPanel({ runId }: { runId: string }) {
  const [snapshot, setSnapshot] = useState<StructureReviewVM | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [targets, setTargets] = useState<Record<string, string>>({})
  const generation = useRef(0)
  const attempts = useRef(new Map<string, string>())
  const active = (token: number) => generation.current === token && useStore.getState().currentRun?.runId === runId

  const reload = async () => {
    const token = generation.current
    setBusy(true)
    try {
      const next = await loadStructureReview(runId)
      if (!active(token)) return
      setSnapshot(next); setTargets({}); setError('')
      useStore.getState().setCurrentRun(next.run)
      await useStore.getState().loadStoryStructure(runId)
    } catch (err) {
      if (active(token)) setError(err instanceof Error ? err.message : '复核加载失败')
    } finally { if (active(token)) setBusy(false) }
  }

  useEffect(() => {
    const token = ++generation.current
    setBusy(true)
    loadStructureReview(runId).then(next => {
      if (generation.current === token) { setSnapshot(next); setError('') }
    }).catch(err => {
      if (generation.current === token) setError(err instanceof Error ? err.message : '复核加载失败')
    }).finally(() => { if (generation.current === token) setBusy(false) })
    return () => { generation.current++ }
  }, [runId])

  const save = async (decision: { alias: string; target: string } | { reviewId: string }) => {
    if (!snapshot || busy) return
    const token = generation.current
    const key = JSON.stringify([snapshot.fingerprint, decision])
    const id = attempts.current.get(key) ?? crypto.randomUUID()
    attempts.current.set(key, id) // Lost response retries reuse the exact decision ID.
    setBusy(true); setError('')
    try {
      await saveStructureDecision(runId, snapshot, id, decision)
      if (!active(token)) return
      // A replay can describe an older committed version: refresh the current authority.
      const next = await loadStructureReview(runId)
      if (!active(token)) return
      setSnapshot(next); setTargets({})
      useStore.getState().setCurrentRun(next.run)
      await useStore.getState().loadStoryStructure(runId)
    } catch (err) {
      if (active(token)) setError(err instanceof Error ? err.message : '复核保存失败')
    } finally { if (active(token)) setBusy(false) }
  }

  const proceed = async () => {
    if (!snapshot?.canContinue || busy) return
    const token = generation.current
    setBusy(true); setError('')
    try {
      const run = await continueReviewedStructure(runId, snapshot)
      if (!active(token)) return
      useStore.getState().setCurrentRun(run)
      useStore.getState().startRunPolling(runId)
    } catch (err) {
      if (active(token)) setError(err instanceof Error ? err.message : '继续分析失败')
    } finally { if (active(token)) setBusy(false) }
  }

  return <Card title="角色与别名复核" style={{ marginBottom: 16 }}>
    <Space direction="vertical" style={{ width: '100%' }}>
      <Alert type="info" message="先确认结构，再分析台词。保存复核不会调用模型，也不会直接生成剧本。" />
      {error && <Alert type="error" message={error} />}
      <Button onClick={reload} disabled={busy}>重新加载复核</Button>
      {busy && <Spin />}
      {snapshot?.conflicts.map((item, index) => <Card key={`${item.alias}:${index}`} size="small" title={`待处理：${item.alias}`}>
        <p>{item.reason}</p>
        {item.evidence.map((text, i) => <Typography.Paragraph key={i}>原文：{text}</Typography.Paragraph>)}
        {item.supported ? <Space wrap>
          <Select aria-label={`别名 ${item.alias} 的归属角色`} style={{ minWidth: 180 }}
            value={targets[item.alias]} options={item.candidates} disabled={busy}
            onChange={value => setTargets(previous => ({ ...previous, [item.alias]: value }))} />
          <Button disabled={busy || !targets[item.alias]}
            onClick={() => save({ alias: item.alias, target: targets[item.alias] })}>保存别名归属</Button>
        </Space> : <Alert type="warning" message="该实体冲突暂不支持直接修正；不能跳过复核，请核对原文后在新项目重新分析。" />}
      </Card>)}
      {snapshot?.canConfirm && snapshot.pending.map(item => <Card key={item.id} size="small" title={item.label}>
        {item.evidence.map((text, i) => <Typography.Paragraph key={i}>原文：{text}</Typography.Paragraph>)}
        <Button disabled={busy} onClick={() => save({ reviewId: item.id })}>确认该结构项</Button>
      </Card>)}
      <Button type="primary" disabled={busy || !snapshot?.canContinue} onClick={proceed}>继续台词分析</Button>
    </Space>
  </Card>
}

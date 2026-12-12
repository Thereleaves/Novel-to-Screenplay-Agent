import { useEffect, useRef, useState } from 'react'
import { readChapterProposal, type ChapterConnection, type ChapterState } from '@/services/chapterExperimentService'
import { validateChapterProposal, type ChapterProposal } from '@/utils/chapterProposal'
import QualityReportDetails from './QualityReportDetails'
import LiteralDialogueComparison from './LiteralDialogueComparison'
import ChapterProposalDecision from './ChapterProposalDecision'

export default function ChapterProposalView({ state, connection }: { state: ChapterState; connection: ChapterConnection }) {
  const key = JSON.stringify([connection.project, connection.run, connection.source, connection.native])
  const request = useRef<AbortController | null>(null)
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<{ state: ChapterState; key: string; data?: ChapterProposal; error?: string } | null>(null)
  useEffect(() => {
    setBusy(false); setResult(null)
    return () => { request.current?.abort(); request.current = null }
  }, [state, key, connection.token])
  async function load() {
    if (request.current) return
    const controller = new AbortController()
    request.current = controller; setBusy(true); setResult(null)
    try {
      const raw = await readChapterProposal(connection, controller.signal)
      if (!controller.signal.aborted) setResult({ state, key, data: validateChapterProposal(raw, state, connection) })
    } catch (error) {
      if (!controller.signal.aborted) setResult({ state, key, error: error instanceof Error ? error.message : '读取失败' })
    } finally {
      if (request.current === controller) { request.current = null; setBusy(false) }
    }
  }
  const visible = result?.state === state && result.key === key ? result : null
  return <section aria-label="隔离提案对照" style={{ overflowWrap: 'anywhere' }}>
    <h3>修改提案（只读、未应用）</h3>
    <p>不调用模型、不覆盖原稿。原稿评分不能作为修改后文本的评分；分别评分也不等于语义保真认证。</p>
    <button disabled={busy} onClick={() => { void load() }}>{busy ? '正在读取提案…' : '读取已保存提案'}</button>
    {visible?.error && <p role="alert">{visible.error}</p>}
    {visible?.data && <>
      <p role="status">{visible.data.status === 'NO_PROPOSAL' ? '没有已配置的提案，不代表无需修改。'
        : visible.data.status === 'NO_CHANGE' ? '本次提案未建议修改，原稿保持不变。' : '存在待复核修改，尚未应用。'}</p>
      {visible.data.proposal && <>
        <p>场景：{visible.data.proposal.scene_id}</p>
        <p>待复核：事实、否定范围、操作顺序、重复用途与说话人意图。机械校验通过不代表语义正确。</p>
        <LiteralDialogueComparison source={state.snapshot.accepted_structure?.dialogues}
          sceneId={visible.data.proposal.scene_id} lines={visible.data.proposal.original_lines} label="原稿" />
        <LiteralDialogueComparison source={state.snapshot.accepted_structure?.dialogues}
          sceneId={visible.data.proposal.scene_id} lines={visible.data.proposal.proposed_lines} label="提案" />
        {visible.data.proposal.edits.map(edit => <article key={edit.line_id}>
          <h4>台词：{edit.line_id}</h4>
          <h5>原稿</h5><p style={{ whiteSpace: 'pre-wrap' }}>{edit.before}</p>
          <h5>修改提案</h5><p style={{ whiteSpace: 'pre-wrap' }}>{edit.after}</p>
          <p>模型修改理由（未签收）：{edit.reason}</p>
        </article>)}
        {visible.data.assessment ? <section aria-label="原稿与提案评审">
          <h4>分别评审结果（未签收）</h4>
          <p>分别调用、先原稿后提案；未建立裁判独立性，不是盲评试验。分差不能证明质量提升；不自动采纳任何版本。</p>
          <article aria-label="原稿评审"><h4>原稿评审</h4><QualityReportDetails report={visible.data.assessment.original_report} /></article>
          <article aria-label="提案评审"><h4>提案评审</h4><QualityReportDetails report={visible.data.assessment.proposed_report} /></article>
        </section> : <p>未提供修改后文本的绑定评审；不能据此判断提案更好。</p>}
        {state.proposal_decisions_enabled === true && visible.data.status === 'PROPOSED'
          && <ChapterProposalDecision key={`${state.revision}:${key}:${visible.data.proposal.proposal_sha256}`}
            state={state} connection={connection} proposal={visible.data} />}
      </>}
    </>}
  </section>
}

import { useState } from 'react'
import type { ChapterAction, ChapterState } from '@/services/chapterExperimentService'
import { CURRENT_SOURCE_CHECK_VERSION, buildSourceReview, citationKey, parseSourceReview, sourceRiskEvidence,
  type SourceRiskDraft } from '@/utils/chapterSourceChecks'

export default function ChapterSourceReview({ state, disabled, submit }: {
  state: ChapterState; disabled: boolean
  submit: (action: ChapterAction, args?: Record<string, unknown>) => void
}) {
  const [raw, setRaw] = useState('')
  const [error, setError] = useState('')
  const [mode, setMode] = useState<'form' | 'advanced'>('form')
  const [drafts, setDrafts] = useState<Record<string, SourceRiskDraft>>({})
  const snapshot = state.snapshot, candidate = snapshot.candidate
  const checks = snapshot.structure_source_checks, current = checks?.current
  const canEnable = !checks && !snapshot.error && !snapshot.generation_outcome
    && snapshot.accepted_chapters < snapshot.chapter_count
    && (!candidate || !!candidate.structure_review_snapshot)
  const ready = !!candidate?.structure_review_snapshot && !snapshot.error
    && !candidate.pending_review_ids.length && !candidate.structure_core.pending_review_ids.length
    && !candidate.structure_core.unresolved.length
  const legacy = current && current.report.version !== CURRENT_SOURCE_CHECK_VERSION
  const editable = !!current && !current.reviewed && !legacy && current.report.risks.length > 0
  const sources = state.source_spans ?? []
  const emptyDraft: SourceRiskDraft = { action: '', reason: '', citationKeys: [], confirmed: false }
  function update(id: string, values: Partial<SourceRiskDraft>) {
    setDrafts(previous => ({ ...previous, [id]: { ...(previous[id] ?? emptyDraft), confirmed: false, ...values } }))
    setError('')
  }
  function submitReview() {
    if (!current || !editable || !ready || disabled) return
    try {
      const review = mode === 'form' ? buildSourceReview(current, sources, drafts) : parseSourceReview(raw, current)
      setError(''); submit('review_source_checks', { review })
    } catch (cause) { setError(cause instanceof Error ? cause.message : '复核格式无效') }
  }
  return <section aria-label="原文风险复核">
    <h3>原文风险检查</h3>
    <p>检查地点变化、时间、人物出现、非唯一别名、身份标签与不确定语气等有限词法风险；未发现风险不等于语义保真通过。不会自动拆场或修改人物，复核不调用模型、不发布产物。</p>
    {!checks && <>
      <p>此运行尚未启用。启用后从当前未接受单元开始生效，不回写以前已接受的单元，也不能自动撤销。</p>
      <button disabled={disabled || !canEnable} onClick={() => submit('enable_source_checks')}>启用原文风险检查</button>
      {!canEnable && <p>当前不在可启用的结构复核边界；不要为启用检查重置旧运行。</p>}
    </>}
    {checks && <p>已启用：从处理单元 {checks.from_unit_index + 1} 起生效。</p>}
    {checks && !current && <p>当前没有待检查的结构候选；这不表示全文检查通过。</p>}
    {current && <>
      <p>{current.reviewed ? '本单元已记录显式复核（不等于完整语义认证）。'
        : current.report.risks.length ? `待复核风险：${current.remaining_risk_ids.length} 项；未完成前禁止继续归属。`
          : '本单元未发现已配置的词法风险；继续归属时服务端保存检查记录。'}</p>
      {legacy && <p role="alert">历史检查版本只供阅读；需要独立后继复核，不能据此继续新调用。</p>}
      {editable && <fieldset disabled={disabled}><legend>复核填写方式</legend>
        <label><input type="radio" name="source-review-mode" checked={mode === 'form'}
          onChange={() => { setMode('form'); setError('') }} />逐项表单</label>
        <label><input type="radio" name="source-review-mode" checked={mode === 'advanced'}
          onChange={() => { setMode('advanced'); setError('') }} />高级 JSON</label>
        <p>两种方式保留各自草稿，不自动互相转换；提交仅使用当前选中的方式。</p>
      </fieldset>}
      {current.report.risks.map((r, index) => {
        const draft = drafts[r.id] ?? emptyDraft
        const evidence = sourceRiskEvidence(r, sources)
        const timeRisk = r.code === 'SCENE_DAY_TRANSITION_REVIEW'
        return <div key={r.id}>
        <h4>片段 {r.scene_index + 1} · {r.code}</h4><p>{r.detail}</p>
        {r.citations.map((c, i) => <p key={i} style={{ whiteSpace: 'pre-wrap' }}>
          {c.span_id} [{c.start}, {c.end})：{c.quote}
        </p>)}
        {editable && mode === 'form' && <fieldset disabled={disabled || !ready}>
          <legend>风险 {index + 1} 的决定</legend>
          {timeRisk ? <p>此项涉及跨日：先修正分场，或切换高级 JSON 提供明确的叙事分层复核；普通表单不能直接放行。</p> : <>
            <label>风险 {index + 1} 处理方式<select aria-label={`风险 ${index + 1} 处理方式`} value={draft.action}
              onChange={e => update(r.id, { action: e.target.value as SourceRiskDraft['action'] })}>
              <option value="">请选择，不默认保留</option>
              <option value="KEEP_WITH_SOURCE">核对原文后保留候选</option>
              <option value="NEEDS_CORRECTION">候选有误，需要先纠错</option>
            </select></label>
            {draft.action === 'NEEDS_CORRECTION' && <p role="status">本项仍阻挡。此选择只保存在当前页面，未修改候选或提交纠错；请先完成结构修正再重新读取。</p>}
            {draft.action === 'KEEP_WITH_SOURCE' && <>
              <label>风险 {index + 1} 保留理由<textarea value={draft.reason} maxLength={2000}
                onChange={e => update(r.id, { reason: e.target.value })} /></label>
              <p>勾选支持这项判断的原文引证（至少一项，不默认勾选）：</p>
              {evidence.map((c, ci) => { const key = citationKey(c); return <label key={key} style={{ display: 'block', whiteSpace: 'pre-wrap' }}>
                <input type="checkbox" aria-label={`风险 ${index + 1} 引证 ${ci + 1}`} checked={draft.citationKeys.includes(key)}
                  onChange={e => update(r.id, { citationKeys: e.target.checked
                    ? [...draft.citationKeys, key] : draft.citationKeys.filter(k => k !== key) })} />
                {c.span_id} [{c.start}, {c.end})：{c.quote}
              </label> })}
              {!evidence.length && <p>缺少可核对的规范化原文或足够长的引证；不能通过普通表单确认。</p>}
              <label><input type="checkbox" checked={draft.confirmed} onChange={e => update(r.id, { confirmed: e.target.checked })} />
                我已核对风险 {index + 1} 的原文，确认所选引证支持保留判断</label>
            </>}
          </>}
        </fieldset>}
      </div> })}
      {!current.reviewed && !!current.report.risks.length && !legacy && <>
        <p>先完成结构纠错和人物确认，再提交来源复核。这里只能根据原文明确保留；若候选确实有错，不能用确认代替修正。</p>
        {mode === 'advanced' && <><p>高级复核 JSON：逐项填写理由、引证和必要的叙事分层条件。生成模板不会提交，空理由不能通过；引证偏移按 Unicode 字符计数。</p>
        <button disabled={disabled || !!raw} onClick={() => setRaw(JSON.stringify({
          context_sha256: current.context_sha256, decisions: current.report.risks.map(r => ({
            risk_id: r.id, action: 'KEEP_WITH_SOURCE', reviewer: 'HUMAN', reason: '', citations: r.citations,
          })),
        }, null, 2))}>填写复核模板</button>
        <label>原文风险复核 JSON<textarea rows={12} style={{ width: '100%' }} value={raw} disabled={disabled}
          onChange={e => { setRaw(e.target.value); setError('') }} /></label></>}
        <button disabled={disabled || !ready || (mode === 'advanced' && !raw.trim())}
          onClick={submitReview}>提交本单元来源复核</button>
        {!ready && <p>请先解决上方结构待确认项；来源复核必须是最后一步结构复核。</p>}
        {error && <p role="alert">{error}</p>}
      </>}
    </>}
  </section>
}

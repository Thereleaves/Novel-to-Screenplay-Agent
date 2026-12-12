import { useEffect, useRef, useState } from 'react'
import ChapterCandidateView from './ChapterCandidateView'
import ChapterQualityView from './ChapterQualityView'
import ChapterProposalView from './ChapterProposalView'
import ChapterSceneMetadataReview from './ChapterSceneMetadataReview'
import ChapterEntityIdentityReview from './ChapterEntityIdentityReview'
import ChapterSceneBeatReview from './ChapterSceneBeatReview'
import ChapterMentionReview from './ChapterMentionReview'
import ChapterLocalReview from './ChapterLocalReview'
import ChapterSourceReview from './ChapterSourceReview'
import ChapterStructureRestatement from './ChapterStructureRestatement'
import ChapterScenePartition from './ChapterScenePartition'
import { CURRENT_SOURCE_CHECK_VERSION } from '@/utils/chapterSourceChecks'
import { readChapterDiagnostic, readChapterState, sendChapterCommand,
  type ChapterAction, type ChapterConnection, type ChapterState } from '@/services/chapterExperimentService'

export default function ChapterWorkbench({ connection, disabled, onBusyChange, initialState, onStateChange }: {
  connection: ChapterConnection; disabled: boolean; onBusyChange: (busy: boolean) => void
  initialState?: ChapterState; onStateChange?: (state: ChapterState) => void
}) {
  const [view, setView] = useState<ChapterState | null>(null)
  const [message, setMessage] = useState('')
  const [consent, setConsent] = useState(false)
  const [retry, setRetry] = useState(false)
  const [decisions, setDecisions] = useState<Record<string, string>>({})
  const [alias, setAlias] = useState('')
  const [aliasTarget, setAliasTarget] = useState('')
  const [speakerTargets, setSpeakerTargets] = useState<Record<string, string>>({})
  const request = useRef<AbortController | null>(null)
  const { project, run, source, native, token } = connection
  useEffect(() => {
    setView(null); setMessage(''); setConsent(false); setRetry(false); setDecisions({})
    setAlias(''); setAliasTarget(''); setSpeakerTargets({})
    return () => request.current?.abort()
  }, [project, run, source, native, token])
  useEffect(() => { if (initialState) setView(initialState) }, [initialState])
  useEffect(() => { if (view) onStateChange?.(view) }, [view, onStateChange])

  async function perform(action?: ChapterAction, args: Record<string, unknown> = {}) {
    if (request.current || disabled) return
    const modelCall = action === 'analyze' || action === 'continue' || action === 'generate'
    if (action && (!view || (modelCall && (!consent || (view.snapshot.error && !retry))))) return
    const controller = new AbortController()
    request.current = controller
    onBusyChange(true); setMessage(''); setConsent(false)
    try {
      if (!action) {
        const [state, diagnostic] = await Promise.all([
          readChapterState(connection, controller.signal), readChapterDiagnostic(connection, controller.signal),
        ])
        if (diagnostic.revision !== state.revision || diagnostic.execution_state !== 'IDLE') {
          throw new Error('运行被占用或读取时版本发生变化，请核对后重新读取；不会自动抢占。')
        }
        if (!controller.signal.aborted) setView(state)
      } else if (view) {
        const reply = await sendChapterCommand(connection, {
          request_id: crypto.randomUUID(), source_sha256: source, expected_revision: view.revision,
          action, arguments: modelCall ? { ...args, retry } : args,
        }, controller.signal)
        const needsBindings = reply.snapshot.candidate?.story_structure && !reply.snapshot.candidate.structure_review_snapshot
        const acceptedAll = action === 'accept' && reply.snapshot.accepted_chapters === reply.snapshot.chapter_count
          && !!reply.snapshot.structure_source_checks
        const generated = action === 'generate' || needsBindings || acceptedAll ? await readChapterState(connection, controller.signal) : null
        if (generated && generated.revision !== reply.revision) throw new Error('结果版本变化，请重新读取。')
        if (!controller.signal.aborted) {
          setView(generated ?? { ...reply, source_spans: view.source_spans })
          setMessage(reply.status === 'SUCCEEDED' ? '本次操作已保存；未自动推进下一步。'
            : `本次操作状态：${reply.status}。请核对下方状态；未自动重试。`)
        }
      }
      if (!controller.signal.aborted) {
        setDecisions({}); setRetry(false); setAlias(''); setAliasTarget(''); setSpeakerTargets({})
      }
    } catch (cause) {
      if (!controller.signal.aborted) {
        setView(null)
        setMessage(cause instanceof Error ? cause.message : '结果不确定，请重新读取核对。')
      }
    } finally {
      request.current = null
      onBusyChange(false)
    }
  }

  const snapshot = view?.snapshot
  const units = snapshot?.analysis_units
  const currentUnit = units?.current_unit_index != null ? units.units[units.current_unit_index] : null
  const candidate = snapshot?.candidate
  const story = candidate?.story_structure
  const core = candidate?.structure_core
  const structurePaused = !!candidate?.structure_review_snapshot
  const sourceCheck = snapshot?.structure_source_checks?.current
  const sourceBlocked = !!sourceCheck && (sourceCheck.remaining_risk_ids.length > 0
    || sourceCheck.report.version !== CURRENT_SOURCE_CHECK_VERSION)
  const blocked = !!candidate && (candidate.pending_review_ids.length > 0
    || !!core?.pending_review_ids.length || !!core?.unresolved.length || structurePaused || sourceBlocked)
  const locked = !!view?.local_review?.profile_locked
  const characters = story?.characters ?? []
  const reuse = Object.values(decisions).filter(id => id && id !== '__NEW__')
  const identity = snapshot?.entity_identity_reviews?.find(r => r.unit_index ===
    (units?.accepted_units ?? snapshot.accepted_chapters))?.receipt.decision
  const mappingReady = !!story && characters.every(c => !!decisions[c.id]) && new Set(reuse).size === reuse.length
    && (!identity || decisions[identity.local_character_id] === (identity.target_character_id ?? '__NEW__'))
  const modelEnabled = !disabled && consent && (!snapshot?.error || retry)

  return <section aria-label="章节操作工作台">
    <h2>{connection.native ? '逐单元分析与复核' : '分析与复核（实验）'}</h2>
    <p>读取操作状态后才可推进。模型分析可能计费；每次仅执行一章/一个处理单元或当前归属阶段，不自动连续生成。</p>
    <button disabled={disabled} onClick={() => { void perform() }}>读取操作状态</button>
    {message && <p role="status">{message}</p>}
    {snapshot && <>
      <p>操作版本：{view?.revision}；已接受 {snapshot.accepted_chapters} / {snapshot.chapter_count} 章</p>
      {units && <section aria-label="章内分段计划">
        <p>已接受处理单元 {units.accepted_units} / {units.units.length}；原始章节数不因分段增加。</p>
        {currentUnit && <p>当前：原第 {currentUnit.chapter_index + 1} 章，第 {currentUnit.part_index + 1} / {currentUnit.part_count} 段</p>}
        <p>段落批次不等于语义场景；本单元仍须独立复核和明确人物对应，不能把前文背景当作本段证据。</p>
        <details><summary>查看分段范围</summary>{units.units.map(unit => <p key={unit.chapter_id}>
          原第 {unit.chapter_index + 1} 章 · 第 {unit.part_index + 1}/{unit.part_count} 段 · {unit.normalized_chars} 字符：
          {unit.source_span_ids.join('，')}
        </p>)}</details>
        {currentUnit && <details><summary>核对当前处理单元原文</summary>
          {view?.source_spans?.filter(span => currentUnit.source_span_ids.includes(span.id)).map(span =>
            <p key={span.id} style={{ whiteSpace: 'pre-wrap' }}>{span.id}：{span.original_text}</p>)}
        </details>}
      </section>}
      {snapshot.error && <p role="alert">失败记录：{snapshot.error}。模型重试须重新确认。</p>}
      {view && <ChapterSourceReview key={`source-review:${project}:${run}:${source}:${view.revision}`} state={view} disabled={disabled}
        submit={(action, args) => { void perform(action, args) }} />}
      <label><input type="checkbox" checked={consent} disabled={disabled}
        onChange={event => setConsent(event.target.checked)} />我同意本次模型分析可能产生费用</label>
      {snapshot.error && <label><input type="checkbox" checked={retry} disabled={disabled}
        onChange={event => setRetry(event.target.checked)} />明确重试失败阶段</label>}
      {!candidate && snapshot.accepted_chapters < snapshot.chapter_count &&
        <button disabled={!modelEnabled} onClick={() => { void perform('analyze') }}>{units ? '分析下一单元' : '分析下一章'}</button>}
      {structurePaused && <>
        <h3>结构复核</h3>
        {view && <ChapterMentionReview key={`mention:${view.revision}`} state={view} disabled={disabled}
          submit={args => { void perform('review_structure', args) }} />}
        {view && <ChapterScenePartition key={`partition:${project}:${run}:${source}:${view.revision}`} state={view} disabled={disabled}
          submit={args => { void perform('review_scene_partition', args) }} />}
        {view && <ChapterStructureRestatement key={`restatement:${project}:${run}:${source}:${view.revision}`} state={view} disabled={disabled}
          submit={args => { void perform('review_scene_partition', args) }} />}
        {core?.unresolved.map((item, index) => <p key={index}>未解决：{item.kind} · {item.mention}</p>)}
        <p>请查看候选与原文信息后逐项确认。不支持的冲突仍会阻挡。</p>
        {view && <ChapterEntityIdentityReview key={view.revision} state={view} disabled={disabled}
          submit={args => { void perform('review_entity_identity', args) }} />}
        {candidate?.pending_review_ids.map(id => <button key={id} disabled={disabled || !!core?.unresolved.length}
          onClick={() => { void perform('review_structure', { review_id: id }) }}>确认结构项 {id}</button>)}
        {core?.unresolved.some(item => item.kind === 'ALIAS_CONFLICT') && <div>
          <label>冲突别名<input disabled={disabled} value={alias} onChange={e => setAlias(e.target.value)} /></label>
          <label>别名所属人物<select disabled={disabled} value={aliasTarget} onChange={e => setAliasTarget(e.target.value)}>
            <option value="">请选择</option>{characters.map(c => <option key={c.id} value={c.id}>{c.canonical_name} ({c.id})</option>)}
          </select></label>
          <button disabled={disabled || !alias.trim() || !aliasTarget} onClick={() => {
            void perform('review_structure', { alias, target_character_id: aliasTarget })
          }}>确认别名归属</button>
        </div>}
        <button disabled={!modelEnabled || sourceBlocked || !!core?.pending_review_ids.length || !!core?.unresolved.length}
          onClick={() => { void perform('continue') }}>继续台词归属</button>
      </>}
      {candidate && !structurePaused && <>
        <h3>台词复核</h3>
        {view && <ChapterLocalReview key={`local:${view.revision}`} state={view} disabled={disabled}
          submit={(action, args) => { void perform(action, args) }} />}
        {!locked && story?.dialogues.map(line =>
          <details key={line.id} open={candidate.pending_review_ids.includes(line.id)}>
            <summary>{candidate.pending_review_ids.includes(line.id) ? '待确认' : '已归属，可纠错'} ·
              {characters.find(c => c.id === line.speaker_id)?.canonical_name ?? line.speaker_type} · {line.text}</summary>
            <p>当前说话人：{line.speaker_id ?? line.speaker_type}</p>
            {line.source_span_ids?.map(id => <p key={id}>{id} · {view?.source_spans?.find(s => s.id === id)?.normalized_text}</p>)}
            {candidate.pending_review_ids.includes(line.id) &&
            <button disabled={disabled || line.speaker_type === 'UNKNOWN'} onClick={() => {
              void perform('review_dialogue', { review_id: line.id, decision_id: crypto.randomUUID(),
                expected_speaker_id: line.speaker_id })
            }}>确认当前归属 {line.id}</button>}
            <label>改派说话人<select aria-label={`改派说话人 ${line.id}`} disabled={disabled}
              value={speakerTargets[line.id] ?? ''} onChange={e => setSpeakerTargets({ ...speakerTargets, [line.id]: e.target.value })}>
              <option value="">请选择明确人物</option>{characters.filter(c => c.id !== line.speaker_id &&
                (story.scenes?.find(s => s.id === line.scene_id)?.cast_ids?.includes(c.id) ?? true)).map(c =>
                <option key={c.id} value={c.id}>{c.canonical_name} ({c.id})</option>)}
            </select></label>
            <button disabled={disabled || !speakerTargets[line.id]} onClick={() => {
              const decision = crypto.randomUUID()
              void perform('review_dialogue', { review_id: line.id, decision_id: decision,
                expected_speaker_id: line.speaker_id, correction: {
                  id: decision, project_id: project, type: 'REASSIGN_SPEAKER', scope: 'DIALOGUE',
                  affected_ids: [line.id], created_by: 'experimental-ui', version: 1,
                  payload: { dialogue_line_id: line.id, from_character_id: line.speaker_id,
                    to_character_id: speakerTargets[line.id] },
                } })
            }}>确认改派 {line.id}</button>
            {line.speaker_type === 'UNKNOWN' && <p>归属未知，不能直接确认；请改派给本场人物，或核对原文后改为叙述或内心话。本场人物范围仍由服务端校验。</p>}
          </details>)}
        {view && !locked && <ChapterSceneMetadataReview key={view.revision} state={view} disabled={disabled || blocked}
          submit={args => { void perform('review_scene_metadata', args) }} />}
        <h3>跨章人物对应</h3>
        <p>每个人物必须明确选择新建或复用；不按同名自动合并，不允许多个当前候选人物复用同一人物。</p>
        {characters.map(c => <label key={c.id} style={{ display: 'block' }}>{c.canonical_name} ({c.id})
          <select aria-label={`人物映射 ${c.id}`} disabled={disabled} value={decisions[c.id] ?? ''}
            onChange={e => setDecisions({ ...decisions, [c.id]: e.target.value })}>
            <option value="">请选择，不自动匹配</option>
            <option value="__NEW__" disabled={identity?.local_character_id === c.id && !!identity.target_character_id}>明确新建人物</option>
            {snapshot.accepted_structure.characters.map(known =>
              <option key={known.id} value={known.id}
                disabled={identity?.local_character_id === c.id && identity.target_character_id !== known.id}>
                复用：{known.canonical_name} ({known.id})</option>)}
          </select>
        </label>)}
        <button disabled={disabled || blocked || !mappingReady} onClick={() => {
          void perform('accept', { decisions: Object.fromEntries(characters.map(c =>
            [c.id, decisions[c.id] === '__NEW__' ? null : decisions[c.id]])) })
        }}>{units ? '接受本单元及人物映射' : '接受本章及人物映射'}</button>
        {blocked && <p>{units ? '仍有未完成复核，禁止接受本单元。' : '仍有未完成复核，禁止接受本章。'}</p>}
      </>}
      {candidate && <details><summary>{units ? '查看本单元候选与结构复核原始信息' : '查看本章候选与结构复核原始信息'}</summary>
        <pre style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{JSON.stringify(candidate, null, 2)}</pre>
      </details>}
      <details><summary>核对已保存原文</summary>{view?.source_spans?.map(span =>
        <p key={span.id} style={{ whiteSpace: 'pre-wrap' }}>{span.id}：{span.original_text}</p>)}</details>
      {!!snapshot.entity_identity_reviews?.length && <details><summary>人物身份复核记录</summary>
        <p>以下是操作者的明确判断，不是自动身份认证；后续映射须使用已复核目标。</p>
        {snapshot.entity_identity_reviews.map(r => <p key={r.unit_index}>
          单元 {r.unit_index + 1}：{r.receipt.decision.local_character_id} → {r.receipt.decision.target_character_id ?? '确认新建'}；
          {r.receipt.decision.reason}；{r.receipt.decision.citations.map(c => `${c.span_id}「${c.quote}」`).join('；')}
        </p>)}
      </details>}
      {!!snapshot.scene_metadata_reviews?.length && <details><summary>场景信息复核记录</summary>
        {snapshot.scene_metadata_reviews.map((item, index) => <p key={index}>
          单元 {item.unit_index + 1} · {item.decision.scene_id} · {item.decision.field}：
          {Array.isArray(item.before_value) ? item.before_value.join('、') || '无' : item.before_value ?? '未知'} →
          {Array.isArray(item.decision.value) ? item.decision.value.join('、') || '无' : item.decision.value ?? '未知'}；理由：{item.decision.reason}；
          {item.decision.field === 'cast_ids' ? `复核者：${item.decision.reviewer}（非自动语义认证）；`
            : item.decision.continuation_scene_id ? `续场依据：${item.decision.continuation_scene_id}；` : ''}
          {item.decision.citations.map(c => `${c.span_id}「${c.quote}」`).join('；')}
        </p>)}
      </details>}
      {snapshot.accepted_chapters === snapshot.chapter_count && <>
        {view && <ChapterSceneBeatReview key={view.revision} state={view} disabled={disabled}
          submit={args => { void perform('review_scene_beat', args) }} />}
        {!!snapshot.scene_beat_reviews?.length && <details><summary>场景要点复核记录</summary>
          {snapshot.scene_beat_reviews.map((r, i) => <p key={i}>
            {r.decision.scene_id} · 要点 {r.decision.beat_index + 1}：{r.decision.before} → {r.decision.quote}；
            依据：{r.decision.span_id}；理由：{r.decision.reason}
          </p>)}
        </details>}
        <h3>多章剧本候选</h3>
        {!snapshot.generation_outcome && <p>全部章节已接受；尚未生成或发布剧本。</p>}
        <p>生成会逐场调用模型；内部场景保存不等于完整候选或正式发布。输入、格式和模型配置相同时，
          显式重试先重新校验并复用已保存场景；配置变化或旧版本没有检查点时可能全部重做。</p>
        {view?.required_generation_reviews && <p>生成时将沿用已复核的叙述时间标注，共 {Object.keys(view.required_generation_reviews).length} 场。</p>}
        {view?.generation_result?.failed_scene_id && <p role="alert">生成停在 {view.generation_result.failed_scene_id}（{view.generation_result.error_code}）。核对后可再次点击生成。</p>}
        {view?.generation_progress && <p role="status">
          {view.generation_progress.profile_known
            ? `匹配当前配置的内部场景：${view.generation_progress.cached_scene_count} / ${view.generation_progress.total_scene_count}；续跑前仍须重新校验。`
            : '无法确认模型配置身份，不复用历史场景。'}
          {' '}失败时不开放半套新剧本下载；进程占用不明时须先由操作者核对，不自动解除或重试。
        </p>}
        {snapshot.generation_outcome !== 'READY_CANDIDATE' && <button disabled={!modelEnabled || !!candidate}
          onClick={() => { void perform('generate', { target_format: 'short_drama',
            ...(view?.required_generation_reviews ? { narrative_reviews: view.required_generation_reviews } : {}) }) }}>生成全部场景候选（短剧）</button>}
        {snapshot.generation_outcome === 'READY_CANDIDATE' && <>
          <p>候选已生成并保存；未正式发布。可刷新后重新读取。</p>
          {view && !connection.native && <ChapterCandidateView state={view} />}
          {view && !connection.native && <ChapterQualityView state={view} connection={connection} />}
          {view && !connection.native && <ChapterProposalView state={view} connection={connection} />}
          {connection.native && <p>请从左侧“完整剧本”“角色本”阅读和导出已保存的全文候选。</p>}
          <details><summary>查看剧本、角色本和校验报告</summary>
            <pre style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{JSON.stringify(view?.generation_result?.candidate, null, 2)}</pre>
          </details>
        </>}
      </>}
    </>}
  </section>
}

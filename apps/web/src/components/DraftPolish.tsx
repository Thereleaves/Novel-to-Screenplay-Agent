import { useState } from 'react'
import { Alert, Button, Card, Checkbox, Collapse, Popconfirm, Segmented, Select, Space, Spin, Tag, Typography } from 'antd'
import { dimensions as labels } from '@/utils/chapterQuality'
import './DraftPolish.css'

type Evidence = { line_id: string; quote: string }
type Feedback = { reason: string; evidence: Evidence[] }
type Rating = Feedback & { score: number | null; suggestion: string }
type Report = {
  dimensions: Record<string, Rating>
  constraints: Record<string, Feedback & { result: 'PASS' | 'FAIL' | 'UNCERTAIN' }>
  gate: 'BLOCKED' | 'NEEDS_REVIEW' | 'AWAITING_HUMAN_CONFIRMATION'
}
type Block = { id: string; text: string; speaker: string; kind: string; source_ids: string[] }
type Scene = { title: string; blocks: Block[] }
type Span = { id: string; paragraph_index: number; original_text: string }
type LineRating = {
  scores: Record<string, number | null>
  checks: Record<string, 'PASS' | 'FAIL' | 'UNCERTAIN'>
  reason: string
}
type Edit = { line_id: string; speaker: string; before: string; after: string; reason: string }
type LineEdit = Edit & { state?: string; review_allowed?: boolean }
type LineResult = {
  mode: 'lines'; id: string; state: string; reason?: string; protected: string[]
  before: { lines: Record<string, LineRating> }; after?: { lines: Record<string, LineRating> }
  edits: LineEdit[]; legacy?: Result; review_allowed?: never
}
type Result = {
  mode?: 'scene'
  id: string; state: string; before?: Report; after?: Report; reason?: string; review_allowed?: boolean
  edits: Edit[]
}
export type Polish = {
  status: 'RUNNING' | 'DONE' | 'FAILED'; error?: string; queue: number[]; current: number | null
  results: Record<string, Result | LineResult>
}
type Props = {
  scenes: Scene[]; spans: Span[]; job?: Polish; busy: boolean; lastRead: string
  submit: (path: string, body: Record<string, unknown>) => Promise<void>
}
const states: Record<string, string> = {
  SCORING: '原稿评分中', REWRITING: '按评语改写中', RESCORING: '优化稿复评中',
  PROPOSED: '等待你选择', UNCHANGED: '保留原稿', BLOCKED: '不能采用', FAILED: '未完成',
  KEPT: '已保留原稿', APPLIED: '已采用优化稿',
}
const complete = (r?: Result | LineResult) => r?.mode === 'lines' && ['UNCHANGED', 'PROPOSED', 'BLOCKED', 'KEPT', 'APPLIED'].includes(r.state)

function total(report?: Report) {
  if (!report) return null
  let sum = 0
  for (const key of Object.keys(labels)) {
    const score = report.dimensions[key]?.score
    if (score == null) return null
    sum += score
  }
  return sum
}

function explanation(item: Feedback, scene: Scene) {
  return <div>
    <div>{item.reason}</div>
    <Typography.Text type="secondary">{item.evidence.map(e =>
      (scene.blocks.find(b => b.id === e.line_id)?.speaker || '') + '“' + e.quote + '”'
    ).join('、')}</Typography.Text>
  </div>
}

function constraints(report: Report, scene: Scene) {
  return Object.entries(report.constraints).map(([key, value]) => <div key={key} className="dq-check">
    <Tag color={value.result === 'PASS' ? 'green' : value.result === 'FAIL' ? 'red' : 'orange'}>
      {{ PASS: '通过', FAIL: '未通过', UNCERTAIN: '不确定' }[value.result]}
    </Tag><strong>{key}</strong>
    {explanation(value, scene)}
  </div>)
}

function Comparison({ row, scene, spans, number, disabled, submit }: {
  row: Result; scene: Scene; spans: Span[]; number: number; disabled: boolean; submit: Props['submit']
}) {
  const [checked, setChecked] = useState(false)
  const { before, after } = row
  const [riskChecked, setRiskChecked] = useState(false)
  const originalScore = total(before), revisedScore = total(after)
  const needsReview = row.state === 'BLOCKED' && !!row.review_allowed
  const canApply = row.state === 'PROPOSED' || needsReview
  const decide = (choice: 'accept' | 'keep' | 'restore') => submit('/decision', {
    scene: number, result_id: row.id, choice, checked: choice === 'accept' && checked,
    ...(choice === 'accept' && needsReview && { risk_acknowledged: riskChecked }),
  })
  const pending = row.state === 'PROPOSED' || row.state === 'BLOCKED'
  const problems = (report?: Report) => !report ? [] : Object.entries(report.constraints)
    .filter(([, v]) => v.result !== 'PASS').map(([name, v]) => name + '（' + (v.result === 'FAIL' ? '未通过' : '不确定') + '）')
  const dropped = Object.keys(labels).filter(k => {
    const a = before?.dimensions[k].score, b = after?.dimensions[k].score
    return a != null && b != null && b < a
  })
  return <div className="dq-result">
    {row.reason && <Alert type={row.state === 'UNCHANGED' ? 'info' : 'warning'} message={row.reason} showIcon />}
    {after && problems(after).length > 0 &&
      <Alert type="warning" showIcon message={'优化稿需核对 · ' + problems(after).join('、')} />}
    {dropped.length > 0 && <Alert showIcon type="warning" message={'复评分数下降，请先检查 ' + dropped.map(k => labels[k]).join('、')} />}
    {pending && <section aria-label="选择本场版本" className="dq-actions">
      {canApply && <Checkbox disabled={disabled} checked={checked} onChange={e => setChecked(e.target.checked)}>
        我已核对原文、说话人、关键对白及两版评分理由，确认本场所有修改
      </Checkbox>}
      {needsReview && <Checkbox disabled={disabled} checked={riskChecked} onChange={e => setRiskChecked(e.target.checked)}>
        我已逐项核对上面的保真风险，仍决定采用优化稿
      </Checkbox>}
      <Space wrap>
        <Button type="primary" disabled={disabled || !checked || !canApply || (needsReview && !riskChecked)}
          onClick={() => void decide('accept')}>采用本场优化稿</Button>
        <Button disabled={disabled} onClick={() => void decide('keep')}>保留原稿</Button>
        {canApply && <Typography.Text type="secondary">采用后可在这里恢复原稿。</Typography.Text>}
      </Space>
    </section>}
    {row.state === 'APPLIED' && <div className="dq-actions">
      <Typography.Text type="success">已同步到完整剧本、角色本及后续导出。两版台词均已保留。</Typography.Text>
      <Popconfirm title={'恢复第 ' + number + ' 场原稿？'} description="仅撤回本次采用的台词修改，保留两版对比和评分。"
        okText="确认恢复" cancelText="取消" disabled={disabled} onConfirm={() => decide('restore')}>
        <Button disabled={disabled}>恢复本场原稿</Button>
      </Popconfirm>
    </div>}
    {before && <>
      <table className="dq-table">
        <thead><tr><th>整场评分 · 每项 5 分</th><th>原稿</th>{after && <><th>优化稿</th><th>变化</th></>}</tr></thead>
        <tbody>{Object.entries(labels).map(([key, name]) => {
          const first = before.dimensions[key].score, second = after?.dimensions[key].score
          const delta = first != null && second != null ? second - first : null
          return <tr key={key}><td>{name}</td><td>{first ?? '未评分'}</td>{after && <>
            <td>{second ?? '未评分'}</td><td style={{ color: !delta ? undefined : delta > 0 ? '#73d8ab' : '#ffab87' }}>
              {delta == null ? '—' : delta > 0 ? '+' + delta : delta === 0 ? '持平' : delta}
            </td></>}</tr>
        })}</tbody>
        {originalScore != null && revisedScore != null && <tfoot>
          <tr><th>五项总分 · 满分 25 分</th><th>{originalScore}</th><th>{revisedScore}</th>
            <th>{revisedScore > originalScore ? '+' : ''}{revisedScore - originalScore}</th></tr>
        </tfoot>}
      </table>
      {problems(before).length > 0 && <Alert type="warning" showIcon message={'原稿需核对 · ' + problems(before).join('、')} />}
      {row.edits.map(edit => {
        const block = scene.blocks.find(b => b.id === edit.line_id)
        return <section className="dq-edit" key={edit.line_id}>
          <strong>{edit.speaker}</strong>
          <div className="dq-pair"><div><small>原稿</small>{edit.before}</div>
            <div><small>优化稿</small>{edit.after}</div></div>
          <p>修改理由 · {edit.reason}</p>
          <details><summary>查看小说原段和上下文</summary>
            {spans.map((s, i) => {
              const near = spans.slice(Math.max(0, i - 1), i + 2).some(item => block?.source_ids.includes(item.id))
              return near && <p key={s.id}><Tag color={block?.source_ids.includes(s.id) ? 'blue' : undefined}>第 {s.paragraph_index + 1} 段</Tag>{s.original_text}</p>
            })}
          </details>
        </section>
      })}
      <details><summary>五项评分理由、引用与建议</summary>
        {Object.entries(labels).map(([k, name]) => <div key={k} className="dq-check">
          <strong>{name}</strong>
          {[before, after].map((report, i) => report && <div key={i}>
            <Tag>{i ? '优化稿' : '原稿'} · {report.dimensions[k].score ?? '未评分'}</Tag>
            {explanation(report.dimensions[k], scene)}
            <p>建议 · {report.dimensions[k].suggestion}</p>
          </div>)}
        </div>)}
      </details>
      <details><summary>事实、人物归属和关键对白等五项检查</summary>
        <h4>原稿</h4>{constraints(before, scene)}
        {after && <><h4>优化稿</h4>{constraints(after, scene)}</>}
      </details>
    </>}
  </div>
}

function low(rating?: LineRating) {
  return !!rating && Object.values(rating.scores).some(score => score != null && score <= 3)
}

function lineTotal(rating?: LineRating) {
  if (!rating) return null
  let sum = 0
  for (const key of Object.keys(labels)) {
    const value = rating.scores[key]
    if (value == null) return null
    sum += value
  }
  return sum
}

export function DialogueMark({ row, id }: { row?: Polish['results'][string]; id: string }) {
  if (row?.mode !== 'lines') return null
  const applied = row.edits.some(edit => edit.line_id === id && edit.state === 'APPLIED')
  const rating = applied ? row.after?.lines[id] : row.before.lines[id]
  if (!rating) return <Tag>待补评</Tag>
  const sum = lineTotal(rating)
  const label = sum == null ? '部分分项有分' : sum + '/25'
  const detail = Object.entries(labels).map(([k, name]) => name + ' ' + (rating.scores[k] ?? '—')).join(' · ')
  return <Tag color={low(rating) ? 'orange' : 'blue'} title={detail + '。' + rating.reason}>
    {applied ? 'AI 复评 ' : 'AI 评分 '}{label}{low(rating) ? ' · 低分' : ''}
  </Tag>
}

function risks(rating: LineRating) {
  return Object.entries(rating.checks).filter(([, result]) => result !== 'PASS')
    .map(([name, result]) => name + (result === 'FAIL' ? '（未通过）' : '（不确定）')).join('、')
}

function LineDecision({ edit, row, number, disabled, submit }: {
  edit: LineEdit; row: LineResult; number: number; disabled: boolean; submit: Props['submit']
}) {
  const [checked, setChecked] = useState(false)
  const [ack, setAck] = useState(false)
  const decide = (choice: 'accept' | 'keep' | 'restore') => submit('/decision', {
    scene: number, result_id: row.id, line_id: edit.line_id, choice, checked: choice === 'accept' && checked,
    ...(choice === 'accept' && edit.review_allowed && { risk_acknowledged: ack }),
  })
  if (!edit.state) return <Tag>等待复评完成</Tag>
  if (edit.state === 'KEPT') return <Tag>已保留原句</Tag>
  if (edit.state === 'APPLIED') return <Space>
    <Tag color="green">已采用 · 剧本和角色本已同步</Tag>
    <Popconfirm title="恢复这句原稿？" okText="确认恢复" cancelText="取消" disabled={disabled}
      onConfirm={() => decide('restore')}>
      <Button disabled={disabled}>恢复原句</Button>
    </Popconfirm>
  </Space>
  if (edit.state === 'BLOCKED' && !edit.review_allowed) {
    return <Typography.Text type="warning">复评未改善或依据不足，保留原句。</Typography.Text>
  }
  return <div className="dq-actions">
    <Checkbox disabled={disabled} checked={checked} onChange={e => setChecked(e.target.checked)}>
      我已核对原文、说话人和上下句，确认这句修改
    </Checkbox>
    {edit.review_allowed && <Checkbox disabled={disabled} checked={ack} onChange={e => setAck(e.target.checked)}>
      我已核对复评中的保真风险，仍决定采用
    </Checkbox>}
    <Space wrap>
      <Button type="primary" disabled={disabled || !checked || (!!edit.review_allowed && !ack)}
        onClick={() => void decide('accept')}>采用这句</Button>
      <Button disabled={disabled} onClick={() => void decide('keep')}>保留原句</Button>
    </Space>
  </div>
}

function LineComparison({ row, scene, spans, number, disabled, submit }: {
  row: LineResult; scene: Scene; spans: Span[]; number: number; disabled: boolean; submit: Props['submit']
}) {
  const [filter, setFilter] = useState('all')
  const lines = scene.blocks.filter(b => b.kind === 'dialogue')
  const ratings = row.before.lines
  const edits = new Map(row.edits.map(e => [e.line_id, e]))
  const lows = lines.filter(b => low(ratings[b.id]))
  const locked = lows.filter(b => row.protected.includes(b.id))
  return <div className="dq-result">
    {row.reason && <Alert type="warning" showIcon message={row.reason} />}
    <Space wrap>
      <Segmented aria-label="筛选台词" value={filter} onChange={setFilter} options={[
        { label: '全部 ' + lines.length, value: 'all' },
        { label: '低分 ' + lows.length, value: 'low' },
        { label: '改写 ' + edits.size, value: 'edits' },
      ]} />
      <Typography.Text type="secondary">每项满分 5 分 · 橙色为 3 分及以下 · “—” 表示依据不足</Typography.Text>
    </Space>
    {!!locked.length && <Typography.Text type="secondary">{locked.length} 句低分台词受保护，已标出供人工核对。</Typography.Text>}
    {((filter === 'low' && !lows.length) || (filter === 'edits' && !edits.size)) &&
      <Typography.Text type="secondary">当前没有符合筛选条件的台词。</Typography.Text>}
    {lines.map((block, i) => {
      const key = block.id, before = ratings[key], after = row.after?.lines[key], edit = edits.get(key)
      if ((filter === 'low' && !low(before)) || (filter === 'edits' && !edit)) return null
      const protectedLine = row.protected.includes(key)
      const original = lineTotal(before), revised = lineTotal(after)
      return <section key={key} className={'dq-line' + (low(before) ? ' dq-low' : '')}>
        <Space wrap>
          <strong>第 {i + 1} 句 · {block.speaker}</strong>
          {original != null && <span className="dq-total">{original}{revised != null && ' → ' + revised} / 25</span>}
          {low(before) && <Tag color="orange">低分</Tag>}
          {protectedLine && <Tag>受保护</Tag>}
          {!before && <Tag>{row.state === 'FAILED' ? '待补评' : '待评分'}</Tag>}
          {low(before) && !protectedLine && !edit && complete(row) && <Tag>无合适改法，保留原句</Tag>}
        </Space>
        {edit ? <div className="dq-pair">
          <div><small>原稿</small>{edit.before}</div><div><small>优化稿</small>{edit.after}</div>
        </div> : <div className="dq-spoken">{block.text}</div>}
        {before && <>
          <div className="dq-marks">{Object.entries(labels).map(([k, name]) => {
            const a = before.scores[k], b = after?.scores[k]
            return <span key={k} className={a != null && a <= 3 ? 'dq-weak' : ''}>
              {name} <b>{a ?? '—'}</b>{after && <b className={a != null && b != null && b < a ? 'dq-drop' : ''}> → {b ?? '—'}</b>}
            </span>
          })}</div>
          <div>{edit ? '初评' : '评分依据'} · {before.reason}</div>
          {risks(before) && <Typography.Text type="warning">原句需核对 · {risks(before)}</Typography.Text>}
          {edit && <div>修改理由 · {edit.reason}</div>}
          {after && <div>复评 · {after.reason}</div>}
          {after && risks(after) && <Typography.Text type="warning">复评需核对 · {risks(after)}</Typography.Text>}
          <details>
            <summary>查看原文及保真检查</summary>
            {Object.entries(before.checks).map(([name, result]) => {
              const tag = (v: string) => v === 'PASS' ? '通过' : v === 'FAIL' ? '未通过' : '不确定'
              return <div key={name}>{name} · {tag(result)}{after && ' → ' + tag(after.checks[name])}</div>
            })}
            {spans.map((s, j) => spans.slice(Math.max(0, j - 1), j + 2).some(t => block.source_ids.includes(t.id)) &&
              <p key={s.id}><Tag color={block.source_ids.includes(s.id) ? 'blue' : undefined}>第 {s.paragraph_index + 1} 段</Tag>{s.original_text}</p>)}
          </details>
          {edit && <LineDecision key={edit.state} {...{ row, edit, number, submit, disabled }} />}
        </>}
      </section>
    })}
    {row.legacy && <details><summary>查看此前采用的整场版本与恢复选项</summary>
      <Comparison row={row.legacy} {...{ scene, spans, number, disabled, submit }} />
    </details>}
  </div>
}

export default function DraftPolish({ scenes, spans, job, busy, lastRead, submit }: Props) {
  const [selection, setSelection] = useState(0)
  const [consent, setConsent] = useState(false)
  const running = job?.status === 'RUNNING'
  const results = job?.results ?? {}
  const counts = scenes.map(scene => scene.blocks.filter(b => b.kind === 'dialogue').length)
  const options = scenes.map((scene, i) => ({ value: i + 1, label: '第 ' + (i + 1) + ' 场 · ' + scene.title }))
    .filter(o => counts[o.value - 1] && !complete(results[o.value]))
  const scope = options.some(o => o.value === selection) ? selection : 0
  const count = scope ? 1 : options.length
  const current = job?.current
  const rows = Object.entries(results).filter(([n, r]) => scenes[Number(n) - 1] && (r.before || r.reason))
  const all = rows.flatMap(([, row]) => row.mode === 'lines' ? Object.values(row.before.lines) : [])
  const lockedLow = rows.reduce((sum, [, row]) => sum + (row.mode === 'lines'
    ? row.protected.filter(key => low(row.before.lines[key])).length : 0), 0)
  const totalLines = counts.reduce((a, b) => a + b, 0)
  const lowCount = all.filter(low).length
  const suggestions = rows.flatMap(([, row]) => row.mode === 'lines' ? row.edits : [])
  return <Card title="AI 台词评分与优化" extra={<Tag color="blue">逐句评分</Tag>}>
    <div className="dq-result">
      <Space wrap className="dq-stats">
        <strong>已评 {all.length}/{totalLines} 句</strong>
        <span>低分 {lowCount} 句</span>
        <span>改写 {suggestions.length} 句</span>
        <span>已采用 {suggestions.filter(e => e.state === 'APPLIED').length} 句</span>
      </Space>
      <Typography.Text type="secondary">每条发言独立评分。任一项 ≤ 3 分时尝试改写并复评，只改你确认的句子。原文直引和已复核台词只评分。</Typography.Text>
      {lowCount > 0 && lockedLow === lowCount && !running && <Typography.Text type="secondary">
        {lockedLow} 句低分台词均受保护，已保留原句。展开标有低分的场次可查看原因。
      </Typography.Text>}
      {!job && totalLines > 0 && <Typography.Text>本初稿尚未评分。勾选额度确认后可直接评分，无需重新生成剧本。</Typography.Text>}
      {rows.some(([, r]) => r.mode !== 'lines') &&
        <Typography.Text type="secondary">旧版整场报告未计入逐句统计。开始逐句评分后将更新所选场次的报告，保留剧本原稿。</Typography.Text>}
      {job?.error && <Alert showIcon type="warning" message={job.error} />}
      {running ? <div role="status"><Space wrap><Spin size="small" />
        <strong>第 {current} 场 · {states[results[current ?? 0]?.state] || '准备评分'}</strong>
        本轮完成 {job.queue.filter(n => complete(results[n])).length}/{job.queue.length} 场
        <Typography.Text type="secondary">最近读取进度 {lastRead}</Typography.Text></Space>
        <p>刷新后可继续查看进度。评分期间可以导出当前剧本，结束后再选择台词。</p></div>
        : count > 0 ? <Space direction="vertical" style={{ width: '100%' }}>
          <Select style={{ width: '100%', maxWidth: 430 }} aria-label="评分场次" value={scope} disabled={busy}
            options={[{ value: 0, label: '全部待评场次（' + options.length + ' 场）' }, ...options]}
            onChange={v => { setSelection(v); setConsent(false) }} />
          <Checkbox disabled={busy} checked={consent} onChange={e => setConsent(e.target.checked)}>
            同意使用现有模型额度评估 {count} 场。评分每批最多 24 句，低分改写每批最多 6 句，仅复评改动句。每次格式异常时可能再请求一次。
          </Checkbox>
          <Button type="primary" disabled={busy || !consent} onClick={() => {
            setConsent(false)
            void submit('/optimize', { consent: true, scene: scope || null })
          }}>{job?.status === 'FAILED' ? '继续评分与优化' : '开始评分与优化'}</Button>
        </Space> : !rows.length && <Typography.Text>没有可评分的对白。</Typography.Text>}
      {rows.length > 0 && <Collapse items={rows.map(([n, row]) => {
        const number = Number(n), scene = scenes[number - 1]
        const props = { number, scene, spans, disabled: busy || running, submit }
        const ratings = row.mode === 'lines' ? Object.values(row.before.lines) : []
        const pending = row.mode === 'lines' ? row.edits.filter(e =>
          e.state === 'PROPOSED' || (e.state === 'BLOCKED' && e.review_allowed)) : []
        return {
          key: row.id, label: '第 ' + n + ' 场 · ' + scene.title,
          extra: row.mode === 'lines' ? <Space wrap size={4}>
            <span>已评 {ratings.length}/{counts[number - 1]} 句</span>
            {ratings.some(low) && <Tag color="orange">低分 {ratings.filter(low).length}</Tag>}
            {pending.length > 0 && <Tag color="gold">待选择 {pending.length}</Tag>}
            {!complete(row) && <Tag>{states[row.state]}</Tag>}
          </Space> : <Tag>旧版 · {row.review_allowed ? '人工核对后可采用' : states[row.state]}</Tag>,
          children: row.mode === 'lines' ? <LineComparison row={row} {...props} /> :
            <Comparison key={row.id + row.state} row={row} {...props} />,
        }
      })} />}
    </div>
  </Card>
}

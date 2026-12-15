import { useState } from 'react'
import { Alert, Button, Card, Checkbox, Collapse, Popconfirm, Select, Space, Spin, Tag, Typography } from 'antd'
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
type Result = {
  id: string; state: string; before?: Report; after?: Report; reason?: string; review_allowed?: boolean
  edits: { line_id: string; speaker: string; before: string; after: string; reason: string }[]
}
export type Polish = {
  status: 'RUNNING' | 'DONE' | 'FAILED'; error?: string; queue: number[]; current: number | null
  results: Record<string, Result>
}
type Props = {
  scenes: Scene[]; spans: Span[]; job?: Polish; busy: boolean; lastRead: string
  submit: (path: string, body: Record<string, unknown>) => Promise<void>
}
const labels: Record<string, string> = {
  naturalness: '自然度', character_consistency: '人物一致性', context_fit: '情境适配',
  performability: '可表演性', economy_and_rhythm: '简洁与节奏',
}
const states: Record<string, string> = {
  SCORING: '原稿评分中', REWRITING: '按评语改写中', RESCORING: '优化稿复评中',
  PROPOSED: '等待你选择', UNCHANGED: '保留原稿', BLOCKED: '不能采用', FAILED: '未完成',
  KEPT: '已保留原稿', APPLIED: '已采用优化稿',
}
const complete = (r?: Result) => !!r && ['UNCHANGED', 'PROPOSED', 'BLOCKED', 'KEPT', 'APPLIED'].includes(r.state)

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

export default function DraftPolish({ scenes, spans, job, busy, lastRead, submit }: Props) {
  const [selection, setSelection] = useState(0)
  const [consent, setConsent] = useState(false)
  const running = job?.status === 'RUNNING'
  const results = job?.results ?? {}
  const options = scenes.map((scene, i) => ({ value: i + 1, label: '第 ' + (i + 1) + ' 场 · ' + scene.title }))
    .filter(o => scenes[o.value - 1].blocks.some(b => b.kind === 'dialogue') && !complete(results[o.value]))
  const scope = options.some(o => o.value === selection) ? selection : 0
  const count = scope ? 1 : options.length
  const current = job?.current
  const rows = Object.entries(results).filter(([n, r]) => scenes[Number(n) - 1] && (r.before || r.reason))
  return <Card title="AI 台词评分与优化" extra={<Tag color="blue">每场最多一轮</Tag>}>
    <div className="dq-result">
      <Typography.Text type="secondary">按整场对白评分。出现 3 分及以下的项目或明确违规时，尝试改写并复评。保留原文直引和已复核的台词。只有你确认后才会更新剧本。</Typography.Text>
      {job?.error && <Alert showIcon type="warning" message={job.error} />}
      {running ? <div role="status"><Space wrap><Spin size="small" />
        <strong>第 {current} 场 · {states[results[current ?? 0]?.state] || '准备评分'}</strong>
        本轮完成 {job.queue.filter(n => complete(results[n])).length}/{job.queue.length} 场
        <Typography.Text type="secondary">最近读取进度 {lastRead}</Typography.Text></Space>
        <p>刷新后可继续查看进度。评分期间可以导出当前剧本，结束后再选择版本。</p></div>
        : count > 0 ? <Space direction="vertical" style={{ width: '100%' }}>
          <Select style={{ width: '100%', maxWidth: 430 }} aria-label="评分场次" value={scope} disabled={busy}
            options={[{ value: 0, label: '全部待评场次（' + options.length + ' 场）' }, ...options]}
            onChange={v => { setSelection(v); setConsent(false) }} />
          <Checkbox disabled={busy} checked={consent} onChange={e => setConsent(e.target.checked)}>
            同意使用现有模型额度评估 {count} 场，每场最多 3 步，每步格式异常时可能再请求一次
          </Checkbox>
          <Button type="primary" disabled={busy || !consent} onClick={() => {
            setConsent(false)
            void submit('/optimize', { consent: true, scene: scope || null })
          }}>{job?.status === 'FAILED' ? '重新评估未完成场次' : '开始评分与优化'}</Button>
        </Space> : <Typography.Text>{rows.length ? '所有含对白的场次已评估。展开场次查看结果。' : '没有可评分的对白。'}</Typography.Text>}
      {rows.length > 0 && <Collapse items={rows.map(([n, row]) => ({
        key: row.id, label: '第 ' + n + ' 场 · ' + scenes[Number(n) - 1].title,
        extra: <Tag color={row.review_allowed ? 'orange' : row.state === 'PROPOSED' ? 'gold' : row.state === 'APPLIED' ? 'green' : 'default'}>
          {row.review_allowed ? '人工核对后可采用' : states[row.state]}{row.edits.length ? ' · ' + row.edits.length + ' 处' : ''}</Tag>,
        children: <Comparison key={row.id + row.state} row={row} scene={scenes[Number(n) - 1]} number={Number(n)}
          spans={spans} disabled={busy || running} submit={submit} />,
      }))} />}
    </div>
  </Card>
}

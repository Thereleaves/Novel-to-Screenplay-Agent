import { compareLiteralDialogue, type LiteralLine, type LiteralStatus } from '@/utils/dialogueLiteralComparison'

const status: Record<LiteralStatus, string> = { SAME: '逐字相同', CHANGED: '文字变化', MISSING: '整场缺失', UNKNOWN: '无法确定' }
const speakers = { SAME: '说话人 ID 相同', CHANGED: '说话人 ID 变化', UNKNOWN: '说话人无法比较' }

/** Caller must first validate the displayed candidate/report against this state. */
export default function LiteralDialogueComparison({ source, lines, sceneId, label }: {
  source: unknown; lines: LiteralLine[]; sceneId: string; label: string
}) {
  const result = compareLiteralDialogue(source, lines, sceneId)
  return <section aria-label={`${label}字面对照`} style={{ overflowWrap: 'anywhere' }}>
    <h4>{label} · 程序字面对照（非模型意见）</h4>
    <p>基于本次读取的结构化原文，按同场景台词 ID 精确比较，空格和标点均计入。
      不验证原文抽取是否准确，不检查顺序、因果、语义或质量；不修改模型理由，也不自动应用提案。</p>
    {result.warning && <p>{result.warning}</p>}
    <p>逐字相同 {result.counts.SAME}；文字变化 {result.counts.CHANGED}；整场缺失 {result.counts.MISSING}；无法确定 {result.counts.UNKNOWN}</p>
    <p>说话人 ID 变化 {result.rows.filter(row => row.speaker_status === 'CHANGED').length}；
      说话人无法比较 {result.rows.filter(row => row.speaker_status === 'UNKNOWN').length}</p>
    {!result.rows.length ? <p>没有可列出的对照行，不代表已通过内容验收。</p> : <div style={{ overflowX: 'auto' }}>
      <table style={{ width: '100%', tableLayout: 'fixed', textAlign: 'left' }}>
        <caption>{label}与结构化原文逐句对照</caption>
        <thead><tr><th>台词 ID</th><th>结构化原文对白</th><th>{label}文本</th><th>程序比较结果</th></tr></thead>
        <tbody>{result.rows.map(row => <tr key={row.line_id}>
          <td>{row.line_id}</td>
          <td style={{ whiteSpace: 'pre-wrap' }}>{row.source_text ?? '无可确认的对应原句'}</td>
          <td style={{ whiteSpace: 'pre-wrap' }}>{row.evaluated_text ?? '未包含该台词 ID'}</td>
          <td>{status[row.status]}<br />{speakers[row.speaker_status]}<br />
            原文角色：{row.source_speaker ?? '未知'}<br />待评角色：{row.evaluated_speaker ?? '未知'}<br />{row.explanation}</td>
        </tr>)}</tbody>
      </table>
    </div>}
  </section>
}

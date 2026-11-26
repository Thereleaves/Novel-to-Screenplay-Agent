import { dimensions, type ChapterQualityReport, type QualityFinding } from '@/utils/chapterQuality'
import { qualityReviewGate, qualityRiskLabels } from '@/utils/qualityReviewGate'

/** Only render reports after the caller validates their exact text binding. */
export default function QualityReportDetails({ report, findings = [] }: { report: ChapterQualityReport; findings?: QualityFinding[] }) {
  const gate = qualityReviewGate(report)
  if (findings.some(f => f.severity === 'BLOCK')) gate.state = 'BLOCKED'
  else if (findings.length && gate.state !== 'BLOCKED') gate.state = 'NEEDS_REVIEW'
  return <>
    <section aria-label="系统复核状态">
      <h5>系统复核状态（与模型评分分开）</h5>
      <p>{gate.state === 'BLOCKED' ? '阻挡采用：存在失败项。' : gate.state === 'NEEDS_REVIEW'
        ? '待复核：存在不确定或依据待检查项。' : '待人工确认：模型未报告失败，不代表内容已获签收。'}</p>
      <p>理由是否自洽未由程序认证；不通过关键词猜测语义。即使全部满分/PASS，也不会自动采用或发布。</p>
      <ul>{gate.risks.map((risk, i) => <li key={i}>{dimensions[risk.target] ?? risk.target}：{qualityRiskLabels[risk.code]}</li>)}</ul>
      {findings.length > 0 && <section aria-label="绑定的复核异议">
        <h5>复核异议（不覆盖模型原始意见）</h5>
        {findings.map((finding, i) => <article key={i}>
          <p>{finding.reviewer_kind === 'AGENT' ? 'Agent 工程复核（非真人签收）' : '人工复核记录'}：{finding.reviewer}</p>
          <p>{dimensions[finding.target] ?? finding.target} · {finding.code}</p>
          <blockquote>{finding.report_quote}</blockquote><p>{finding.explanation}</p>
        </article>)}
      </section>}
    </section>
    <p>评分提示词版本：{report.prompt_version}；理由与建议为模型原始意见，引用校验不证明解释正确。</p>
    {report.prompt_version === 'dialogue-quality-0.1.2' && <p>历史报告：评分器操作限制与候选改编规则可能混淆；未自动重评，原始意见保持不变。</p>}
    <p>硬约束优先；高分不能抵消 FAIL 或 UNCERTAIN。自动复核标记：{report.requires_human_review ? '需要复核' : '未触发（不等于人工签收）'}</p>
    <h5>硬约束检查</h5>
    {Object.entries(report.assessment.constraints).map(([name, item]) => <div key={name}>
      <p>{name}：{item.result === 'PASS' ? '模型判定通过' : item.result === 'FAIL' ? '发现问题（FAIL）' : '无法确定（UNCERTAIN）'}</p>
      <p>{item.reason}</p>{item.evidence.map((e, i) => <blockquote key={i}>{e.line_id}：{e.quote}</blockquote>)}
    </div>)}
    <h5>分项评分与未审建议（无综合分）</h5>
    {Object.entries(report.assessment.dimensions).map(([name, item]) => <div key={name}>
      <p>{dimensions[name]}：{item.score === null ? '依据不足，未评分' : `${item.score} / 5`}
        {report.unsupported_score_dimensions.includes(name) && '（缺少依据，不可采信该分数）'}</p>
      <p>{item.reason}</p>{item.evidence.map((e, i) => <blockquote key={i}>{e.line_id}：{e.quote}</blockquote>)}
      <p>待人工复核的建议（不可直接应用）：{item.suggestion}</p>
    </div>)}
  </>
}

import { dimensions, type ChapterQualityReport } from '@/utils/chapterQuality'

/** Only render reports after the caller validates their exact text binding. */
export default function QualityReportDetails({ report }: { report: ChapterQualityReport }) {
  return <>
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

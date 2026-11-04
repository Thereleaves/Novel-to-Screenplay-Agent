import { Document, HeadingLevel, Packer, Paragraph, TextRun } from 'docx'
import { exportBlockedReason, type ExportContext, type ExportScope, type generateExport } from './exporter'

/** Native OOXML, built from display models, never from executable HTML. */
export async function generateNativeDocx(
  scope: ExportScope,
  data: Parameters<typeof generateExport>[2],
  options: { includeEvidence?: boolean; includeMetadata?: boolean },
  context: ExportContext,
): Promise<Blob> {
  const blocked = exportBlockedReason(data.screenplay.project_id, data.screenplay, context.run, context.validation)
  if (blocked) throw new Error(blocked)
  if (scope === 'rolebook' && !data.rolebook) throw new Error('角色本尚未就绪')
  const children: Paragraph[] = []
  const add = (text: string, heading?: typeof HeadingLevel[keyof typeof HeadingLevel], pageBreakBefore = false) => {
    // XML 1.0 cannot represent these controls. Reject instead of silently losing text.
    // eslint-disable-next-line no-control-regex
    if (/[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]/u.test(text)) throw new Error('文本包含 Word 无法表示的控制字符')
    children.push(new Paragraph({ heading, pageBreakBefore, spacing: { after: 120 }, children: text.split(/\r\n|\r|\n/).map((line, index) =>
      new TextRun({ text: line, ...(index ? { break: 1 } : {}) })) }))
  }
  const rb = scope === 'rolebook' ? data.rolebook : undefined
  add(rb ? `${rb.character_name} 角色本` : '改编剧本', HeadingLevel.TITLE)
  if (options.includeMetadata) {
    add(`版本: v${rb?.version ?? data.screenplay.version}`)
  }
  if (rb) {
    for (const entry of rb.scene_entries) {
      add(`第 ${entry.scene_number} 场`, HeadingLevel.HEADING_1)
      const scene = data.screenplay.scenes.find((item) => item.id === entry.scene_id)
      const heading = scene?.blocks.find((block) => block.block_type === 'heading')?.text
      if (heading) add(`场景: ${heading}`)
      if (entry.goal.trim()) add(`目标: ${entry.goal}`)
      if (entry.location.trim()) add(`地点: ${entry.location}`)
      for (const line of rb.lines.filter((item) => item.scene_id === entry.scene_id)) {
        if (line.cue_before) add(`提示: ${line.cue_before}`)
        add(line.text)
        if (line.emotion) add(`情绪: ${line.emotion}`)
      }
    }
    if (rb.lines.some((line) => !rb.scene_entries.some((entry) => entry.scene_id === line.scene_id))) {
      throw new Error('角色本台词缺少对应场景，不能完整导出')
    }
  } else {
    for (const scene of data.screenplay.scenes) {
      for (const block of scene.blocks) {
        const speaker = data.characters.find((item) => item.id === block.speaker_id)?.name ?? block.speaker_id ?? ''
        if (block.block_type === 'dialogue' || block.block_type === 'voice_over') {
          add(`${speaker}${block.block_type === 'voice_over' ? '（旁白）' : ''}`, HeadingLevel.HEADING_2)
        }
        add(block.text, block.block_type === 'heading' ? HeadingLevel.HEADING_1 : undefined)
        if (options.includeEvidence) {
          add(`证据: ${block.transformation_type} · ${block.source_span_ids.join(', ')}`)
          if (block.rationale) add(`理由: ${block.rationale}`)
        }
      }
    }
  }
  add('附录：生成与校验记录', HeadingLevel.HEADING_1, true)
  add('本文件由页面展示数据导出，非系统原始产物（非 canonical artifact）。自动校验通过不代表完整语义保真。')
  if (options.includeMetadata) {
    add(`项目: ${data.screenplay.project_id}`)
    if (rb) add(`角色: ${rb.character_name} (${rb.character_id})`)
  }
  add(`运行: ${context.run.runId}`)
  add(`运行结果产物（剧本）: ${context.run.resultArtifactId ?? '未提供'}`)
  if (rb) for (const entry of rb.scene_entries) add(`第 ${entry.scene_number} 场标识: ${entry.scene_id}`)
  // Group identical explanations only; retain every distinct scope and suggestion.
  const groups = new Map<string, typeof context.validation.issues>()
  for (const issue of context.validation.issues) {
    const key = JSON.stringify([issue.severity, issue.code, issue.message, issue.suggestion])
    groups.set(key, [...(groups.get(key) ?? []), issue])
  }
  if (!groups.size) add('本次自动校验未报告警告或说明；仍需结合原文判断改编质量。')
  for (const issues of groups.values()) {
    const issue = issues[0]
    add(`${{ warning: '警告', info: '说明', error: '错误' }[issue.severity]} · ${issue.code}`, HeadingLevel.HEADING_2)
    if (issue.code === 'SOURCE_ORDER_PARTIAL') add('部分叙述无法唯一定位到原文，其先后顺序尚未完成自动核验；此提示本身不表示已发现顺序错误。')
    if (issue.code === 'SOURCE_ORDER_SCOPE_LIMITED') add('顺序检查仅覆盖可精确定位的原文锚点，不保证完整语义或因果保真。具体检查数量与范围见下方原始说明。')
    add(`原始说明: ${issue.message}`)
    const scopes = issues.map((item) => {
      const index = data.screenplay.scenes.findIndex((scene) => scene.id === item.scene_id || scene.source_scene_id === item.scene_id)
      const scene = item.scene_id ? `${index >= 0 ? `第 ${index + 1} 场 · ` : ''}${item.scene_id}` : '报告未指定场景'
      return `${scene}${item.block_id ? ` · 文本块: ${item.block_id}` : ''}`
    })
    add(`涉及范围: ${[...new Set(scopes)].join('；')}`)
    if (issue.suggestion) add(`建议: ${issue.suggestion}`)
  }
  return Packer.toBlob(new Document({ sections: [{ children }] }))
}

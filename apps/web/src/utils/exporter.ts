import type {
  ScreenplayVM,
  ScreenplayBlockVM,
  RolebookVM,
  CharacterVM,
} from '@/types/viewModels'

export type ExportFormat = 'markdown' | 'docx' | 'json'
export type ExportScope = 'screenplay' | 'rolebook' | 'full'

function speakerLabel(block: ScreenplayBlockVM, characters: CharacterVM[]): string {
  if (!block.speaker_id) return ''
  const ch = characters.find((c) => c.id === block.speaker_id)
  return ch ? ch.name : block.speaker_id
}

function escapeMd(text: string): string {
  return text.replace(/[*_`#[\]]/g, (m) => `\\${m}`)
}

// ============= Markdown =============

export function screenplayToMarkdown(
  screenplay: ScreenplayVM,
  characters: CharacterVM[],
  options: { includeEvidence?: boolean; includeMetadata?: boolean } = {},
): string {
  const lines: string[] = []

  if (options.includeMetadata) {
    lines.push(`> 项目: ${screenplay.project_id}`)
    lines.push(`> 版本: v${screenplay.version}`)
    lines.push(`> Schema: ${screenplay.schema_version}`)
    lines.push(`> 导出时间: ${new Date().toISOString()}`)
    lines.push('')
    lines.push('---')
    lines.push('')
  }

  lines.push(`# 改编剧本`)
  lines.push('')

  for (const scene of screenplay.scenes) {
    for (const block of scene.blocks) {
      switch (block.block_type) {
        case 'heading':
          lines.push(`## ${block.text}`)
          lines.push('')
          break
        case 'action':
          lines.push(escapeMd(block.text))
          lines.push('')
          break
        case 'dialogue':
          lines.push(`**${speakerLabel(block, characters)}**：${block.text}`)
          lines.push('')
          break
        case 'voice_over':
          lines.push(`*${speakerLabel(block, characters)}（旁白）*：${block.text}`)
          lines.push('')
          break
        case 'parenthetical':
          lines.push(`*（${block.text}）*`)
          lines.push('')
          break
        case 'transition':
          lines.push(`**${block.text.toUpperCase()} →**`)
          lines.push('')
          break
      }

      if (options.includeEvidence && block.source_span_ids.length > 0) {
        lines.push(`> [证据] ${block.transformation_type} · 来源: ${block.source_span_ids.join(', ')}`)
        if (block.rationale) {
          lines.push(`> [理由] ${block.rationale}`)
        }
        lines.push('')
      }
    }
    lines.push('---')
    lines.push('')
  }

  return lines.join('\n')
}

export function rolebookToMarkdown(
  rolebook: RolebookVM,
  options: { includeMetadata?: boolean } = {},
): string {
  const lines: string[] = []

  if (options.includeMetadata) {
    lines.push(`> 角色: ${rolebook.character_name} (${rolebook.character_id})`)
    lines.push(`> 版本: v${rolebook.version}`)
    lines.push(`> 导出时间: ${new Date().toISOString()}`)
    lines.push('')
    lines.push('---')
    lines.push('')
  }

  lines.push(`# ${rolebook.character_name} 角色本`)
  lines.push('')

  for (const entry of rolebook.scene_entries) {
    lines.push(`## 第 ${entry.scene_number} 场`)
    lines.push(`- **场景**: ${entry.scene_id}`)
    lines.push(`- **目标**: ${entry.goal}`)
    lines.push(`- **地点**: ${entry.location}`)
    lines.push('')

    const sceneLines = rolebook.lines.filter((l) => l.scene_id === entry.scene_id)
    if (sceneLines.length > 0) {
      lines.push('### 台词')
      for (const line of sceneLines) {
        if (line.cue_before) {
          lines.push(`*（${line.cue_before}）*`)
        }
        lines.push(`> ${line.text}`)
        if (line.emotion) {
          lines.push(`*情绪: ${line.emotion}*`)
        }
        lines.push('')
      }
    }
  }

  return lines.join('\n')
}

// ============= Word (HTML-based, opens in Word) =============

export function screenplayToWord(
  screenplay: ScreenplayVM,
  characters: CharacterVM[],
  options: { includeEvidence?: boolean; includeMetadata?: boolean } = {},
): string {
  const blocks: string[] = []

  blocks.push('<html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:w="urn:schemas-microsoft-com:office:word" xmlns="http://www.w3.org/TR/REC-html40">')
  blocks.push('<head><meta charset="utf-8"><style>')
  blocks.push('body { font-family: "宋体", SimSun, serif; font-size: 14px; line-height: 1.8; }')
  blocks.push('h1 { text-align: center; font-size: 20px; margin-bottom: 20px; }')
  blocks.push('h2 { font-size: 16px; border-bottom: 1px solid #ccc; padding-bottom: 4px; }')
  blocks.push('.action { margin: 12px 0; }')
  blocks.push('.dialogue { margin: 8px 0; padding-left: 2em; }')
  blocks.push('.speaker { font-weight: bold; }')
  blocks.push('.voice-over { color: #666; font-style: italic; }')
  blocks.push('.evidence { font-size: 11px; color: #999; margin: 4px 0 8px 2em; border-left: 2px solid #ddd; padding-left: 8px; }')
  blocks.push('.meta { font-size: 11px; color: #999; margin-bottom: 20px; }')
  blocks.push('</style></head><body>')

  if (options.includeMetadata) {
    blocks.push('<div class="meta">')
    blocks.push(`项目: ${screenplay.project_id} | 版本: v${screenplay.version} | Schema: ${screenplay.schema_version}<br>`)
    blocks.push(`导出时间: ${new Date().toISOString()}`)
    blocks.push('</div>')
  }

  blocks.push('<h1>改编剧本</h1>')

  for (const scene of screenplay.scenes) {
    for (const block of scene.blocks) {
      switch (block.block_type) {
        case 'heading':
          blocks.push(`<h2>${block.text}</h2>`)
          break
        case 'action':
          blocks.push(`<div class="action">${block.text}</div>`)
          break
        case 'dialogue':
          blocks.push(`<div class="dialogue"><span class="speaker">${speakerLabel(block, characters)}</span>：${block.text}</div>`)
          break
        case 'voice_over':
          blocks.push(`<div class="dialogue voice-over"><span class="speaker">${speakerLabel(block, characters)}</span>（旁白）：${block.text}</div>`)
          break
        case 'parenthetical':
          blocks.push(`<div class="action" style="font-style: italic;">（${block.text}）</div>`)
          break
        case 'transition':
          blocks.push(`<div class="action" style="font-weight: bold;">${block.text.toUpperCase()} →</div>`)
          break
      }

      if (options.includeEvidence && block.source_span_ids.length > 0) {
        blocks.push(`<div class="evidence">[${block.transformation_type}] 来源: ${block.source_span_ids.join(', ')}`)
        if (block.rationale) {
          blocks.push(`<br>理由: ${block.rationale}`)
        }
        blocks.push('</div>')
      }
    }
    blocks.push('<hr>')
  }

  blocks.push('</body></html>')
  return blocks.join('')
}

export function rolebookToWord(
  rolebook: RolebookVM,
  options: { includeMetadata?: boolean } = {},
): string {
  const blocks: string[] = []

  blocks.push('<html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:w="urn:schemas-microsoft-com:office:word" xmlns="http://www.w3.org/TR/REC-html40">')
  blocks.push('<head><meta charset="utf-8"><style>')
  blocks.push('body { font-family: "宋体", SimSun, serif; font-size: 14px; line-height: 1.8; }')
  blocks.push('h1 { text-align: center; font-size: 20px; }')
  blocks.push('h2 { font-size: 16px; border-bottom: 1px solid #ccc; }')
  blocks.push('.info { color: #666; margin: 4px 0; }')
  blocks.push('.line { margin: 6px 0; padding-left: 2em; }')
  blocks.push('.cue { color: #999; font-style: italic; }')
  blocks.push('.emotion { font-size: 12px; color: #888; }')
  blocks.push('.meta { font-size: 11px; color: #999; margin-bottom: 20px; }')
  blocks.push('</style></head><body>')

  if (options.includeMetadata) {
    blocks.push('<div class="meta">')
    blocks.push(`角色: ${rolebook.character_name} (${rolebook.character_id}) | 版本: v${rolebook.version}<br>`)
    blocks.push(`导出时间: ${new Date().toISOString()}`)
    blocks.push('</div>')
  }

  blocks.push(`<h1>${rolebook.character_name} 角色本</h1>`)

  for (const entry of rolebook.scene_entries) {
    blocks.push(`<h2>第 ${entry.scene_number} 场</h2>`)
    blocks.push(`<div class="info">场景: ${entry.scene_id} | 目标: ${entry.goal} | 地点: ${entry.location}</div>`)

    const sceneLines = rolebook.lines.filter((l) => l.scene_id === entry.scene_id)
    for (const line of sceneLines) {
      if (line.cue_before) {
        blocks.push(`<div class="cue">（${line.cue_before}）</div>`)
      }
      blocks.push(`<div class="line">${line.text}</div>`)
      if (line.emotion) {
        blocks.push(`<div class="emotion">情绪: ${line.emotion}</div>`)
      }
    }
  }

  blocks.push('</body></html>')
  return blocks.join('')
}

// ============= JSON =============

export function exportJSON(
  data: ScreenplayVM | RolebookVM,
  metadata?: Record<string, unknown>,
): string {
  const payload = {
    ...data,
    export_metadata: {
      ...metadata,
      exported_at: new Date().toISOString(),
    },
  }
  return JSON.stringify(payload, null, 2)
}

// ============= Download =============

function getMimeAndExt(format: ExportFormat): { mime: string; ext: string } {
  switch (format) {
    case 'docx':
      return { mime: 'application/msword', ext: 'doc' }
    case 'markdown':
      return { mime: 'text/markdown', ext: 'md' }
    case 'json':
      return { mime: 'application/json', ext: 'json' }
  }
}

export function downloadFile(content: string, filename: string, format: ExportFormat): void {
  const { mime, ext } = getMimeAndExt(format)
  const fullFilename = filename.endsWith(`.${ext}`) ? filename : `${filename}.${ext}`
  const blob = new Blob([content], { type: `${mime};charset=utf-8` })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = fullFilename
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}

// ============= Main entry =============

export function generateExport(
  format: ExportFormat,
  scope: ExportScope,
  data: {
    screenplay: ScreenplayVM
    characters: CharacterVM[]
    rolebook?: RolebookVM
  },
  options: { includeEvidence?: boolean; includeMetadata?: boolean } = {},
): { content: string; filename: string } {
  const ts = new Date().toISOString().slice(0, 10)
  const projectId = data.screenplay.project_id

  if (scope === 'rolebook' && !data.rolebook) {
    throw new Error('角色本尚未就绪，不能替换为剧本导出')
  }
  if (scope === 'rolebook' && data.rolebook) {
    const rb = data.rolebook
    const filename = `rolebook_${rb.character_name}_${ts}`
    switch (format) {
      case 'markdown':
        return { content: rolebookToMarkdown(rb, options), filename }
      case 'docx':
        return { content: rolebookToWord(rb, options), filename }
      case 'json':
        return { content: exportJSON(rb, { type: 'rolebook', character: rb.character_name }), filename }
    }
  }

  // screenplay or full
  const filename = `screenplay_${projectId}_${ts}`
  switch (format) {
    case 'markdown':
      return { content: screenplayToMarkdown(data.screenplay, data.characters, options), filename }
    case 'docx':
      return { content: screenplayToWord(data.screenplay, data.characters, options), filename }
    case 'json':
      return { content: exportJSON(data.screenplay, { type: scope === 'full' ? 'full_export' : 'screenplay' }), filename }
  }
}

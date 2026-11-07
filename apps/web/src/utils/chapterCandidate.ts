import type { CanonicalScreenplay, Rolebook, ValidationReport } from '@/api/types'
import type { ChapterState } from '@/services/chapterExperimentService'

export interface ChapterCandidate {
  screenplay: CanonicalScreenplay; rolebooks: Rolebook[]; validation: ValidationReport
  source_artifact_id: string; target_format: string
}
export interface CandidateParagraph { text: string; heading?: 'title' | 'section'; appendix?: boolean }
const object = (value: unknown): Record<string, unknown> => {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('候选字段缺失，禁止展示或导出')
  return value as Record<string, unknown>
}
const list = (value: unknown): unknown[] => {
  if (!Array.isArray(value)) throw new Error('候选列表缺失，禁止展示或导出')
  return value
}
const string = (value: unknown): string => {
  if (typeof value !== 'string') throw new Error('候选文本缺失，禁止展示或导出')
  return value
}

/** Presentation boundary only; the server independently revalidates canonical data. */
export function readCandidate(state: ChapterState): ChapterCandidate {
  const snapshot = state.snapshot
  if (snapshot.generation_outcome !== 'READY_CANDIDATE' || state.generation_result?.outcome !== 'READY_CANDIDATE'
    || snapshot.error || snapshot.candidate || snapshot.accepted_chapters !== snapshot.chapter_count
    || snapshot.publication_allowed !== false) throw new Error('完整候选尚未就绪')
  const raw = object(state.generation_result.candidate)
  const screenplay = object(raw.screenplay)
  if (screenplay.project_id !== snapshot.project_id || screenplay.id !== `screenplay:${snapshot.project_id}:${snapshot.run_id}`) {
    throw new Error('候选与运行不匹配')
  }
  string(raw.source_artifact_id); string(raw.target_format)
  const sceneIds = new Set<string>()
  const dialogue = new Map<string, { text: string; speaker: string; scene: string }>()
  const speakers = new Set<string>()
  const scenes = list(screenplay.scenes)
  if (!scenes.length) throw new Error('候选没有场景')
  for (const value of scenes) {
    const scene = object(value)
    const id = string(scene.id)
    if (sceneIds.has(id)) throw new Error('候选场景重复')
    sceneIds.add(id)
    string(scene.source_scene_id)
    for (const item of list(scene.blocks)) {
      const block = object(item)
      string(block.id); string(block.text)
      if (block.scene_id !== id || !['SCENE_HEADING', 'ACTION', 'DIALOGUE', 'PARENTHETICAL', 'TRANSITION'].includes(string(block.block_type))) {
        throw new Error('候选文本块无效')
      }
      list(block.source_span_ids).forEach(string)
      if (block.block_type === 'DIALOGUE') {
        const line = string(block.line_id), speaker = string(block.speaker_id)
        if (dialogue.has(line)) throw new Error('候选台词重复')
        dialogue.set(line, { text: string(block.text), speaker, scene: id }); speakers.add(speaker)
      }
    }
  }
  const roles = new Set<string>()
  for (const item of list(raw.rolebooks)) {
    const book = object(item), character = string(book.character_id)
    if (book.project_id !== snapshot.project_id || roles.has(character) || !speakers.has(character)) throw new Error('角色本归属无效')
    roles.add(character)
    const lines = new Set<string>()
    for (const entry of list(book.scenes)) {
      const core = object(object(entry).core)
      const scene = string(core.scene_id)
      if (!sceneIds.has(scene) || core.character_id !== character) throw new Error('角色本场景无效')
      for (const item of list(core.lines)) {
        const line = object(item), id = string(line.line_id), expected = dialogue.get(id)
        if (!expected || expected.speaker !== character || expected.scene !== scene || expected.text !== string(line.text) || lines.has(id)) {
          throw new Error('角色本台词与剧本不一致')
        }
        lines.add(id)
        if (line.cue_anchor != null) string(object(line.cue_anchor).text)
      }
    }
    if ([...dialogue].some(([id, line]) => line.speaker === character && !lines.has(id))) throw new Error('角色本缺少台词')
  }
  if (roles.size !== speakers.size) throw new Error('角色本未完整保存')
  const report = object(raw.validation)
  if (report.passed !== true) throw new Error('候选校验未通过')
  for (const item of list(report.issues)) {
    const issue = object(item)
    if (!['WARNING', 'INFO'].includes(string(issue.severity))) throw new Error('校验报告包含错误或未知级别')
    string(issue.issue_code); string(issue.message); list(issue.affected_ids).forEach(string)
  }
  return raw as unknown as ChapterCandidate
}

export function candidateParagraphs(state: ChapterState, characterId?: string): CandidateParagraph[] {
  const candidate = readCandidate(state)
  const name = (id: string) => state.snapshot.accepted_structure.characters.find(c => c.id === id)?.canonical_name ?? id
  const paragraphs: CandidateParagraph[] = []
  const add = (text: string, heading?: CandidateParagraph['heading'], appendix = false) => paragraphs.push({ text, heading, appendix })
  add(characterId ? `${name(characterId)} 角色本（实验候选）` : '改编剧本（实验候选）', 'title')
  add('未正式发布；自动校验通过不代表完整语义保真。')
  if (characterId) {
    const book = candidate.rolebooks.find(b => b.character_id === characterId)
    if (!book) throw new Error('未找到所选角色本')
    for (const entry of book.scenes ?? []) {
      const scene = candidate.screenplay.scenes?.find(s => s.id === entry.core.scene_id)
      const index = candidate.screenplay.scenes?.findIndex(s => s.id === entry.core.scene_id) ?? -1
      add(`第 ${index + 1} 场`, 'section')
      const heading = scene?.blocks?.find(b => b.block_type === 'SCENE_HEADING')
      if (heading) add(heading.text)
      if (entry.enrichment?.scene_summary) add(`场景摘要：${entry.enrichment.scene_summary}`)
      if (entry.enrichment?.objective) add(`目标：${entry.enrichment.objective}`)
      if (entry.enrichment?.emotion) add(`情绪：${entry.enrichment.emotion}`)
      for (const line of entry.core.lines ?? []) {
        if (line.cue_anchor) add(`提示：${line.cue_anchor.text}`)
        add(line.text)
      }
    }
  } else {
    for (const [index, scene] of (candidate.screenplay.scenes ?? []).entries()) {
      add(`第 ${index + 1} 场`, 'section')
      for (const block of scene.blocks ?? []) {
        if (block.block_type === 'DIALOGUE' && block.speaker_id) add(name(block.speaker_id))
        add(block.text)
      }
    }
  }
  add('附录：候选来源与校验报告', 'section', true)
  add('本文件是实验候选的本地阅读副本，不是正式发布产物；下载不会更改服务器状态。')
  add(`项目：${state.snapshot.project_id}`); add(`运行：${state.snapshot.run_id}`)
  add(`检查点版本：${state.revision}`); add(`原文 SHA256：${state.snapshot.source_sha256}`)
  add(`源产物：${candidate.source_artifact_id}`); add(`格式：${candidate.target_format}`)
  if (!candidate.validation.issues?.length) add('自动校验未报告问题，仍需人工核对内容。')
  for (const issue of candidate.validation.issues ?? []) {
    add(`${issue.severity === 'WARNING' ? '警告' : '说明'} · ${issue.issue_code}`, 'section')
    add(issue.message)
    add(`涉及标识：${issue.affected_ids?.join('、') || '报告未指定'}`)
  }
  return paragraphs
}

export function candidateJson(state: ChapterState): string {
  const candidate = readCandidate(state)
  return JSON.stringify({ kind: 'EXPERIMENTAL_CANDIDATE_READING_COPY', published: false,
    project_id: state.snapshot.project_id, run_id: state.snapshot.run_id,
    source_sha256: state.snapshot.source_sha256, checkpoint_revision: state.revision,
    characters: state.snapshot.accepted_structure.characters, candidate }, null, 2)
}

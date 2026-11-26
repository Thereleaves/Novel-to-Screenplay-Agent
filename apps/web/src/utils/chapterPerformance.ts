import type { ChapterState } from '@/services/chapterExperimentService'
import { candidateParagraphs, readCandidate, type CandidateParagraph } from './chapterCandidate'

/** Explicit adaptation layer. No global pronoun replacement, inference or silent deletion. */
export function performanceParagraphs(state: ChapterState, characterId?: string): CandidateParagraph[] {
  const candidate = readCandidate(state), review = state.performance_review
  const fail = (): never => { throw new Error('表演稿复核缺失或与当前候选不匹配，禁止导出') }
  const nonblank = (v: unknown): v is string => typeof v === 'string' && !!v.trim()
  if (!review || review.project_id !== state.snapshot.project_id || review.run_id !== state.snapshot.run_id
    || review.source_sha256 !== state.snapshot.source_sha256 || review.revision !== state.revision
    || !['AGENT', 'HUMAN'].includes(review.reviewer) || !nonblank(review.reason)
    || !Array.isArray(review.roles) || !Array.isArray(review.actions)) return fail()
  const characters = state.snapshot.accepted_structure.characters
  const labels = new Map<string, string>()
  for (const role of review.roles) {
    if (!role || labels.has(role.character_id) || !nonblank(role.label) || role.label.length > 100
      || /[\r\n]/u.test(role.label) || !nonblank(role.reason)
      || !characters.some(c => c.id === role.character_id && c.canonical_name === role.original_name)) return fail()
    labels.set(role.character_id, role.label)
  }
  const name = (id: string) => labels.get(id) ?? characters.find(c => c.id === id)?.canonical_name ?? id
  if (new Set(characters.map(c => name(c.id))).size !== characters.length) return fail()
  const scenes = candidate.screenplay.scenes ?? []
  const actionable = scenes.flatMap(s => (s.blocks ?? []).filter(b => !['SCENE_HEADING', 'DIALOGUE'].includes(b.block_type)))
  const decisions = new Map<string, NonNullable<ChapterState['performance_review']>['actions'][number]>()
  for (const action of review.actions) {
    if (!action || decisions.has(action.block_id)) return fail()
    const block = actionable.find(b => b.id === action.block_id && b.scene_id === action.scene_id)
    if (!block || block.text !== action.before || (action.text !== null && !nonblank(action.text))
      || !nonblank(action.note) || !Array.isArray(action.citations) || !action.citations.length
      || !action.citations.every(c => c && nonblank(c.quote) && block.source_span_ids?.includes(c.span_id)
        && state.source_spans?.some(s => s.id === c.span_id && (s.normalized_text ?? s.original_text).includes(c.quote)))) return fail()
    decisions.set(action.block_id, action)
  }
  // Every narrative/inner/parenthetical block needs an explicit keep/rewrite/omit decision.
  if (decisions.size !== actionable.length) return fail()
  const paragraphs: CandidateParagraph[] = []
  const add = (text: string, kind?: CandidateParagraph['kind'], heading?: CandidateParagraph['heading']) =>
    paragraphs.push({ text, kind, heading })
  add(characterId ? `${name(characterId)} 角色表演稿（待验收）` : '改编剧本·表演稿（待验收）', undefined, 'title')
  add('独立表演改编副本；对白保持原文。原始候选及阅读稿保留，本稿未正式发布。')
  for (const role of review.roles) add(`角色称呼：${role.label}（原文“${role.original_name}”）；不改变角色身份。`)
  if (characterId && !candidate.rolebooks.some(b => b.character_id === characterId)) return fail()
  for (const [index, scene] of scenes.entries()) {
    const blocks = scene.blocks ?? []
    if (characterId && !blocks.some(b => b.block_type === 'DIALOGUE' && b.speaker_id === characterId)) continue
    add(`第 ${index + 1} 场`, undefined, 'section')
    const heading = blocks.find(b => b.block_type === 'SCENE_HEADING')
    if (heading) add(heading.text, 'scene')
    if (!characterId) {
      for (const block of blocks) {
        if (block.block_type === 'SCENE_HEADING') continue
        if (block.block_type === 'DIALOGUE') {
          if (block.speaker_id) add(name(block.speaker_id), 'speaker')
          add(block.text, 'dialogue')
        } else {
          const text = decisions.get(block.id)!.text
          if (text !== null) add(text, 'narrative')
        }
      }
    } else {
      let previousDialogue = -1
      for (const [i, block] of blocks.entries()) {
        if (block.block_type !== 'DIALOGUE') continue
        if (block.speaker_id === characterId) {
          const previous = blocks[previousDialogue]
          if (previous?.speaker_id && previous.speaker_id !== characterId)
            add(`上一句对手台词（${name(previous.speaker_id)}）：${previous.text}`, 'cue')
          for (const context of blocks.slice(previousDialogue + 1, i)) {
            const text = decisions.get(context.id)?.text
            if (text) add(`动作上下文：${text}`, 'cue')
          }
          add(name(characterId), 'speaker')
          add(block.text, 'dialogue')
        }
        previousDialogue = i
      }
      const ending = blocks.slice(previousDialogue + 1).map(b => decisions.get(b.id)?.text).filter(nonblank)
      if (ending.length) add(`场末动作（上下文）：${ending.join(' ')}`, 'narrative')
    }
  }
  paragraphs.push({ text: '附录：表演改编说明', heading: 'section', appendix: true })
  add(`复核者：${review.reviewer}；${review.reason}`)
  add('以下引用是改编依据，不是演员需要说出的台词。原始校验报告针对原候选，不代表本表演改编已完成语义或表演质量认证。')
  for (const action of review.actions) {
    add(`${action.block_id}：${action.text === null ? '正文省略' : '动作改写'}；${action.note}`)
    for (const citation of action.citations) add(`原文依据：${citation.span_id}「${citation.quote}」`)
  }
  // Preserve the original warnings/provenance separately; never report their pass as adaptation approval.
  const reading = candidateParagraphs(state, characterId)
  const appendix = reading.findIndex(p => p.appendix)
  if (appendix >= 0) paragraphs.push(...reading.slice(appendix))
  return paragraphs
}

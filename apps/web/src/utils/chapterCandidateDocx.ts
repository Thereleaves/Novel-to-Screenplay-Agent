import { Document, HeadingLevel, Packer, Paragraph, TextRun } from 'docx'
import type { ChapterState } from '@/services/chapterExperimentService'
import { candidateParagraphs, type CandidateParagraph } from './chapterCandidate'
import { performanceParagraphs } from './chapterPerformance'

/** Separate experimental export: never fabricates a production COMPLETED run. */
export async function chapterCandidateDocx(state: ChapterState, characterId?: string,
  mode: 'reading' | 'performance' = 'reading'): Promise<Blob> {
  const paragraphs = mode === 'performance' ? performanceParagraphs(state, characterId) : candidateParagraphs(state, characterId)
  return candidateParagraphsDocx(paragraphs)
}

/** Formatting only. Callers must validate provenance/content before reaching this renderer. */
export async function candidateParagraphsDocx(paragraphs: CandidateParagraph[]): Promise<Blob> {
  const children = paragraphs.map(item => {
    // eslint-disable-next-line no-control-regex
    if (/[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]/u.test(item.text)) {
      throw new Error('文本包含 Word 无法表示的控制字符')
    }
    const direction = item.kind === 'direction'
    const speaker = item.kind === 'speaker'
    const dialogue = item.kind === 'dialogue'
    const narrative = item.kind === 'narrative' || item.kind === 'cue'
    const font = speaker || item.heading || item.kind === 'scene' ? '黑体' : (narrative || direction) ? '楷体' : '宋体'
    const text = speaker ? `${item.text}：` : item.text
    return new Paragraph({ heading: item.heading === 'title' ? HeadingLevel.TITLE
      : item.heading === 'section' ? HeadingLevel.HEADING_1 : undefined,
    // Bind attribution/cue to its dialogue, but never chain a dialogue to the next speaker.
    keepNext: speaker || item.kind === 'cue' || item.kind === 'scene' || !!item.heading,
    keepLines: speaker || dialogue, widowControl: true,
    indent: direction ? { left: 500 } : undefined,
    pageBreakBefore: item.appendix,
    spacing: { after: dialogue ? 360 : speaker ? 0 : 120, line: 360 },
    children: text.split(/\r\n|\r|\n/).map((text, index) => new TextRun({
      text, font: { name: font, eastAsia: font }, bold: speaker, italics: direction, color: direction ? '444444' : undefined,
      ...(!item.heading ? { size: direction ? 21 : 24 } : {}), ...(index ? { break: 1 } : {}),
    })) })
  })
  return Packer.toBlob(new Document({ sections: [{ children }] }))
}

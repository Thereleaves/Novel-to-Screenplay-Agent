import { Document, HeadingLevel, Packer, Paragraph, TextRun } from 'docx'
import type { ChapterState } from '@/services/chapterExperimentService'
import { candidateParagraphs } from './chapterCandidate'

/** Separate experimental export: never fabricates a production COMPLETED run. */
export async function chapterCandidateDocx(state: ChapterState, characterId?: string): Promise<Blob> {
  const children = candidateParagraphs(state, characterId).map(item => {
    // eslint-disable-next-line no-control-regex
    if (/[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]/u.test(item.text)) {
      throw new Error('文本包含 Word 无法表示的控制字符')
    }
    return new Paragraph({ heading: item.heading === 'title' ? HeadingLevel.TITLE
      : item.heading === 'section' ? HeadingLevel.HEADING_1 : undefined,
    pageBreakBefore: item.appendix, spacing: { after: 120 },
    children: item.text.split(/\r\n|\r|\n/).map((text, index) => new TextRun({ text, ...(index ? { break: 1 } : {}) })) })
  })
  return Packer.toBlob(new Document({ sections: [{ children }] }))
}

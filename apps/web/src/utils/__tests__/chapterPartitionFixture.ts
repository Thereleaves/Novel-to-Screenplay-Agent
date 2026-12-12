import { fixture } from './chapterRestatementFixture'
import type { PartitionDraft } from '../chapterPartition'

export function partitionFixture() {
  const value = fixture()
  const second = { id: 'src:book:0:1', original_text: '次日，苏晚来到庭院。', normalized_text: '次日，苏晚来到庭院。' }
  value.boundary.source_spans.push(second)
  value.scene.end_span_id = second.id
  const draft: PartitionDraft = { sceneIndex: 0, cutBeforeIds: [second.id], reason: '原文次日转场，应按段落拆开。', confirmed: true,
    characters: {}, parts: value.boundary.source_spans.map(s => ({
      summary: s.normalized_text, location: '', reason: '根据该段原文内容独立划分场景。',
      spanIds: [s.id], castIds: ['char:book:0001'],
    })) }
  return { ...value, draft }
}

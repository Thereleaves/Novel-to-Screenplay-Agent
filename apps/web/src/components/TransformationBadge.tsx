import { Tooltip } from 'antd'
import type { MockTransformationType } from '@/mock/types'

const config: Record<MockTransformationType, { className: string; label: string; desc: string }> = {
  QUOTE: { className: 'tf-QUOTE', label: 'QUOTE', desc: '保留原句' },
  PARAPHRASE: { className: 'tf-PARAPHRASE', label: 'PARAPHRASE', desc: '改写' },
  VISUALIZE: { className: 'tf-VISUALIZE', label: 'VISUALIZE', desc: '视觉化' },
  COMPRESS: { className: 'tf-COMPRESS', label: 'COMPRESS', desc: '压缩' },
  ADDITION: { className: 'tf-ADDITION', label: 'ADDITION', desc: 'AI 补充' },
}

interface Props {
  type: MockTransformationType
  rationale?: string | null
}

export default function TransformationBadge({ type, rationale }: Props) {
  const c = config[type]
  return (
    <Tooltip title={rationale ? `${c.desc}：${rationale}` : c.desc}>
      <span
        className={c.className}
        style={{ padding: '2px 8px', borderRadius: 4, fontSize: 11, fontWeight: 600, display: 'inline-block' }}
      >
        {c.label}
      </span>
    </Tooltip>
  )
}

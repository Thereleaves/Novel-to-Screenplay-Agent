import { Tooltip } from 'antd'

const KNOWN_TYPES = ['QUOTE', 'PARAPHRASE', 'VISUALIZE', 'COMPRESS', 'ADDITION'] as const
type TransformType = (typeof KNOWN_TYPES)[number]

const config: Record<TransformType, { className: string; label: string; desc: string }> = {
  QUOTE: { className: 'tf-QUOTE', label: 'QUOTE', desc: '保留原句' },
  PARAPHRASE: { className: 'tf-PARAPHRASE', label: 'PARAPHRASE', desc: '改写' },
  VISUALIZE: { className: 'tf-VISUALIZE', label: 'VISUALIZE', desc: '视觉化' },
  COMPRESS: { className: 'tf-COMPRESS', label: 'COMPRESS', desc: '压缩' },
  ADDITION: { className: 'tf-ADDITION', label: 'ADDITION', desc: 'AI 补充' },
}

interface Props {
  /** transformation_type from the contract (string) — unknown values render as plain text */
  type: string
  rationale?: string | null
}

export default function TransformationBadge({ type, rationale }: Props) {
  const c = config[type as TransformType] ?? {
    className: 'tf-OTHER',
    label: type || 'UNKNOWN',
    desc: '未知变换类型',
  }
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
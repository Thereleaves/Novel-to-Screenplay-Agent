import { LinkOutlined } from '@ant-design/icons'
import { Tooltip } from 'antd'

interface Props {
  spanIds: string[]
  onClick?: (spanId: string) => void
}

export default function SourceSpanLink({ spanIds, onClick }: Props) {
  if (!spanIds || spanIds.length === 0) {
    return <span style={{ color: '#e05555', fontSize: 12 }}>无证据</span>
  }

  return (
    <Tooltip title={`引用 ${spanIds.length} 个原文段落`}>
      <span
        onClick={(e) => {
          e.stopPropagation()
          onClick?.(spanIds[0])
        }}
        style={{ cursor: 'pointer', color: '#6c8aff', fontSize: 12, display: 'inline-flex', alignItems: 'center', gap: 4 }}
      >
        <LinkOutlined />
        {spanIds.length} 个来源
      </span>
    </Tooltip>
  )
}

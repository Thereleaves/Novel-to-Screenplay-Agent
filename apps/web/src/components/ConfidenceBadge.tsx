import { Tag } from 'antd'
import { CheckCircleOutlined, WarningOutlined, ExclamationCircleOutlined } from '@ant-design/icons'

type ConfidenceLevel = 'high' | 'medium' | 'low'

function getLevel(confidence: number): ConfidenceLevel {
  if (confidence >= 0.85) return 'high'
  if (confidence >= 0.7) return 'medium'
  return 'low'
}

const config: Record<ConfidenceLevel, { color: string; icon: React.ReactNode; label: string }> = {
  high: { color: 'success', icon: <CheckCircleOutlined />, label: '高置信度' },
  medium: { color: 'warning', icon: <WarningOutlined />, label: '中置信度' },
  low: { color: 'error', icon: <ExclamationCircleOutlined />, label: '低置信度' },
}

interface Props {
  confidence: number | null
  showValue?: boolean
}

export default function ConfidenceBadge({ confidence, showValue = true }: Props) {
  if (confidence === null) return <Tag>未提供置信度</Tag>
  const level = getLevel(confidence)
  const c = config[level]
  return (
    <Tag color={c.color} icon={c.icon}>
      {showValue ? `${c.label} (${confidence.toFixed(2)})` : c.label}
    </Tag>
  )
}

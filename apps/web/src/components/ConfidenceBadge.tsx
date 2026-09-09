import { Tag } from 'antd'
import { CheckCircleOutlined, WarningOutlined, ExclamationCircleOutlined } from '@ant-design/icons'
import type { MockConfidenceLevel } from '@/mock/types'

function getLevel(confidence: number): MockConfidenceLevel {
  if (confidence >= 0.85) return 'high'
  if (confidence >= 0.7) return 'medium'
  return 'low'
}

const config: Record<MockConfidenceLevel, { color: string; icon: React.ReactNode; label: string }> = {
  high: { color: 'success', icon: <CheckCircleOutlined />, label: '高置信度' },
  medium: { color: 'warning', icon: <WarningOutlined />, label: '中置信度' },
  low: { color: 'error', icon: <ExclamationCircleOutlined />, label: '低置信度' },
}

interface Props {
  confidence: number
  showValue?: boolean
}

export default function ConfidenceBadge({ confidence, showValue = true }: Props) {
  const level = getLevel(confidence)
  const c = config[level]
  return (
    <Tag color={c.color} icon={c.icon}>
      {showValue ? `${c.label} (${confidence.toFixed(2)})` : c.label}
    </Tag>
  )
}

import { Tag } from 'antd'

const KNOWN_LEVELS = ['E1', 'E2', 'E3', 'E4', 'E5'] as const
type EvidenceLevel = (typeof KNOWN_LEVELS)[number]

const config: Record<EvidenceLevel, { color: string; label: string; desc: string }> = {
  E1: { color: 'success', label: 'E1 显式', desc: '原文有明确说话标签' },
  E2: { color: 'processing', label: 'E2 近邻', desc: '上一句点名角色，下一句省略主语' },
  E3: { color: 'cyan', label: 'E3 轮换', desc: '双人连续对话轮换' },
  E4: { color: 'warning', label: 'E4 歧义', desc: '多人同场、无提示对白' },
  E5: { color: 'purple', label: 'E5 旁白', desc: '心理活动或叙述声音' },
}

interface Props {
  /** evidence_level from the contract (string) — unknown values render as plain text */
  level: string
}

export default function EvidenceLevelTag({ level }: Props) {
  const c = config[level as EvidenceLevel] ?? {
    color: 'default',
    label: level || 'UNKNOWN',
    desc: '未知证据等级',
  }
  return <Tag color={c.color} title={c.desc}>{c.label}</Tag>
}
import { Progress, Space, Tag } from 'antd'
import {
  ImportOutlined,
  SearchOutlined,
  AuditOutlined,
  EditOutlined,
  FileTextOutlined,
  SafetyCertificateOutlined,
  ToolOutlined,
  ExportOutlined,
} from '@ant-design/icons'
import type { PhaseVM as Phase } from '@/types/viewModels'

/**
 * Phase 进度组件
 *
 * Uses PhaseVM from the view model layer (aligned with OpenAPI generated types).
 * The adapter layer (src/adapters/) maps raw API DTOs to these view models.
 */

const phaseConfig: Record<Phase, { icon: React.ReactNode; label: string; color: string }> = {
  INGEST: { icon: <ImportOutlined />, label: '文本导入', color: 'blue' },
  ANALYZE: { icon: <SearchOutlined />, label: '结构分析', color: 'cyan' },
  REVIEW: { icon: <AuditOutlined />, label: '人工确认', color: 'gold' },
  ADAPT: { icon: <EditOutlined />, label: '剧本改编', color: 'green' },
  DERIVE: { icon: <FileTextOutlined />, label: '角色本派生', color: 'lime' },
  VERIFY: { icon: <SafetyCertificateOutlined />, label: '一致性检查', color: 'purple' },
  REPAIR: { icon: <ToolOutlined />, label: '目标修复', color: 'magenta' },
  EXPORT: { icon: <ExportOutlined />, label: '导出', color: 'geekblue' },
}

const phaseOrder: Phase[] = ['INGEST', 'ANALYZE', 'REVIEW', 'ADAPT', 'DERIVE', 'VERIFY', 'REPAIR', 'EXPORT']

interface Props {
  currentPhase: Phase
  progress: number
  currentTask?: string
  message?: string
}

export default function StageProgress({ currentPhase, progress, currentTask, message }: Props) {
  const currentIndex = phaseOrder.indexOf(currentPhase)
  const percent = Math.round(progress * 100)

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <Space wrap>
          {phaseOrder.map((phase, idx) => {
            const c = phaseConfig[phase]
            const isCurrent = phase === currentPhase
            const isDone = idx < currentIndex
            return (
              <Tag
                key={phase}
                color={isCurrent ? c.color : isDone ? 'success' : 'default'}
                icon={c.icon}
                style={{ opacity: isCurrent || isDone ? 1 : 0.4 }}
              >
                {c.label}
              </Tag>
            )
          })}
        </Space>
      </div>
      <Progress percent={percent} status={currentPhase === 'EXPORT' ? 'success' : 'active'} />
      {currentTask && (
        <div style={{ color: '#6c8aff', fontSize: 12, marginTop: 8 }}>
          当前任务：{currentTask}
        </div>
      )}
      {message && (
        <div style={{ color: '#9499a8', fontSize: 12, marginTop: 4 }}>{message}</div>
      )}
    </div>
  )
}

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
import type { Stage } from '@/types'

const stageConfig: Record<Stage, { icon: React.ReactNode; label: string; color: string }> = {
  INGEST: { icon: <ImportOutlined />, label: '文本导入', color: 'blue' },
  ANALYZE: { icon: <SearchOutlined />, label: '结构分析', color: 'cyan' },
  REVIEW: { icon: <AuditOutlined />, label: '人工确认', color: 'gold' },
  ADAPT: { icon: <EditOutlined />, label: '剧本改编', color: 'green' },
  DERIVE: { icon: <FileTextOutlined />, label: '角色本派生', color: 'lime' },
  VERIFY: { icon: <SafetyCertificateOutlined />, label: '一致性检查', color: 'purple' },
  REPAIR: { icon: <ToolOutlined />, label: '目标修复', color: 'magenta' },
  EXPORT: { icon: <ExportOutlined />, label: '导出', color: 'geekblue' },
}

const stageOrder: Stage[] = ['INGEST', 'ANALYZE', 'REVIEW', 'ADAPT', 'DERIVE', 'VERIFY', 'REPAIR', 'EXPORT']

interface Props {
  currentStage: Stage
  progress: number
  message?: string
}

export default function StageProgress({ currentStage, progress, message }: Props) {
  const currentIndex = stageOrder.indexOf(currentStage)
  const percent = Math.round(progress * 100)

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <Space wrap>
          {stageOrder.map((stage, idx) => {
            const c = stageConfig[stage]
            const isCurrent = stage === currentStage
            const isDone = idx < currentIndex
            return (
              <Tag
                key={stage}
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
      <Progress percent={percent} status={currentStage === 'EXPORT' ? 'success' : 'active'} />
      {message && (
        <div style={{ color: '#9499a8', fontSize: 12, marginTop: 8 }}>{message}</div>
      )}
    </div>
  )
}

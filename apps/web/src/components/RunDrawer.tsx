import { Drawer, Badge, Space, Tag, Typography, List, Button, Divider, Tooltip, Alert } from 'antd'
import {
  ThunderboltOutlined,
  ClockCircleOutlined,
  ReloadOutlined,
  ExclamationCircleOutlined,
  WarningOutlined,
  InfoCircleOutlined,
} from '@ant-design/icons'
import { useStore } from '@/store/useStore'
import StageProgress from './StageProgress'
import { getValidationReport } from '@/services/screenplayService'
import type { MockIssueSeverity as IssueSeverity } from '@/mock/types'

const { Text, Title } = Typography

const severityConfig: Record<IssueSeverity, { color: string; icon: React.ReactNode; label: string }> = {
  error: { color: 'red', icon: <ExclamationCircleOutlined />, label: '错误' },
  warning: { color: 'orange', icon: <WarningOutlined />, label: '警告' },
  info: { color: 'blue', icon: <InfoCircleOutlined />, label: '提示' },
}

export default function RunDrawer() {
  const { drawerOpen, setDrawerOpen, currentRun } = useStore()
  const issues = getValidationReport().issues

  if (!currentRun) return null

  const pendingCount = issues.filter((i) => i.severity === 'error').length
  const warningCount = issues.filter((i) => i.severity === 'warning').length

  return (
    <Drawer
      title={
        <Space>
          <ThunderboltOutlined style={{ color: '#6c8aff' }} />
          <span>运行状态</span>
          {currentRun.status === 'RUNNING' && <Badge status="processing" text="运行中" />}
          {currentRun.status === 'WAITING_REVIEW' && <Badge status="warning" text="待确认" />}
          {currentRun.status === 'FAILED' && <Badge status="error" text="失败" />}
          {currentRun.status === 'COMPLETED' && <Badge status="success" text="成功" />}
        </Space>
      }
      placement="right"
      open={drawerOpen}
      onClose={() => setDrawerOpen(false)}
      width={480}
      extra={
        <Tag style={{ fontSize: 11 }} color="default">
          ⚠️ Mock / Provisional
        </Tag>
      }
    >
      <div style={{ marginBottom: 24 }}>
        <Title level={5}>当前阶段</Title>
        <StageProgress
          currentPhase={currentRun.phase}
          currentTask={currentRun.task}
          progress={currentRun.progress}
          message={currentRun.message}
        />
      </div>

      <Divider />

      <div style={{ marginBottom: 24 }}>
        <Title level={5}>运行指标</Title>
        <Space direction="vertical" style={{ width: '100%' }}>
          <Space>
            <ClockCircleOutlined style={{ color: '#9499a8' }} />
            <Text type="secondary">耗时：{currentRun.latency_ms ? `${(currentRun.latency_ms / 1000).toFixed(1)}s` : '—'}</Text>
          </Space>
          <Space>
            <Text type="secondary">Token：输入 {currentRun.token_usage?.input.toLocaleString()} / 输出 {currentRun.token_usage?.output.toLocaleString()}</Text>
          </Space>
          <Space>
            <Text type="secondary">待确认项：{currentRun.pending_review_count}</Text>
          </Space>
        </Space>
      </div>

      <Divider />

      <div style={{ marginBottom: 24 }}>
        <Title level={5}>
          <Space>
            <span>问题列表</span>
            {pendingCount > 0 && <Tag color="red">{pendingCount} 错误</Tag>}
            {warningCount > 0 && <Tag color="orange">{warningCount} 警告</Tag>}
          </Space>
        </Title>
        <List
          size="small"
          dataSource={issues}
          renderItem={(item) => {
            const sc = severityConfig[item.severity]
            return (
              <List.Item>
                <Space align="start" style={{ width: '100%' }}>
                  <Tag color={sc.color} icon={sc.icon}>{sc.label}</Tag>
                  <div>
                    <div style={{ fontSize: 13 }}>{item.message}</div>
                    {item.suggestion && (
                      <div style={{ fontSize: 12, color: '#6b7080', marginTop: 4 }}>
                        建议：{item.suggestion}
                      </div>
                    )}
                  </div>
                </Space>
              </List.Item>
            )
          }}
        />
      </div>

      {currentRun.status === 'FAILED' && (
        <div style={{ marginBottom: 24 }}>
          <Alert
            type="error"
            message={currentRun.error ?? '运行失败'}
            description="已保留已完成产物，可从最近 checkpoint 恢复。"
            showIcon
          />
          <Button
            type="primary"
            icon={<ReloadOutlined />}
            style={{ marginTop: 12, width: '100%' }}
          >
            重试失败阶段
          </Button>
        </div>
      )}

      {currentRun.status === 'RUNNING' && (
        <Tooltip title="任务运行中，完成后自动刷新">
          <Button disabled block>运行中，请等待…</Button>
        </Tooltip>
      )}
    </Drawer>
  )
}

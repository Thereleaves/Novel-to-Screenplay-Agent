import { useState, useEffect } from 'react'
import { Drawer, Badge, Space, Tag, Typography, List, Button, Divider, Alert, Spin, message } from 'antd'
import {
  ThunderboltOutlined,
  ReloadOutlined,
  ExclamationCircleOutlined,
  WarningOutlined,
  InfoCircleOutlined,
  CheckCircleOutlined,
} from '@ant-design/icons'
import { useStore } from '@/store/useStore'
import StageProgress from './StageProgress'
import { USE_MOCK_API, ApiError } from '@/api/client'
import type { RunStatusVM, ValidationIssueVM } from '@/types/viewModels'

const { Text, Title } = Typography

const severityConfig: Record<ValidationIssueVM['severity'], { color: string; icon: React.ReactNode; label: string }> = {
  error: { color: 'red', icon: <ExclamationCircleOutlined />, label: '错误' },
  warning: { color: 'orange', icon: <WarningOutlined />, label: '警告' },
  info: { color: 'blue', icon: <InfoCircleOutlined />, label: '提示' },
}

export default function RunDrawer() {
  const {
    drawerOpen, setDrawerOpen, currentRun, stopRunPolling, runPollingInterval,
    loadRunResults,
    validationReport, error: runtimeError,
  } = useStore()
  const issues = validationReport?.issues ?? []
  const [issuesLoading, setIssuesLoading] = useState(false)

  useEffect(() => {
    if (!drawerOpen || !currentRun) return

    const loadReport = async () => {
      setIssuesLoading(true)
      try {
        await loadRunResults(currentRun.runId)
      } catch (err) {
        // Not ready / feature_not_available — the drawer renders an empty list
        if (!(err instanceof ApiError && err.isFeatureNotAvailable)) {
          message.error(err instanceof Error ? err.message : '加载验证报告失败')
        }
      } finally {
        setIssuesLoading(false)
      }
    }

    loadReport()
  }, [drawerOpen, currentRun?.runId, currentRun?.phase, currentRun?.status, loadRunResults])

  // Clean up polling when drawer closes and run is terminal
  useEffect(() => {
    if (!drawerOpen && currentRun) {
      const status = currentRun.status
      if (status === 'COMPLETED' || status === 'FAILED' || status === 'WAITING_REVIEW') {
        stopRunPolling()
      }
    }
  }, [drawerOpen, currentRun, stopRunPolling])

  // Stop polling on component unmount (e.g. navigating away while run is active)
  useEffect(() => {
    return () => {
      stopRunPolling()
    }
  }, [stopRunPolling])

  if (!currentRun) return null

  const run: RunStatusVM = currentRun

  const pendingCount = issues.filter((i) => i.severity === 'error').length
  const warningCount = issues.filter((i) => i.severity === 'warning').length

  const isPolling = runPollingInterval !== null

  const handleManualRefresh = async () => {
    try {
      const { loadCurrentRun } = useStore.getState()
      await loadCurrentRun(run.runId)
      const error = useStore.getState().error
      if (error) throw new Error(error)
      message.success('状态已刷新')
    } catch (err) {
      message.error(err instanceof Error ? err.message : '刷新失败')
    }
  }

  return (
    <Drawer
      title={
        <Space>
          <ThunderboltOutlined style={{ color: '#6c8aff' }} />
          <span>运行状态</span>
          {run.status === 'RUNNING' && <Badge status="processing" text="运行中" />}
          {run.status === 'WAITING_REVIEW' && <Badge status="warning" text="待确认" />}
          {run.status === 'FAILED' && <Badge status="error" text="失败" />}
          {run.status === 'COMPLETED' && <Badge status="success" text="成功" />}
          {run.status === 'PENDING' && <Badge status="default" text="等待中" />}
        </Space>
      }
      placement="right"
      open={drawerOpen}
      onClose={() => setDrawerOpen(false)}
      width={480}
      extra={
        <Space>
          {USE_MOCK_API && (
            <Tag style={{ fontSize: 11 }} color="gold">
              Mock 模式
            </Tag>
          )}
          {isPolling && (
            <Tag style={{ fontSize: 11 }} color="blue">
              实时更新中
            </Tag>
          )}
        </Space>
      }
    >
      <div style={{ marginBottom: 24 }}>
        <Title level={5}>当前阶段</Title>
        <StageProgress
          currentPhase={run.phase}
          currentTask={run.task}
          progress={run.progress}
        />
      </div>

      <Divider />

      <div style={{ marginBottom: 24 }}>
        <Title level={5}>运行信息</Title>
        <Space direction="vertical" style={{ width: '100%' }} size="small">
          <Space>
            <Text type="secondary">运行 ID：</Text>
            <Text code>{run.runId}</Text>
          </Space>
          <Space>
            <Text type="secondary">进度：</Text>
            <Text>{Math.round(run.progress * 100)}%</Text>
          </Space>
          <Space>
            <Text type="secondary">需人工确认：</Text>
            {run.reviewRequired ? (
              <Tag color="orange">是</Tag>
            ) : (
              <Tag color="default">否</Tag>
            )}
          </Space>
          {run.resultArtifactId && (
            <Space>
              <Text type="secondary">产物 ID：</Text>
              <Text code>{run.resultArtifactId}</Text>
            </Space>
          )}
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
        {issuesLoading ? (
          <div style={{ textAlign: 'center', padding: '24px 0' }}>
            <Spin size="small" tip="加载中..." />
          </div>
        ) : runtimeError ? (
          <Alert type="error" message={runtimeError} showIcon />
        ) : !validationReport ? (
          <p>校验报告尚未就绪</p>
        ) : issues.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '24px 0', color: '#6b7080' }}>
            <CheckCircleOutlined style={{ color: '#52c41a', fontSize: 32 }} />
            <p style={{ marginTop: 8 }}>暂无问题</p>
          </div>
        ) : (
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
        )}
      </div>

      {run.status === 'FAILED' && run.error && (
        <div style={{ marginBottom: 24 }}>
          <Alert
            type="error"
            message={run.error.message || '运行失败'}
            description={
              <Space direction="vertical" size="small">
                {run.error.code && <div>错误码：{run.error.code}</div>}
                {run.error.phase && <div>阶段：{run.error.phase}</div>}
                {run.error.task && <div>任务：{run.error.task}</div>}
                {run.error.retryable && <div>可重试</div>}
              </Space>
            }
            showIcon
          />
          {run.error.retryable && (
            <Button
              disabled
              title="重试失败阶段尚未接入后端"
              type="primary"
              icon={<ReloadOutlined />}
              style={{ marginTop: 12, width: '100%' }}
            >
              重试失败阶段
            </Button>
          )}
        </div>
      )}

      {run.status === 'RUNNING' && (
        <Space direction="vertical" style={{ width: '100%' }}>
          <Alert
            type="info"
            showIcon
            message="任务运行中"
            description={isPolling ? '状态自动更新中，完成后将通知您。' : '可手动刷新查看最新状态。'}
          />
          <Button icon={<ReloadOutlined />} block onClick={handleManualRefresh}>
            手动刷新
          </Button>
        </Space>
      )}

      {run.status === 'WAITING_REVIEW' && (
        <Alert
          type="warning"
          showIcon
          message="等待人工确认"
          description="部分分析结果需要您的确认后才能继续下一步。"
        />
      )}

      {run.status === 'COMPLETED' && (
        <Alert
          type="success"
          showIcon
          message="本轮执行完成"
          description="请查看本轮产物与校验报告；完成状态不代表所有校验均通过。"
        />
      )}
    </Drawer>
  )
}

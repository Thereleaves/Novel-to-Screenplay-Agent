import { useState, useEffect } from 'react'
import { Card, Row, Col, Space, Tag, Typography, Empty, Button, Table, Spin, message, Result } from 'antd'
import {
  BookOutlined, UserOutlined, DownloadOutlined,
  EnvironmentOutlined, AimOutlined,
} from '@ant-design/icons'
import { useParams } from 'react-router-dom'
import { useStore } from '@/store/useStore'
import { ApiError } from '@/api/client'
import VersionMeta from '@/components/VersionMeta'
import ExportPanel from '@/components/ExportPanel'
import { resultAvailability } from '@/utils/resultAvailability'

const { Title, Text } = Typography

export default function RolebookPage() {
  const { projectId } = useParams<{ projectId: string }>()
  const {
    currentRun,
    screenplay,
    validationReport,
    rolebooks,
    rolebookLoading,
    rolebookNotAvailable,
    characters,
    charactersLoading,
    charactersNotAvailable,
    loadRunResults,
    loadStoryStructure,
    error: runtimeError,
  } = useStore()
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedCharId, setSelectedCharId] = useState('')
  const [filterScene, setFilterScene] = useState<string | null>(null)
  const [showExport, setShowExport] = useState(false)

  useEffect(() => {
    if (!projectId) return
    const loadData = async () => {
      setLoading(true)
      setError(null)
      try {
        // Runtime five-endpoint consumption via store: run results → rolebooks,
        // structure snapshot → characters.  No scheduled run (no runId) sets
        // the *NotAvailable flags so the page renders "暂未接通".
        await Promise.all([
          loadRunResults(currentRun?.projectId === projectId ? currentRun.runId : ''),
          loadStoryStructure(currentRun?.projectId === projectId ? currentRun.runId : ''),
        ])

        const state = useStore.getState()
        if (state.rolebookNotAvailable || state.charactersNotAvailable) {
          setLoading(false)
          return
        }

        if (state.rolebooks.length > 0) {
          setSelectedCharId(state.rolebooks[0].character_id)
        }
      } catch (err) {
        const isNotAvailable = err instanceof ApiError && err.isFeatureNotAvailable
        if (!isNotAvailable) {
          const msg = err instanceof Error ? err.message : '加载角色本失败'
          setError(msg)
          message.error(msg)
        }
      } finally {
        setLoading(false)
      }
    }
    loadData()
  }, [projectId, currentRun?.runId, loadRunResults, loadStoryStructure])

  const availableCharacters = (characters ?? []).filter((c) =>
    rolebooks.some((r) => r.character_id === c.id),
  )

  const rolebook = rolebooks.find((r) => r.character_id === selectedCharId)
  const character = (characters ?? []).find((c) => c.id === selectedCharId)

  if (loading || rolebookLoading || charactersLoading) {
    return (
      <div className="page-container" style={{ textAlign: 'center', paddingTop: 120 }}>
        <Spin tip="加载中..." />
      </div>
    )
  }

  if (rolebookNotAvailable || charactersNotAvailable) {
    return (
      <div className="page-container" style={{ paddingTop: 80 }}>
        <Result
          status="info"
          title="当前暂无可查看的角色本"
          subTitle={resultAvailability(currentRun?.projectId === projectId ? currentRun : null)}
        />
      </div>
    )
  }

  if (error || runtimeError) {
    return (
      <div className="page-container" style={{ textAlign: 'center', paddingTop: 120 }}>
        <Empty description={currentRun?.projectId === projectId && currentRun?.status === 'FAILED' ? resultAvailability(currentRun) : error || runtimeError} />
      </div>
    )
  }

  if (!rolebook || !character || !characters) {
    return (
      <div className="page-container">
        <Empty description={resultAvailability(currentRun?.projectId === projectId ? currentRun : null)} />
      </div>
    )
  }

  const filteredLines = filterScene
    ? rolebook.lines.filter((l) => l.scene_id === filterScene)
    : rolebook.lines

  const columns = [
    {
      title: '场景',
      dataIndex: 'scene_id',
      width: 100,
      render: (sceneId: string) => {
        const entry = rolebook.scene_entries.find((e) => e.scene_id === sceneId)
        return (
          <Tag color="blue">
            第 {entry?.scene_number ?? '?'} 场
          </Tag>
        )
      },
    },
    {
      title: '接话提示',
      dataIndex: 'cue_before',
      width: 180,
      render: (cue: string) => (
        <Text type="secondary" style={{ fontSize: 12, fontStyle: 'italic' }}>
          {cue}
        </Text>
      ),
    },
    {
      title: '台词',
      dataIndex: 'text',
      render: (text: string) => (
        <Text style={{ fontWeight: 500 }}>{text}</Text>
      ),
    },
    {
      title: '情绪',
      dataIndex: 'emotion',
      width: 120,
      render: (emotion: string) => (
        <Tag color="magenta">{emotion}</Tag>
      ),
    },
    {
      title: '行 ID',
      dataIndex: 'line_id',
      width: 90,
      render: (id: string) => (
        <Text type="secondary" style={{ fontSize: 11 }}>{id}</Text>
      ),
    },
  ]

  return (
    <div className="page-container">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <h1 className="page-title" style={{ margin: 0 }}>角色本</h1>
        <Button icon={<DownloadOutlined />} type="primary" disabled={!screenplay} onClick={() => setShowExport(!showExport)}>
          {showExport ? '收起导出' : '导出角色本'}
        </Button>
      </div>

      {showExport && screenplay && <ExportPanel key={`${currentRun?.runId}:${selectedCharId}`}
        screenplay={screenplay} characters={characters} rolebook={rolebook}
        initialScope="rolebook" projectId={projectId ?? ''} run={currentRun} validation={validationReport} />}

      <div style={{ marginBottom: 16 }}>
        <Space wrap>
          {availableCharacters.map((c) => (
            <Button
              key={c.id}
              type={selectedCharId === c.id ? 'primary' : 'default'}
              icon={<UserOutlined />}
              onClick={() => { setSelectedCharId(c.id); setFilterScene(null) }}
            >
              {c.name}
              <Tag style={{ marginLeft: 8 }} color={c.role_type === 'protagonist' ? 'gold' : 'cyan'}>
                {c.role_type === 'protagonist' ? '主角' : '配角'}
              </Tag>
            </Button>
          ))}
        </Space>
      </div>

      <div style={{ marginBottom: 16 }}>
        <VersionMeta
          version={rolebook.version}
          diffSummary={`共 ${rolebook.lines.length} 条台词`}
        />
      </div>

      <Row gutter={16}>
        <Col xs={24} lg={8}>
          <Card title={<Space><AimOutlined /> 角色信息</Space>} size="small">
            <Space direction="vertical" size="small" style={{ width: '100%' }}>
              <div>
                <Title level={5}>{character.name}</Title>
                <Space wrap>
                  {character.aliases.map((a) => (
                    <Tag key={a}>{a}</Tag>
                  ))}
                </Space>
              </div>
              <div>
                <Text type="secondary">特质</Text>
                <div>
                  {character.traits.map((t) => (
                    <Tag key={t} color="purple">{t}</Tag>
                  ))}
                </div>
              </div>
              <div>
                <Text type="secondary">知识边界</Text>
                <ul style={{ margin: '4px 0', paddingLeft: 16 }}>
                  {character.knowledge.map((k) => (
                    <li key={k} style={{ fontSize: 12, color: '#9499a8' }}>{k}</li>
                  ))}
                </ul>
              </div>
            </Space>
          </Card>

          <Card title={<Space><EnvironmentOutlined /> 场景摘要</Space>} size="small" style={{ marginTop: 12 }}>
            <Space direction="vertical" size="small" style={{ width: '100%' }}>
              {rolebook.scene_entries.map((entry) => (
                <div
                  key={entry.scene_id}
                  style={{
                    padding: '6px 8px',
                    borderRadius: 6,
                    background: filterScene === entry.scene_id ? 'rgba(108,138,255,0.15)' : 'transparent',
                    cursor: 'pointer',
                  }}
                  onClick={() => setFilterScene(filterScene === entry.scene_id ? null : entry.scene_id)}
                >
                  <Space>
                    <Tag color="blue">第 {entry.scene_number} 场</Tag>
                    <Text type="secondary" style={{ fontSize: 12 }}>{entry.location}</Text>
                  </Space>
                  <div style={{ fontSize: 12, color: '#9499a8', marginTop: 2 }}>{entry.goal}</div>
                </div>
              ))}
            </Space>
          </Card>
        </Col>

        <Col xs={24} lg={16}>
          <Card
            title={
              <Space>
                <BookOutlined />
                <span>{character.name} 的台词</span>
                {filterScene && <Tag color="blue">已筛选场景</Tag>}
              </Space>
            }
            extra={
              filterScene && (
                <Button size="small" type="link" onClick={() => setFilterScene(null)}>
                  清除筛选
                </Button>
              )
            }
          >
            <Table
              dataSource={filteredLines}
              columns={columns}
              rowKey="line_id"
              pagination={false}
              size="small"
              scroll={{ x: 700 }}
            />
          </Card>
        </Col>
      </Row>
    </div>
  )
}

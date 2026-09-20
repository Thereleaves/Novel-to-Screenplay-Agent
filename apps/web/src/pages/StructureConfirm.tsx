import { useState } from 'react'
import {
  Card, Row, Col, Tree, Table, Tag, Space, Button, Input, Select, Tabs, Badge,
  Typography, Empty, message, Popconfirm, Tooltip, Statistic, Alert,
} from 'antd'
import {
  ApartmentOutlined, TeamOutlined, MessageOutlined, WarningOutlined,
  MergeOutlined, ForkOutlined, SaveOutlined, CheckCircleOutlined,
  ExclamationCircleOutlined, FilterOutlined,
} from '@ant-design/icons'
import { useStore } from '@/store/useStore'
import { getStoryStructure, getSourceSpans } from '@/services/structureService'
import ConfidenceBadge from '@/components/ConfidenceBadge'
import EvidenceLevelTag from '@/components/EvidenceLevelTag'
import ImpactPreview from '@/components/ImpactPreview'
import type { MockCharacter, MockDialogueLine, MockScene, MockStoryStructure } from '@/mock/types'

const { Title, Text } = Typography

type TabKey = 'scenes' | 'characters' | 'dialogues' | 'pending'

export default function StructureConfirm() {
  const { storyStructure } = useStore()
  const structure: MockStoryStructure = storyStructure ?? getStoryStructure()
  const spans = getSourceSpans()

  const [activeTab, setActiveTab] = useState<TabKey>('scenes')
  const [selectedSceneId, setSelectedSceneId] = useState<string>(structure.scenes[0]?.id ?? '')
  const [characters, setCharacters] = useState<MockCharacter[]>(structure.characters)
  const [dialogues, setDialogues] = useState<MockDialogueLine[]>(structure.dialogues)
  const [editingAlias, setEditingAlias] = useState<Record<string, string[]>>({})
  const [showImpact, setShowImpact] = useState(false)

  const selectedScene = structure.scenes.find((s) => s.id === selectedSceneId)
  const sceneDialogues = dialogues.filter((d) => d.scene_id === selectedSceneId)
  const pendingItems = dialogues.filter((d) => d.confidence < 0.7 || d.review_status === 'PENDING')
  const pendingCharacters = characters.filter((c) => c.confidence < 0.8 || c.review_status === 'PENDING')
  const allPending = [...pendingItems, ...pendingCharacters]

  const sceneTreeData = structure.scenes.map((scene, idx) => ({
    key: scene.id,
    title: (
      <Space>
        <Text>场景 {idx + 1}</Text>
        <Text type="secondary" style={{ fontSize: 12 }}>{scene.location}</Text>
        <Badge count={scene.cast_ids.length} size="small" style={{ background: '#6c8aff' }} />
      </Space>
    ),
  }))

  const handleReassignSpeaker = (lineId: string, newSpeakerId: string) => {
    setDialogues((prev) =>
      prev.map((d) =>
        d.id === lineId ? { ...d, speaker_id: newSpeakerId, review_status: 'CONFIRMED' } : d,
      ),
    )
    message.success(`台词 ${lineId} 已改派`)
  }

  const handleRenameCharacter = (charId: string, newName: string) => {
    setCharacters((prev) =>
      prev.map((c) => (c.id === charId ? { ...c, name: newName } : c)),
    )
    message.success('角色名已更新')
  }

  const handleAliasChange = (charId: string, aliases: string[]) => {
    setCharacters((prev) =>
      prev.map((c) => (c.id === charId ? { ...c, aliases } : c)),
    )
  }

  const handleSaveCorrections = () => {
    message.success('修正规则已保存，正在重算受影响产物…')
    setShowImpact(false)
    useStore.getState().setDrawerOpen(true)
  }

  const characterColumns = [
    {
      title: '角色名',
      dataIndex: 'name',
      width: 140,
      render: (name: string, record: MockCharacter) => (
        <Input
          value={name}
          size="small"
          onChange={(e) => handleRenameCharacter(record.id, e.target.value)}
          style={{ width: '100%' }}
        />
      ),
    },
    {
      title: '别名',
      dataIndex: 'aliases',
      render: (aliases: string[], record: MockCharacter) => (
        <Select
          mode="tags"
          value={aliases}
          size="small"
          style={{ width: '100%', minWidth: 200 }}
          placeholder="输入别名后回车"
          onChange={(val: string[]) => handleAliasChange(record.id, val)}
        />
      ),
    },
    {
      title: '类型',
      dataIndex: 'role_type',
      width: 90,
      render: (type: string) => {
        const map: Record<string, { color: string; label: string }> = {
          protagonist: { color: 'gold', label: '主角' },
          supporting: { color: 'cyan', label: '配角' },
          extra: { color: 'default', label: '群演' },
        }
        const c = map[type] ?? { color: 'default', label: type }
        return <Tag color={c.color}>{c.label}</Tag>
      },
    },
    {
      title: '置信度',
      dataIndex: 'confidence',
      width: 120,
      render: (v: number) => <ConfidenceBadge confidence={v} />,
    },
  ]

  const dialogueColumns = [
    {
      title: '台词',
      dataIndex: 'text',
      render: (text: string) => <Text style={{ fontSize: 13 }}>{text}</Text>,
    },
    {
      title: '说话人',
      dataIndex: 'speaker_id',
      width: 140,
      render: (speakerId: string, record: MockDialogueLine) => (
        <Select
          value={speakerId}
          size="small"
          style={{ width: '100%' }}
          options={characters.map((c) => ({ value: c.id, label: c.name }))}
          onChange={(val) => handleReassignSpeaker(record.id, val)}
        />
      ),
    },
    {
      title: '证据',
      dataIndex: 'evidence_level',
      width: 80,
      render: (level: string) => <EvidenceLevelTag level={level as any} />,
    },
    {
      title: '置信度',
      dataIndex: 'confidence',
      width: 120,
      render: (v: number) => <ConfidenceBadge confidence={v} />,
    },
    {
      title: '状态',
      dataIndex: 'review_status',
      width: 90,
      render: (status: string) =>
        status === 'CONFIRMED' ? (
          <Tag color="success" icon={<CheckCircleOutlined />}>已确认</Tag>
        ) : (
          <Tag color="warning" icon={<ExclamationCircleOutlined />}>待确认</Tag>
        ),
    },
  ]

  const pendingColumns = [
    {
      title: '类型',
      dataIndex: 'item_type',
      width: 80,
      render: (type: string) => (
        <Tag color={type === '台词' ? 'cyan' : 'purple'}>{type}</Tag>
      ),
    },
    {
      title: '内容',
      dataIndex: 'text',
      render: (text: string) => <Text style={{ fontSize: 13 }}>{text}</Text>,
    },
    {
      title: '问题',
      dataIndex: 'issue',
      width: 150,
      render: (issue: string) => <Text type="warning" style={{ fontSize: 12 }}>{issue}</Text>,
    },
    {
      title: '置信度',
      dataIndex: 'confidence',
      width: 120,
      render: (v: number) => <ConfidenceBadge confidence={v} />,
    },
    {
      title: '操作',
      width: 100,
      render: (_: any, record: any) => (
        <Button size="small" type="link" onClick={() => {
          if (record.item_type === '台词') {
            setActiveTab('dialogues')
            setSelectedSceneId(record.scene_id)
          } else {
            setActiveTab('characters')
          }
        }}>
          处理
        </Button>
      ),
    },
  ]

  const pendingData = [
    ...pendingItems.map((d) => ({
      key: d.id,
      item_type: '台词',
      text: d.text,
      issue: `说话人置信度 ${(d.confidence * 100).toFixed(0)}%`,
      confidence: d.confidence,
      scene_id: d.scene_id,
    })),
    ...pendingCharacters.map((c) => ({
      key: c.id,
      item_type: '角色',
      text: `${c.name}（别名：${c.aliases.join('、')}）`,
      issue: `角色识别置信度 ${(c.confidence * 100).toFixed(0)}%`,
      confidence: c.confidence,
      scene_id: null,
    })),
  ].sort((a, b) => a.confidence - b.confidence)

  return (
    <div className="page-container">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <h1 className="page-title" style={{ margin: 0 }}>结构确认</h1>
        <Space>
          <Button icon={<MergeOutlined />}>合并场景</Button>
          <Button icon={<ForkOutlined />}>拆分场景</Button>
          <Button
            type="primary"
            icon={<SaveOutlined />}
            onClick={() => setShowImpact(true)}
            disabled={allPending.length === 0}
          >
            保存修正 ({allPending.length})
          </Button>
        </Space>
      </div>

      {showImpact && (
        <div style={{ marginBottom: 16 }}>
          <ImpactPreview
            impacts={[
              { type: '场景', count: 3 },
              { type: '台词', count: 2 },
              { type: '角色本', count: 2 },
            ]}
            onConfirm={handleSaveCorrections}
            onCancel={() => setShowImpact(false)}
          />
        </div>
      )}

      <Row gutter={16}>
        <Col xs={24} lg={6}>
          <Card
            title={<Space><ApartmentOutlined /> 场景树</Space>}
            size="small"
            style={{ height: 'fit-content' }}
          >
            <Tree
              treeData={sceneTreeData}
              selectedKeys={selectedSceneId ? [selectedSceneId] : []}
              onSelect={(keys) => keys[0] && setSelectedSceneId(keys[0] as string)}
            />
            {selectedScene && (
              <div style={{ marginTop: 12, padding: '8px 0', borderTop: '1px solid #2d3142' }}>
                <Space direction="vertical" size="small" style={{ width: '100%' }}>
                  <Text type="secondary">地点：{selectedScene.location}</Text>
                  <Text type="secondary">时间：{selectedScene.time_of_day === 'NIGHT' ? '夜' : '日'}</Text>
                  <Text type="secondary">角色：{selectedScene.cast_ids.map((id) => characters.find((c) => c.id === id)?.name).filter(Boolean).join('、')}</Text>
                  <Text type="secondary" style={{ fontSize: 12 }}>{selectedScene.summary}</Text>
                </Space>
              </div>
            )}
          </Card>
        </Col>

        <Col xs={24} lg={18}>
          <Card>
            <Tabs
              activeKey={activeTab}
              onChange={(k) => setActiveTab(k as TabKey)}
              items={[
                {
                  key: 'scenes',
                  label: <span><ApartmentOutlined /> 场景详情</span>,
                  children: (
                    <div>
                      {selectedScene ? (
                        <Space direction="vertical" size="middle" style={{ width: '100%' }}>
                          <div>
                            <Title level={5}>场景摘要</Title>
                            <Text>{selectedScene.summary}</Text>
                          </div>
                          <div>
                            <Title level={5}>事件节拍</Title>
                            {selectedScene.beats.map((beat) => (
                              <Tag key={beat.id} style={{ marginBottom: 4 }}>{beat.text}</Tag>
                            ))}
                          </div>
                          <div>
                            <Title level={5}>原文引用</Title>
                            {selectedScene.source_span_ids.map((spanId) => {
                              const span = spans.find((s) => s.id === spanId)
                              return span ? (
                                <div
                                  key={spanId}
                                  className="span-highlight"
                                  style={{ display: 'block', margin: '4px 0' }}
                                >
                                  <Text type="secondary" style={{ fontSize: 11 }}>{spanId}</Text>
                                  <div>{span.text}</div>
                                </div>
                              ) : null
                            })}
                          </div>
                        </Space>
                      ) : (
                        <Empty description="请选择一个场景" />
                      )}
                    </div>
                  ),
                },
                {
                  key: 'characters',
                  label: <span><TeamOutlined /> 角色表 ({characters.length})</span>,
                  children: (
                    <Table
                      dataSource={characters}
                      columns={characterColumns}
                      rowKey="id"
                      pagination={false}
                      size="small"
                    />
                  ),
                },
                {
                  key: 'dialogues',
                  label: <span><MessageOutlined /> 台词表 ({sceneDialogues.length})</span>,
                  children: (
                    <div>
                      <Alert
                        type="info"
                        message={`当前场景：${selectedScene?.location ?? '未选择'}`}
                        style={{ marginBottom: 12 }}
                      />
                      <Table
                        dataSource={sceneDialogues}
                        columns={dialogueColumns}
                        rowKey="id"
                        pagination={false}
                        size="small"
                        scroll={{ x: 700 }}
                      />
                    </div>
                  ),
                },
                {
                  key: 'pending',
                  label: (
                    <span>
                      <WarningOutlined />
                      <span> 待确认队列</span>
                      <Badge count={pendingData.length} size="small" offset={[4, -2]} color="#e05555" />
                    </span>
                  ),
                  children: (
                    <div>
                      <Alert
                        type="warning"
                        message="低置信度项按置信度升序排列"
                        description="建议优先处理置信度最低、影响范围最大的歧义项。"
                        showIcon
                        style={{ marginBottom: 12 }}
                      />
                      <Table
                        dataSource={pendingData}
                        columns={pendingColumns}
                        rowKey="key"
                        pagination={false}
                        size="small"
                      />
                    </div>
                  ),
                },
              ]}
            />
          </Card>
        </Col>
      </Row>
    </div>
  )
}

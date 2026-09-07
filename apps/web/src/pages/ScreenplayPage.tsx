import { useState } from 'react'
import { Card, Row, Col, Menu, Typography, Space, Tag, Button, Empty, Divider, Tooltip } from 'antd'
import {
  EditOutlined, TeamOutlined, LinkOutlined, ExportOutlined,
  FileTextOutlined, ScissorOutlined, DownloadOutlined,
} from '@ant-design/icons'
import { useStore } from '@/store/useStore'
import { mockScreenplay, mockCharacters, mockSourceSpans } from '@/mock/data'
import VersionMeta from '@/components/VersionMeta'
import TransformationBadge from '@/components/TransformationBadge'
import ConfidenceBadge from '@/components/ConfidenceBadge'
import type { ScreenplayBlock, BlockType } from '@/types'

const { Title, Text, Paragraph } = Typography

const blockStyleMap: Record<BlockType, { fontWeight: string; fontSize: string; padding: string; color: string }> = {
  heading: { fontWeight: '700', fontSize: '16px', padding: '16px 0 8px', color: '#6c8aff' },
  action: { fontWeight: '400', fontSize: '14px', padding: '4px 0', color: '#9499a8' },
  dialogue: { fontWeight: '400', fontSize: '14px', padding: '4px 0 4px 16px', color: '#e2e4ea' },
  voice_over: { fontWeight: '400', fontSize: '14px', padding: '4px 0 4px 16px', color: '#f0a868' },
}

export default function ScreenplayPage() {
  const { currentProject } = useStore()
  const screenplay = mockScreenplay
  const [selectedSceneIdx, setSelectedSceneIdx] = useState(0)
  const [selectedBlockId, setSelectedBlockId] = useState<string | null>(null)

  const scene = screenplay.scenes[selectedSceneIdx]
  const sceneCast = scene?.cast_ids.map((id) => mockCharacters.find((c) => c.id === id)).filter(Boolean) ?? []

  const renderBlock = (block: ScreenplayBlock) => {
    const style = blockStyleMap[block.block_type]
    const speaker = block.speaker_id ? mockCharacters.find((c) => c.id === block.speaker_id) : null
    const isActive = block.block_id === selectedBlockId

    return (
      <div
        key={block.block_id}
        className={isActive ? 'block-active' : 'block-highlight'}
        style={{
          ...style,
          borderLeft: isActive ? '3px solid #4fd1a5' : '3px solid transparent',
          cursor: 'pointer',
          marginLeft: -3,
        }}
        onClick={() => setSelectedBlockId(block.block_id)}
      >
        {block.block_type === 'dialogue' && speaker && (
          <div style={{ fontSize: 12, color: '#6c8aff', marginBottom: 2 }}>
            <strong>{speaker.name}</strong>
            {block.line_id && <span style={{ color: '#6b7080', marginLeft: 8 }}>{block.line_id}</span>}
          </div>
        )}
        {block.block_type === 'voice_over' && speaker && (
          <div style={{ fontSize: 12, color: '#f0a868', marginBottom: 2 }}>
            <strong>{speaker.name}（旁白）</strong>
          </div>
        )}
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: 8 }}>
          <span style={{ flex: 1 }}>{block.text}</span>
          <Space direction="vertical" size={0} style={{ flexShrink: 0 }}>
            <TransformationBadge type={block.transformation_type} rationale={block.rationale} />
            {block.source_span_ids.length > 0 && (
              <Tooltip title={block.source_span_ids.join(', ')}>
                <span style={{ fontSize: 11, color: '#6c8aff', display: 'flex', alignItems: 'center', gap: 2 }}>
                  <LinkOutlined />{block.source_span_ids.length}
                </span>
              </Tooltip>
            )}
            {block.source_span_ids.length === 0 && (
              <span style={{ fontSize: 11, color: '#e05555' }}>无证据</span>
            )}
          </Space>
        </div>
      </div>
    )
  }

  const sceneMenuItems = screenplay.scenes.map((s, idx) => ({
    key: String(idx),
    label: (
      <Space direction="vertical" size={0}>
        <Text>第 {idx + 1} 场</Text>
        <Text type="secondary" style={{ fontSize: 11 }}>
          {s.blocks.find((b) => b.block_type === 'heading')?.text ?? ''}
        </Text>
      </Space>
    ),
  }))

  const selectedBlock = scene?.blocks.find((b) => b.block_id === selectedBlockId)
  const blockEvidence = selectedBlock?.source_span_ids
    .map((id) => mockSourceSpans.find((s) => s.id === id))
    .filter(Boolean) ?? []

  return (
    <div className="page-container">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <h1 className="page-title" style={{ margin: 0 }}>完整剧本</h1>
        <Space>
          <Button icon={<ScissorOutlined />} disabled>局部重写 (P1)</Button>
          <Button icon={<ExportOutlined />} type="primary">导出剧本</Button>
        </Space>
      </div>

      <div style={{ marginBottom: 16 }}>
        <VersionMeta
          version={screenplay.version}
          modifier="system"
          createdAt="2026-09-03T16:30:00Z"
          diffSummary="第三版：修复台词归属"
        />
      </div>

      <Row gutter={16}>
        <Col xs={24} lg={5}>
          <Card title={<Space><FileTextOutlined /> 场次目录</Space>} size="small">
            <Menu
              mode="inline"
              selectedKeys={[String(selectedSceneIdx)]}
              items={sceneMenuItems}
              onClick={(e) => setSelectedSceneIdx(Number(e.key))}
              style={{ background: 'transparent', borderRight: 'none' }}
            />
          </Card>
        </Col>

        <Col xs={24} lg={13}>
          <Card
            title={
              <Space>
                <EditOutlined /> 剧本编辑区
              </Space>
            }
            styles={{ body: { minHeight: 500 } }}
          >
            {scene ? (
              <div style={{ lineHeight: 2 }}>
                {scene.blocks.map(renderBlock)}
              </div>
            ) : (
              <Empty description="暂无剧本内容" />
            )}
          </Card>
        </Col>

        <Col xs={24} lg={6}>
          <Card title={<Space><TeamOutlined /> 角色 / 证据</Space>} size="small">
            <div style={{ marginBottom: 16 }}>
              <Title level={5}>本场角色</Title>
              <Space wrap>
                {sceneCast.map((c) => c && (
                  <Tag key={c.id} color={c.role_type === 'protagonist' ? 'gold' : 'cyan'}>
                    {c.name}
                  </Tag>
                ))}
              </Space>
            </div>

            <Divider />

            <div>
              <Title level={5}>证据面板</Title>
              {selectedBlock ? (
                <div>
                  <div style={{ marginBottom: 8 }}>
                    <Text type="secondary" style={{ fontSize: 12 }}>
                      选中：{selectedBlock.block_id}
                    </Text>
                  </div>
                  <Space direction="vertical" size="small" style={{ width: '100%' }}>
                    {blockEvidence.map((span) => (
                      <div key={span!.id} className="span-highlight" style={{ display: 'block' }}>
                        <Text type="secondary" style={{ fontSize: 10 }}>{span!.id}</Text>
                        <div style={{ fontSize: 12 }}>{span!.text}</div>
                      </div>
                    ))}
                    {blockEvidence.length === 0 && (
                      <Text type="danger" style={{ fontSize: 12 }}>
                        无原文证据（ADDITION）
                      </Text>
                    )}
                  </Space>
                </div>
              ) : (
                <Empty description="点击剧本块查看证据" image={Empty.PRESENTED_IMAGE_SIMPLE} />
              )}
            </div>
          </Card>
        </Col>
      </Row>
    </div>
  )
}

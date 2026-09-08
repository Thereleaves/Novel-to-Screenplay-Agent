import { useState } from 'react'
import { Card, Row, Col, Typography, Space, Tag, Empty, Divider, Tooltip, Alert, Button } from 'antd'
import {
  LinkOutlined, FileTextOutlined, EditOutlined,
  WarningOutlined, ExclamationCircleOutlined, InfoCircleOutlined,
  DownloadOutlined,
} from '@ant-design/icons'
import { mockScreenplay, mockSourceSpans, mockValidationReport, mockCharacters, mockRolebookSuwan } from '@/mock/data'
import TransformationBadge from '@/components/TransformationBadge'
import ExportPanel from '@/components/ExportPanel'
import type { ScreenplayBlock } from '@/types'

const { Title, Text, Paragraph } = Typography

export default function ComparePage() {
  const [selectedBlockId, setSelectedBlockId] = useState<string | null>(null)
  const [selectedSpanId, setSelectedSpanId] = useState<string | null>(null)
  const [showExport, setShowExport] = useState(false)

  const allBlocks = mockScreenplay.scenes.flatMap((s) => s.blocks)

  const selectedBlock = allBlocks.find((b) => b.block_id === selectedBlockId)
  const selectedSpan = mockSourceSpans.find((s) => s.id === selectedSpanId)

  const blockSpanIds = selectedBlock?.source_span_ids ?? []
  const relatedBlocks = selectedSpan
    ? allBlocks.filter((b) => b.source_span_ids.includes(selectedSpan.id))
    : []

  const issues = mockValidationReport.issues

  const renderBlock = (block: ScreenplayBlock) => {
    const isHighlighted = selectedSpan && block.source_span_ids.includes(selectedSpan.id)
    const isSelected = block.block_id === selectedBlockId
    const speaker = block.speaker_id

    return (
      <div
        key={block.block_id}
        onClick={() => {
          setSelectedBlockId(block.block_id)
          if (block.source_span_ids.length > 0) {
            setSelectedSpanId(block.source_span_ids[0])
          }
        }}
        style={{
          padding: '8px 12px',
          margin: '4px 0',
          borderRadius: 6,
          cursor: 'pointer',
          background: isSelected
            ? 'rgba(79,209,165,0.15)'
            : isHighlighted
            ? 'rgba(108,138,255,0.12)'
            : 'transparent',
          borderLeft: isSelected
            ? '3px solid #4fd1a5'
            : isHighlighted
            ? '3px solid #6c8aff'
            : '3px solid transparent',
          transition: 'all 0.2s',
        }}
      >
        {block.block_type === 'heading' && (
          <Text strong style={{ color: '#6c8aff' }}>{block.text}</Text>
        )}
        {block.block_type === 'action' && (
          <Text type="secondary" style={{ fontSize: 13 }}>{block.text}</Text>
        )}
        {block.block_type === 'dialogue' && (
          <div>
            {speaker && (
              <Text style={{ fontSize: 12, color: '#6c8aff' }}>
                {block.speaker_id}：
              </Text>
            )}
            <Text>{block.text}</Text>
          </div>
        )}
        {block.block_type === 'voice_over' && (
          <div>
            <Text style={{ fontSize: 12, color: '#f0a868' }}>
              {block.speaker_id}（旁白）：
            </Text>
            <Text style={{ color: '#f0a868' }}>{block.text}</Text>
          </div>
        )}
        <div style={{ marginTop: 4 }}>
          <Space size="small">
            <TransformationBadge type={block.transformation_type} rationale={block.rationale} />
            {block.source_span_ids.length > 0 ? (
              <Tooltip title={block.source_span_ids.join(', ')}>
                <span style={{ fontSize: 11, color: '#6c8aff' }}>
                  <LinkOutlined /> {block.source_span_ids.length} 源
                </span>
              </Tooltip>
            ) : (
              <span style={{ fontSize: 11, color: '#e05555' }}>无证据</span>
            )}
          </Space>
        </div>
      </div>
    )
  }

  return (
    <div className="page-container">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <h1 className="page-title" style={{ margin: 0 }}>原文—剧本对照视图</h1>
        <Button
          type={showExport ? 'primary' : 'default'}
          icon={<DownloadOutlined />}
          onClick={() => setShowExport(!showExport)}
        >
          {showExport ? '收起导出' : '导出剧本/角色本'}
        </Button>
      </div>

      {showExport && (
        <ExportPanel
          screenplay={mockScreenplay}
          characters={mockCharacters}
          rolebook={mockRolebookSuwan}
          projectId="proj_demo"
        />
      )}

      <Alert
        type="info"
        showIcon
        message="双向定位"
        description="点击右侧剧本块 → 左侧高亮对应原文；点击左侧原文段落 → 右侧列出关联剧本。"
        style={{ marginBottom: 16 }}
      />

      <Row gutter={16}>
        {/* Left: Original Text */}
        <Col xs={24} lg={10}>
          <Card
            title={<Space><FileTextOutlined /> 原文 SourceSpan</Space>}
            size="small"
            styles={{ body: { maxHeight: 600, overflow: 'auto' } }}
          >
            <Space direction="vertical" size="small" style={{ width: '100%' }}>
              {mockSourceSpans.map((span) => {
                const isHighlighted = blockSpanIds.includes(span.id)
                const isSelected = span.id === selectedSpanId
                const relatedCount = allBlocks.filter((b) =>
                  b.source_span_ids.includes(span.id),
                ).length
                return (
                  <div
                    key={span.id}
                    onClick={() => setSelectedSpanId(span.id)}
                    style={{
                      padding: '8px 12px',
                      borderRadius: 6,
                      cursor: 'pointer',
                      background: isSelected
                        ? 'rgba(108,138,255,0.25)'
                        : isHighlighted
                        ? 'rgba(108,138,255,0.12)'
                        : 'transparent',
                      border: isSelected ? '1px solid #6c8aff' : '1px solid transparent',
                      transition: 'all 0.2s',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                      <Text type="secondary" style={{ fontSize: 10 }}>{span.id}</Text>
                      {relatedCount > 0 && (
                        <Tag color="blue" style={{ fontSize: 10 }}>
                          {relatedCount} 个剧本块
                        </Tag>
                      )}
                    </div>
                    <Text style={{ fontSize: 13 }}>{span.text}</Text>
                  </div>
                )
              })}
            </Space>
          </Card>
        </Col>

        {/* Right: Screenplay */}
        <Col xs={24} lg={10}>
          <Card
            title={<Space><EditOutlined /> 剧本</Space>}
            size="small"
            styles={{ body: { maxHeight: 600, overflow: 'auto' } }}
          >
            {selectedSpan && relatedBlocks.length > 0 ? (
              <Alert
                type="success"
                message={`原文 ${selectedSpan.id} 关联 ${relatedBlocks.length} 个剧本块`}
                style={{ marginBottom: 12 }}
              />
            ) : null}
            <Space direction="vertical" size="small" style={{ width: '100%' }}>
              {mockScreenplay.scenes.map((scene) => (
                <div key={scene.id}>
                  {scene.blocks.map(renderBlock)}
                </div>
              ))}
            </Space>
          </Card>
        </Col>

        {/* Right side: Issues panel */}
        <Col xs={24} lg={4}>
          <Card
            title={<Space><WarningOutlined /> 问题栏</Space>}
            size="small"
            styles={{ body: { maxHeight: 600, overflow: 'auto' } }}
          >
            <Space direction="vertical" size="small" style={{ width: '100%' }}>
              {issues.map((issue, idx) => {
                const colorMap = {
                  error: 'red',
                  warning: 'orange',
                  info: 'blue',
                }
                const iconMap = {
                  error: <ExclamationCircleOutlined />,
                  warning: <WarningOutlined />,
                  info: <InfoCircleOutlined />,
                }
                return (
                  <div
                    key={idx}
                    style={{
                      padding: '8px',
                      borderRadius: 6,
                      background: 'rgba(255,255,255,0.02)',
                    }}
                  >
                    <Tag
                      color={colorMap[issue.severity]}
                      icon={iconMap[issue.severity]}
                      style={{ marginBottom: 4 }}
                    >
                      {issue.severity}
                    </Tag>
                    <div style={{ fontSize: 12 }}>{issue.message}</div>
                    {issue.suggestion && (
                      <div style={{ fontSize: 11, color: '#6b7080', marginTop: 4 }}>
                        建议：{issue.suggestion}
                      </div>
                    )}
                  </div>
                )
              })}
            </Space>
          </Card>
        </Col>
      </Row>

      {/* Color legend */}
      <Card size="small" style={{ marginTop: 16 }}>
        <Space wrap>
          <Text type="secondary">变换类型图例：</Text>
          <Tag className="tf-QUOTE">QUOTE 保留</Tag>
          <Tag className="tf-PARAPHRASE">PARAPHRASE 改写</Tag>
          <Tag className="tf-VISUALIZE">VISUALIZE 视觉化</Tag>
          <Tag className="tf-COMPRESS">COMPRESS 压缩</Tag>
          <Tag className="tf-ADDITION">ADDITION AI补充</Tag>
        </Space>
      </Card>
    </div>
  )
}

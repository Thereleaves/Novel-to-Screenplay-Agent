import { useState, useEffect } from 'react'
import { Card, Row, Col, Menu, Typography, Space, Tag, Button, Empty, Divider, Tooltip, Spin, message, Result } from 'antd'
import {
  EditOutlined, TeamOutlined, LinkOutlined, ExportOutlined,
  FileTextOutlined,
} from '@ant-design/icons'
import { useParams } from 'react-router-dom'
import { useStore } from '@/store/useStore'
import { ApiError } from '@/api/client'
import VersionMeta from '@/components/VersionMeta'
import TransformationBadge from '@/components/TransformationBadge'
import ExportPanel from '@/components/ExportPanel'
import { resultAvailability } from '@/utils/resultAvailability'
import type { ScreenplayBlockVM, ScreenplayBlockTypeVM, SourceSpanVM } from '@/types/viewModels'

const { Title, Text } = Typography

const blockStyleMap: Record<ScreenplayBlockTypeVM, { fontWeight: string; fontSize: string; padding: string; color: string; fontStyle?: string }> = {
  heading: { fontWeight: '700', fontSize: '16px', padding: '16px 0 8px', color: '#6c8aff' },
  action: { fontWeight: '400', fontSize: '14px', padding: '4px 0', color: '#9499a8' },
  dialogue: { fontWeight: '400', fontSize: '14px', padding: '4px 0 4px 16px', color: '#e2e4ea' },
  voice_over: { fontWeight: '400', fontSize: '14px', padding: '4px 0 4px 16px', color: '#f0a868' },
  parenthetical: { fontWeight: '400', fontSize: '13px', padding: '2px 0 2px 32px', color: '#b8bdd1', fontStyle: 'italic' },
  transition: { fontWeight: '600', fontSize: '12px', padding: '2px 0', color: '#8a90a3', fontStyle: 'normal' },
}

export default function ScreenplayPage() {
  const { projectId } = useParams<{ projectId: string }>()
  const {
    currentRun,
    currentSourceId,
    rolebooks,
    validationReport,
    screenplay,
    screenplayLoading,
    screenplayNotAvailable,
    characters,
    charactersLoading,
    charactersNotAvailable,
    sourceSpans,
    sourceSpansLoading,
    loadRunResults,
    loadStoryStructure,
    loadSourceSpans,
    error: runtimeError,
  } = useStore()
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedSceneIdx, setSelectedSceneIdx] = useState(0)
  const [selectedBlockId, setSelectedBlockId] = useState<string | null>(null)
  const [showExport, setShowExport] = useState(false)

  useEffect(() => {
    if (!projectId) return
    const loadData = async () => {
      setLoading(true)
      setError(null)
      try {
        // Runtime five-endpoint consumption via store (see ComparePage for detail):
        // run results → screenplay, structure snapshot → characters,
        // source spans endpoint → evidence for the uploaded document.
        const runId = currentRun?.projectId === projectId ? currentRun.runId : ''
        const sourceId = currentSourceId ?? ''
        await Promise.all([
          loadRunResults(runId),
          loadStoryStructure(runId),
          loadSourceSpans(projectId, sourceId),
        ])

        const state = useStore.getState()
        if (state.screenplayNotAvailable || state.charactersNotAvailable) {
          setLoading(false)
          return
        }

      } catch (err) {
        const isNotAvailable = err instanceof ApiError && err.isFeatureNotAvailable
        if (!isNotAvailable) {
          const msg = err instanceof Error ? err.message : '加载剧本失败'
          setError(msg)
          message.error(msg)
        }
      } finally {
        setLoading(false)
      }
    }
    loadData()
  }, [projectId, currentRun?.runId, currentSourceId, loadRunResults, loadStoryStructure, loadSourceSpans])

  if (loading || screenplayLoading || charactersLoading || sourceSpansLoading) {
    return (
      <div className="page-container" style={{ textAlign: 'center', paddingTop: 120 }}>
        <Spin tip="加载中..." />
      </div>
    )
  }

  if (screenplayNotAvailable || charactersNotAvailable) {
    return (
      <div className="page-container" style={{ paddingTop: 80 }}>
        <Result
          status="info"
          title="当前暂无可查看的剧本"
          subTitle={resultAvailability(currentRun?.projectId === projectId ? currentRun : null)}
        />
      </div>
    )
  }

  if (error || runtimeError || !screenplay || !characters || characters.length === 0) {
    return (
      <div className="page-container" style={{ textAlign: 'center', paddingTop: 120 }}>
        <Empty description={currentRun?.projectId === projectId && currentRun?.status === 'FAILED' ? resultAvailability(currentRun)
          : error || runtimeError || resultAvailability(currentRun?.projectId === projectId ? currentRun : null)} />
      </div>
    )
  }

  const scene = screenplay.scenes[selectedSceneIdx]
  const sceneCast = scene?.cast_ids.map((id) => characters.find((c) => c.id === id)).filter(Boolean) ?? []

  const renderBlock = (block: ScreenplayBlockVM) => {
    const style = blockStyleMap[block.block_type]
    const speaker = block.speaker_id ? characters.find((c) => c.id === block.speaker_id) : null
    const isActive = block.id === selectedBlockId

    return (
      <div
        key={block.id}
        className={isActive ? 'block-active' : 'block-highlight'}
        style={{
          ...style,
          borderLeft: isActive ? '3px solid #4fd1a5' : '3px solid transparent',
          cursor: 'pointer',
          marginLeft: -3,
        }}
        onClick={() => setSelectedBlockId(block.id)}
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
    style: { height: 'auto', lineHeight: 1.5, padding: '8px 12px' },
    label: (
      <Space direction="vertical" size={0} style={{ width: '100%', whiteSpace: 'normal' }}>
        <Text>第 {idx + 1} 场</Text>
        <Text type="secondary" style={{ fontSize: 11, overflowWrap: 'anywhere' }}>
          {s.blocks.find((b) => b.block_type === 'heading')?.text ?? ''}
        </Text>
      </Space>
    ),
  }))

  const selectedBlock = scene?.blocks.find((b) => b.id === selectedBlockId)
  const blockEvidence: SourceSpanVM[] = selectedBlock?.source_span_ids
    .map((id) => sourceSpans.find((s) => s.id === id))
    .filter((s): s is SourceSpanVM => Boolean(s)) ?? []

  return (
    <div className="page-container">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <h1 className="page-title" style={{ margin: 0 }}>完整剧本</h1>
        <Space>
          <Button icon={<ExportOutlined />} type="primary" onClick={() => setShowExport(!showExport)}>
            {showExport ? '收起导出' : '导出剧本'}
          </Button>
        </Space>
      </div>

      {showExport && <ExportPanel key={currentRun?.runId} screenplay={screenplay}
        characters={characters} rolebooks={rolebooks} projectId={projectId ?? ''}
        run={currentRun} validation={validationReport} />}

      <div style={{ marginBottom: 16 }}>
        <VersionMeta version={screenplay.version} />
      </div>

      <Row gutter={16}>
        <Col xs={24} lg={5}>
          <Card title={<Space><FileTextOutlined /> 场次目录</Space>} size="small">
            <Menu
              className="screenplay-scene-menu"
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
                      选中：{selectedBlock.id}
                    </Text>
                  </div>
                  <Space direction="vertical" size="small" style={{ width: '100%' }}>
                    {blockEvidence.map((span) => (
                      <div key={span.id} className="span-highlight" style={{ display: 'block' }}>
                        <Text type="secondary" style={{ fontSize: 10 }}>{span.id}</Text>
                        <div style={{ fontSize: 12 }}>{span.text}</div>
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

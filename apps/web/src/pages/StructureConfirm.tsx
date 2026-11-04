import { useState, useEffect } from 'react'
import {
  Card, Row, Col, Tree, Table, Tag, Space, Button, Select, Badge, Modal,
  Typography, Empty, message, Alert, Spin, Tooltip, Result,
} from 'antd'
import {
  ApartmentOutlined, TeamOutlined, MessageOutlined, WarningOutlined,
  SaveOutlined, CheckCircleOutlined,
  ExclamationCircleOutlined, ReloadOutlined, CheckOutlined, SwapOutlined,
  FileTextOutlined,
} from '@ant-design/icons'
import { useParams } from 'react-router-dom'
import { useStore } from '@/store/useStore'
import ConfidenceBadge from '@/components/ConfidenceBadge'
import EvidenceLevelTag from '@/components/EvidenceLevelTag'
import StructureReviewPanel from '@/components/StructureReviewPanel'
import type { CharacterVM, DialogueLineVM, StructureVM } from '@/types/viewModels'
import type { ReviewItemVM } from '@/types/viewModels'
import { ApiError, USE_MOCK_API } from '@/api/client'

const { Text } = Typography

type TabKey = 'scenes' | 'characters' | 'dialogues' | 'pending' | 'review'

export default function StructureConfirm() {
  const { projectId } = useParams<{ projectId: string }>()
  const {
    storyStructure,
    loadStoryStructure,
    structureLoading,
    storyStructureNotAvailable,
    currentProject,
    projectLoading,
    loadProject,
    reviewItems,
    reviewLoading,
    reviewSubmitting,
    reviewConflict,
    reviewItemsNotAvailable,
    loadReviewItems,
    submitReviewDecision,
    clearReviewConflict,
    currentRun,
    resumeCurrentRun,
    runLoading,
  } = useStore()
  const characters = storyStructure?.characters ?? []
  const dialogues = storyStructure?.dialogues ?? []
  const [dataLoading, setDataLoading] = useState(true)
  const [showImpact, setShowImpact] = useState(false)

  const [activeTab, setActiveTab] = useState<TabKey>('scenes')
  const [selectedSceneId, setSelectedSceneId] = useState<string>('')

  // ── Review state ────────────────────────────────────────────────────────
  const [selectedReassignId, setSelectedReassignId] = useState<string | null>(null)
  const [reassignTargetId, setReassignTargetId] = useState<string>('')
  const [showConflictModal, setShowConflictModal] = useState(false)

  useEffect(() => {
    if (!projectId) return
    if (!currentProject) {
      loadProject(projectId)
    }
    const loadAll = async () => {
      if (currentRun?.projectId === projectId && currentRun.phase === 'ANALYZE') {
        // A newly uploaded source has no structure yet. Wait for the poller to
        // observe REVIEW or ADAPT; do not mislabel the missing snapshot as an API gap.
        setDataLoading(currentRun.status !== 'FAILED')
        return
      }
      setDataLoading(true)
      try {
        // Load story structure via store — runId comes from the current run.
        // With no scheduled run, loadStoryStructure sets storyStructureNotAvailable
        // so the page renders "暂未接通" instead of claiming completion.
        await loadStoryStructure(currentRun?.projectId === projectId ? currentRun.runId : '')

        if (useStore.getState().storyStructureNotAvailable) {
          setDataLoading(false)
          return
        }

        const structure = useStore.getState().storyStructure
        if (!structure) throw new Error('加载结构失败')

        setSelectedSceneId(structure.scenes[0]?.id ?? '')
      } catch (err) {
        const isNotAvailable = err instanceof ApiError && err.isFeatureNotAvailable
        if (!isNotAvailable) {
          message.error(err instanceof Error ? err.message : '加载失败')
        }
      } finally {
        setDataLoading(false)
      }
    }
    loadAll()
  }, [projectId, currentProject, currentRun?.runId, currentRun?.projectId,
    currentRun?.phase, currentRun?.status, loadProject, loadStoryStructure])

  const structure: StructureVM | null = storyStructure

  const selectedScene = structure?.scenes.find((s) => s.id === selectedSceneId)
  const sceneDialogues = dialogues.filter((d) => d.scene_id === selectedSceneId)
  const pendingItems = dialogues.filter((d) => d.review_status === 'PENDING')
  const pendingCharacters = characters.filter((c) => c.review_status === 'PENDING')
  const allPending = [...pendingItems, ...pendingCharacters]

  const sceneTreeData = (structure?.scenes ?? []).map((scene, idx) => ({
    key: scene.id,
    title: (
      <Space>
        <Text>场景 {idx + 1}</Text>
        <Text type="secondary" style={{ fontSize: 12 }}>{scene.location}</Text>
        <Badge count={scene.cast_ids.length} size="small" style={{ background: '#6c8aff' }} />
      </Space>
    ),
  }))

  const handleSaveCorrections = async () => {
    try {
      await resumeCurrentRun()
      setShowImpact(false)
      message.success('已接受执行请求，产物生成仍需等待后端调度')
      useStore.getState().setDrawerOpen(true)
    } catch (err) {
      message.error(err instanceof Error ? err.message : '继续执行失败')
    }
  }

  // ── Review handlers (D2) ────────────────────────────────────────────────

  const handleLoadReviewItems = async () => {
    if (!projectId) return
    const runId = currentRun?.projectId === projectId ? currentRun.runId : ''
    if (!runId) return
    await loadReviewItems(projectId, runId)
  }

  const handleConfirm = async (item: ReviewItemVM) => {
    if (!projectId || !reviewItems) return
    if (item.isUnknownSpeaker) return // Safety: UNKNOWN cannot be confirmed

    const runId = currentRun?.projectId === projectId ? currentRun.runId : ''
    if (!runId) return

    try {
      await submitReviewDecision({
        projectId,
        runId,
        reviewId: item.dialogueLineId,
        expectedStructureArtifactId: reviewItems.structureArtifactId,
        expectedSpeakerId: item.speakerId,
        action: 'CONFIRM',
      })
      message.success('已确认')
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setShowConflictModal(true)
      } else {
        message.error(err instanceof Error ? err.message : '确认失败')
      }
    }
  }

  const handleReassign = async (item: ReviewItemVM, toCharacterId: string) => {
    if (!projectId || !reviewItems) return

    const runId = currentRun?.projectId === projectId ? currentRun.runId : ''
    if (!runId) return

    try {
      await submitReviewDecision({
        projectId,
        runId,
        reviewId: item.dialogueLineId,
        expectedStructureArtifactId: reviewItems.structureArtifactId,
        expectedSpeakerId: item.speakerId,
        action: 'REASSIGN_SPEAKER',
        toCharacterId,
      })
      message.success(`已改派给 ${item.candidateCharacters.find((c) => c.id === toCharacterId)?.canonicalName ?? toCharacterId}`)
      setSelectedReassignId(null)
      setReassignTargetId('')
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setShowConflictModal(true)
      } else {
        message.error(err instanceof Error ? err.message : '改派失败')
      }
    }
  }

  const handleReloadReview = async () => {
    clearReviewConflict()
    setShowConflictModal(false)
    await handleLoadReviewItems()
    message.info('已刷新评审数据')
  }

  // Load review items when switching to review tab
  useEffect(() => {
    if (activeTab === 'review' && projectId && !reviewItems && !reviewLoading && currentRun?.runId) {
      handleLoadReviewItems().catch((err) => message.error(err instanceof Error ? err.message : '加载复核失败'))
    }
  }, [activeTab])

  const characterColumns = [
    {
      title: '角色',
      dataIndex: 'name',
      key: 'name',
      render: (_: string, record: CharacterVM) => (
        <Space>
          <Text strong>{record.canonical_name}</Text>
          <ConfidenceBadge confidence={record.confidence} />
        </Space>
      ),
    },
    {
      title: '别名',
      dataIndex: 'aliases',
      key: 'aliases',
      render: (aliases: string[]) => (
        <Space wrap>
          {aliases.map((a) => (
            <Tag key={a} color="default">{a}</Tag>
          ))}
        </Space>
      ),
    },
    {
      title: '类型',
      dataIndex: 'role_type',
      key: 'role_type',
      render: (type: string) => {
        const map: Record<string, string> = { protagonist: '主角', supporting: '配角', extra: '路人' }
        return <Tag>{map[type] ?? type}</Tag>
      },
    },
    {
      title: '状态',
      dataIndex: 'review_status',
      key: 'review_status',
      render: (status: string) => {
        const map: Record<string, { color: string; label: string }> = {
          CONFIRMED: { color: 'success', label: '已确认' },
          PENDING: { color: 'warning', label: '待确认' },
          DISMISSED: { color: 'default', label: '已忽略' },
        }
        const s = map[status] ?? { color: 'default', label: status }
        return <Tag color={s.color}>{s.label}</Tag>
      },
    },
  ]

  const dialogueColumns = [
    {
      title: '说话人',
      dataIndex: 'speaker_id',
      key: 'speaker_id',
      render: (speakerId: string, record: DialogueLineVM) => {
        const char = characters.find((c) => c.id === speakerId)
        return (
          <Space>
            <Text>{char?.canonical_name ?? speakerId}</Text>
            <Tag>{record.speaker_type}</Tag>
          </Space>
        )
      },
    },
    {
      title: '台词',
      dataIndex: 'text',
      key: 'text',
      ellipsis: true,
    },
    {
      title: '置信度',
      dataIndex: 'confidence',
      key: 'confidence',
      width: 100,
      render: (val: number) => <ConfidenceBadge confidence={val} />,
    },
    {
      title: '证据等级',
      dataIndex: 'evidence_level',
      key: 'evidence_level',
      width: 100,
      render: (val: string) => <EvidenceLevelTag level={val} />,
    },
    {
      title: '操作',
      key: 'action',
      width: 120,
      render: (_: unknown, record: DialogueLineVM) => (
        <Select
          size="small"
          style={{ width: '100%' }}
          value={record.speaker_id}
          disabled
          options={characters.map((c) => ({ label: c.canonical_name, value: c.id }))}
        />
      ),
    },
  ]

  const loading = structureLoading || projectLoading || dataLoading

  if (currentRun && currentRun.projectId === projectId && currentRun.phase === 'ANALYZE' &&
      currentRun.status === 'FAILED') {
    return <Result status="error" title="结构分析失败"
      subTitle={currentRun.error?.message ?? '未发布结构，请查看运行状态中的错误码'} />
  }

  if (loading) {
    return (
      <div className="page-container" style={{ textAlign: 'center', paddingTop: 120 }}>
        <Spin />
        <p role="status">{currentRun?.phase === 'ANALYZE' ? '正在分析文本，等待结构生成…' : '加载中...'}</p>
      </div>
    )
  }

  if (storyStructureNotAvailable) {
    return (
      <div className="page-container" style={{ paddingTop: 80 }}>
        <Result
          status="info"
          title="当前暂无可确认的结构"
          subTitle="请从项目首页打开已有运行，或导入文本开始分析。"
        />
      </div>
    )
  }

  if (!structure) {
    return (
      <div className="page-container" style={{ textAlign: 'center', paddingTop: 120 }}>
        <Empty description="加载失败" />
      </div>
    )
  }

  return (
    <div className="page-container">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <h1 className="page-title" style={{ margin: 0 }}>结构确认</h1>
        <Space>
          <Button
            type="primary"
            icon={<SaveOutlined />}
            disabled={!currentRun || currentRun.projectId !== projectId || currentRun.reviewRequired ||
              currentRun.phase !== 'ADAPT' || currentRun.status !== 'PENDING'}
            onClick={() => setShowImpact(true)}
          >
            继续生成
          </Button>
        </Space>
      </div>

      {currentRun && currentRun.projectId === projectId && currentRun.phase === 'REVIEW' &&
        currentRun.task === 'EXTRACT_STRUCTURE' && currentRun.status !== 'FAILED' &&
        <StructureReviewPanel key={currentRun.runId} runId={currentRun.runId} />}

      <Row gutter={16}>
        <Col xs={24} md={8}>
          <Card title={<Space><ApartmentOutlined /> 场景结构</Space>} size="small">
            <Tree
              showLine
              defaultExpandAll
              treeData={sceneTreeData}
              selectedKeys={[selectedSceneId]}
              onSelect={(keys) => setSelectedSceneId(keys[0] as string)}
            />
          </Card>
          <Card title="待确认项" size="small" style={{ marginTop: 16 }}>
            <Space direction="vertical" style={{ width: '100%' }}>
              <Badge status="warning" text={`${allPending.length} 项待确认`} />
              <Alert
                type="warning"
                showIcon
                message="请逐一确认"
                description="低置信度角色、台词归属、新增内容等"
              />
            </Space>
          </Card>
        </Col>

        <Col xs={24} md={16}>
          <Card
            size="small"
            tabList={[
              { key: 'scenes', label: <span><ApartmentOutlined /> 场景详情</span> },
              { key: 'characters', label: <span><TeamOutlined /> 角色表 ({characters.length})</span> },
              { key: 'dialogues', label: <span><MessageOutlined /> 台词表 ({sceneDialogues.length})</span> },
              { key: 'pending', label: <span><WarningOutlined /> 待确认 ({allPending.length})</span> },
              { key: 'review', label: <span><CheckCircleOutlined /> 评审 (D2)</span> },
            ]}
            activeTabKey={activeTab}
            onTabChange={(k) => setActiveTab(k as TabKey)}
          >
            {activeTab === 'scenes' && selectedScene && (
              <Space direction="vertical" style={{ width: '100%' }} size="large">
                <div>
                  <Text strong>场景概要</Text>
                  <p style={{ color: '#b8bdd1', marginTop: 8 }}>{selectedScene.summary}</p>
                </div>
                <Row gutter={16}>
                  <Col span={12}>
                    <Text type="secondary">地点：</Text>
                    <Text>{selectedScene.location}</Text>
                  </Col>
                  <Col span={12}>
                    <Text type="secondary">时间：</Text>
                    <Text>{selectedScene.time_of_day}</Text>
                  </Col>
                </Row>
                <div>
                  <Text type="secondary">出场角色：</Text>
                  <Space wrap style={{ marginTop: 4 }}>
                    {selectedScene.cast_ids.map((id) => {
                      const c = characters.find((ch) => ch.id === id)
                      return <Tag key={id}>{c?.canonical_name ?? id}</Tag>
                    })}
                  </Space>
                </div>
                <div>
                  <Text type="secondary">情节点：</Text>
                  <ul style={{ color: '#b8bdd1', marginTop: 8 }}>
                    {selectedScene.beats.map((beat) => (
                      <li key={beat.id}>{beat.text}</li>
                    ))}
                  </ul>
                </div>
              </Space>
            )}

            {activeTab === 'characters' && (
              <Table
                size="small"
                dataSource={characters}
                columns={characterColumns}
                rowKey="id"
                pagination={false}
              />
            )}

            {activeTab === 'dialogues' && (
              <Table
                size="small"
                dataSource={sceneDialogues}
                columns={dialogueColumns}
                rowKey="id"
                pagination={{ pageSize: 10 }}
              />
            )}

            {activeTab === 'pending' && (
              <Space direction="vertical" style={{ width: '100%' }} size="middle">
                {pendingCharacters.length > 0 && (
                  <div>
                    <Text strong style={{ color: '#f5a524' }}>
                      <ExclamationCircleOutlined /> 低置信度角色 ({pendingCharacters.length})
                    </Text>
                    <Table
                      size="small"
                      dataSource={pendingCharacters}
                      columns={characterColumns}
                      rowKey="id"
                      pagination={false}
                      style={{ marginTop: 8 }}
                    />
                  </div>
                )}
                {pendingItems.length > 0 && (
                  <div>
                    <Text strong style={{ color: '#f5a524' }}>
                      <WarningOutlined /> 待确认台词 ({pendingItems.length})
                    </Text>
                    <Table
                      size="small"
                      dataSource={pendingItems}
                      columns={dialogueColumns}
                      rowKey="id"
                      pagination={false}
                      style={{ marginTop: 8 }}
                    />
                  </div>
                )}
                {allPending.length === 0 && (
                  <Empty>
                    <CheckCircleOutlined style={{ color: '#52c41a', fontSize: 48 }} />
                    <p style={{ marginTop: 12 }}>全部确认完成</p>
                  </Empty>
                )}
              </Space>
            )}

            {/* ── Review Tab (D2) ────────────────────────────────────────── */}
            {activeTab === 'review' && (
              <div>
                {reviewItemsNotAvailable ? (
                  <Result
                    status="info"
                    title="该功能暂未接通后端"
                    subTitle="评审功能正在开发中，敬请期待"
                    style={{ padding: '40px 0' }}
                  />
                ) : (
                  <>
                    {/* Mock mode badge */}
                    {USE_MOCK_API && <Alert
                      type="info"
                      showIcon
                      icon={<FileTextOutlined />}
                      message={
                        <Space>
                          <Tag color="blue">Mock 模式</Tag>
                          <Text type="secondary">评审接口当前使用 Mock 数据，后端实现后将自动切换</Text>
                        </Space>
                      }
                      style={{ marginBottom: 16 }}
                    />}

                    {/* Conflict alert */}
                    {(reviewConflict || showConflictModal) && (
                      <Alert
                        type="error"
                        showIcon
                        icon={<ExclamationCircleOutlined />}
                        message="版本冲突"
                        description={
                          <Space>
                            <Text>结构快照已被其他操作更新，请刷新后重试。</Text>
                            <Button
                              type="primary"
                              size="small"
                              icon={<ReloadOutlined />}
                              onClick={handleReloadReview}
                              loading={reviewLoading}
                            >
                              重新加载
                            </Button>
                          </Space>
                        }
                        style={{ marginBottom: 16 }}
                      />
                    )}

                    {/* Review summary */}
                    <Card size="small" style={{ marginBottom: 16 }}>
                      <Space wrap>
                        <Badge
                          status="warning"
                          text={`待评审项：${reviewItems?.pendingCount ?? 0}`}
                        />
                        {reviewItems && (
                          <>
                            <Tag color="default">结构版本：{reviewItems.structureArtifactId}</Tag>
                            <Button
                              size="small"
                              icon={<ReloadOutlined />}
                              onClick={handleLoadReviewItems}
                              loading={reviewLoading}
                            >
                              刷新
                            </Button>
                          </>
                        )}
                      </Space>
                    </Card>

                    {/* Review items list */}
                    {reviewLoading ? (
                      <div style={{ textAlign: 'center', padding: '40px 0' }}>
                        <Spin tip="加载评审项..." />
                      </div>
                    ) : !reviewItems || reviewItems.items.length === 0 ? (
                      <Empty description="暂无待评审项">
                        <CheckCircleOutlined style={{ color: '#52c41a', fontSize: 48 }} />
                        <p style={{ marginTop: 12 }}>{currentRun?.reviewRequired
                          ? '仍有结构复核待处理，当前台词列表无法解除该门禁'
                          : reviewItems ? '所有评审项已处理完毕' : '复核数据尚未载入'}</p>
                      </Empty>
                    ) : (
                      <Space direction="vertical" style={{ width: '100%' }} size="middle">
                        {reviewItems.items.map((item) => (
                          <Card
                            key={item.decisionId}
                            size="small"
                            className="review-item-card"
                            style={{
                              borderLeft: item.isUnknownSpeaker ? '4px solid #ff4d4f' : '4px solid #faad14',
                            }}
                          >
                            <Row gutter={16}>
                              {/* Left: Dialogue text + evidence */}
                              <Col xs={24} md={14}>
                                <Space direction="vertical" style={{ width: '100%' }} size="small">
                                  {/* Dialogue text */}
                                  <div>
                                    <Text type="secondary" style={{ fontSize: 12 }}>
                                      台词内容
                                    </Text>
                                    <div style={{
                                      marginTop: 4,
                                      padding: '8px 12px',
                                      background: 'rgba(255,255,255,0.05)',
                                      borderRadius: 4,
                                      borderLeft: '3px solid #6c8aff',
                                    }}>
                                      <Text style={{ fontSize: 14 }}>{item.text}</Text>
                                    </div>
                                  </div>

                                  {/* Source spans (original text evidence) */}
                                  <div>
                                    <Text type="secondary" style={{ fontSize: 12 }}>
                                      <FileTextOutlined /> 原文证据 ({item.sourceSpans.length})
                                    </Text>
                                    {item.sourceSpans.map((span) => (
                                      <div
                                        key={span.id}
                                        style={{
                                          marginTop: 4,
                                          padding: '6px 10px',
                                          background: 'rgba(255,255,255,0.03)',
                                          borderRadius: 4,
                                          fontSize: 12,
                                        }}
                                      >
                                        <div style={{ marginBottom: 2 }}>
                                          <Tag color="default" style={{ fontSize: 11 }}>
                                            第{span.chapterIndex}章 · 第{span.paragraphIndex}段
                                          </Tag>
                                        </div>
                                        <Text style={{ fontSize: 12, color: '#b8bdd1' }}>
                                          "{span.originalText}"
                                        </Text>
                                      </div>
                                    ))}
                                  </div>
                                </Space>
                              </Col>

                              {/* Right: Speaker info + actions */}
                              <Col xs={24} md={10}>
                                <Space direction="vertical" style={{ width: '100%' }} size="small">
                                  {/* Current speaker */}
                                  <div>
                                    <Text type="secondary" style={{ fontSize: 12 }}>
                                      当前说话人
                                    </Text>
                                    <div style={{ marginTop: 4 }}>
                                      <Space>
                                        <Text strong style={{ fontSize: 15 }}>
                                          {item.speakerName}
                                        </Text>
                                        <Tag color={
                                          item.speakerType === 'UNKNOWN' ? 'red' :
                                          item.speakerType === 'CHARACTER' ? 'blue' :
                                          item.speakerType === 'INNER_VOICE' ? 'purple' : 'default'
                                        }>
                                          {item.speakerType === 'CHARACTER' ? '角色' :
                                           item.speakerType === 'INNER_VOICE' ? '内心' :
                                           item.speakerType === 'NARRATOR' ? '旁白' : '未知'}
                                        </Tag>
                                        <ConfidenceBadge confidence={item.confidence} />
                                        <EvidenceLevelTag level={item.evidenceLevel} />
                                      </Space>
                                    </div>
                                  </div>

                                  {/* UNKNOWN warning */}
                                  {item.isUnknownSpeaker && (
                                    <Alert
                                      type="warning"
                                      showIcon
                                      message="未知说话人不能直接确认，请先改派到具体角色"
                                      style={{ fontSize: 12, padding: '8px 12px' }}
                                    />
                                  )}

                                  {/* Action buttons */}
                                  {selectedReassignId !== item.decisionId ? (
                                    <Space wrap style={{ marginTop: 8 }}>
                                      <Tooltip title={item.isUnknownSpeaker ? '未知说话人不能直接确认' : '确认当前说话人正确'}>
                                        <Button
                                          type="primary"
                                          size="small"
                                          icon={<CheckOutlined />}
                                          onClick={() => handleConfirm(item)}
                                          disabled={item.isUnknownSpeaker || reviewSubmitting}
                                          loading={reviewSubmitting}
                                        >
                                          确认
                                        </Button>
                                      </Tooltip>
                                      <Button
                                        size="small"
                                        icon={<SwapOutlined />}
                                        onClick={() => {
                                          setSelectedReassignId(item.decisionId)
                                          setReassignTargetId(item.candidateCharacters[0]?.id ?? '')
                                        }}
                                        disabled={reviewSubmitting}
                                      >
                                        改派说话人
                                      </Button>
                                    </Space>
                                  ) : (
                                    <Space direction="vertical" style={{ width: '100%' }} size="small">
                                      <Text type="secondary" style={{ fontSize: 12 }}>
                                        选择目标角色：
                                      </Text>
                                      <Select
                                        size="small"
                                        style={{ width: '100%' }}
                                        value={reassignTargetId || undefined}
                                        onChange={(val) => setReassignTargetId(val)}
                                        options={item.candidateCharacters.map((c) => ({
                                          label: `${c.canonicalName} (${c.roleType === 'protagonist' ? '主角' : c.roleType === 'supporting' ? '配角' : '路人'})`,
                                          value: c.id,
                                        }))}
                                        placeholder="选择角色..."
                                      />
                                      <Space>
                                        <Button
                                          type="primary"
                                          size="small"
                                          icon={<CheckOutlined />}
                                          onClick={() => handleReassign(item, reassignTargetId)}
                                          disabled={!reassignTargetId || reviewSubmitting}
                                          loading={reviewSubmitting}
                                        >
                                          确认改派
                                        </Button>
                                        <Button
                                          size="small"
                                          onClick={() => {
                                            setSelectedReassignId(null)
                                            setReassignTargetId('')
                                          }}
                                          disabled={reviewSubmitting}
                                        >
                                          取消
                                        </Button>
                                      </Space>
                                    </Space>
                                  )}
                                </Space>
                              </Col>
                            </Row>
                          </Card>
                        ))}
                      </Space>
                    )}
                  </>
                )}
              </div>
            )}
          </Card>
        </Col>
      </Row>

      <Modal
        title="继续生成（202 仅代表接受执行请求）"
        open={showImpact}
        onCancel={() => setShowImpact(false)}
        onOk={handleSaveCorrections}
        okText="继续执行"
        confirmLoading={runLoading}
        cancelText="取消"
      >
        <Alert type="info" showIcon message="提交继续执行请求"
          description="复核决定已单独提交。本操作仅请求后端继续执行；202 不表示剧本已生成，产物就绪与校验结果以服务端后续响应为准。" />
      </Modal>

      {/* 409 Conflict Modal */}
      <Modal
        title="版本冲突"
        open={showConflictModal}
        onCancel={() => setShowConflictModal(false)}
        footer={[
          <Button
            key="reload"
            type="primary"
            icon={<ReloadOutlined />}
            onClick={handleReloadReview}
            loading={reviewLoading}
          >
            重新加载
          </Button>,
          <Button key="close" onClick={() => setShowConflictModal(false)}>
            关闭
          </Button>,
        ]}
      >
        <Alert
          type="error"
          showIcon
          message="结构快照版本不匹配"
          description="在您评审期间，结构数据已被其他操作更新。为避免覆盖他人的修改，请重新加载最新数据后继续评审。"
          style={{ marginTop: 8 }}
        />
        <div style={{ marginTop: 16 }}>
          <Text type="secondary">
            提示：刷新页面也会从服务器恢复最新状态。
          </Text>
        </div>
      </Modal>
    </div>
  )
}

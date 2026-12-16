import {
  Card,
  Row,
  Col,
  Button,
  Modal,
  Input,
  Form,
  Tag,
  Space,
  Empty,
  Popconfirm,
  message,
  Spin,
  Typography,
} from 'antd'
import {
  PlusOutlined,
  FolderOpenOutlined,
  DeleteOutlined,
  FileTextOutlined,
} from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'
import { useStore } from '@/store/useStore'
import { USE_MOCK_API } from '@/api/client'
import { useEffect, useState } from 'react'
import type { ProjectVM, ProjectStatusVM } from '@/types/viewModels'
import { projectEntry } from '@/utils/projectEntry'

/**
 * Status display config for ProjectVM status values.
 * Page-only concern — the view model keeps status as a plain enum
 * string so UI-level mapping stays here, not in adapters.
 */
const statusConfig: Record<ProjectStatusVM, { color: string; label: string }> = {
  draft: { color: 'default', label: '草稿' },
  source_uploaded: { color: 'blue', label: '已上传' },
  analyzed: { color: 'cyan', label: '已分析' },
  review_required: { color: 'orange', label: '待确认' },
  screenplay_ready: { color: 'green', label: '剧本就绪' },
  exported: { color: 'geekblue', label: '已导出' },
  running: { color: 'processing', label: '运行中' },
  pending: { color: 'blue', label: '待继续' },
  failed: { color: 'red', label: '运行失败' },
}

export default function ProjectList() {
  const { projects, projectsLoading, loadProjects, createProject, setCurrentProject } =
    useStore()
  const navigate = useNavigate()
  const [createOpen, setCreateOpen] = useState(false)
  const [creating, setCreating] = useState(false)
  const [form] = Form.useForm()

  useEffect(() => {
    loadProjects()
  }, [loadProjects])

  const handleOpen = (project: ProjectVM) => {
    setCurrentProject(project)
    navigate(projectEntry(project))
    if (project.status === 'failed' && !project.latestRunId?.startsWith('run:fulltext:')) useStore.getState().setDrawerOpen(true)
  }

  const handleCreate = async () => {
    try {
      const values = await form.validateFields()
      setCreating(true)
      const newProject = await createProject(values.name)
      setCreateOpen(false)
      form.resetFields()
      message.success('项目创建成功')
      setCurrentProject(newProject)
      navigate(`/projects/${newProject.id}/import`)
    } catch (err) {
      message.error(err instanceof Error ? err.message : '创建失败')
    } finally {
      setCreating(false)
    }
  }

  const handleDelete = (id: string) => {
    // P0 前端暂存删除（无后端 API）
    useStore.setState((s) => ({ projects: s.projects.filter((p) => p.id !== id) }))
    message.success('项目已删除')
  }

  return (
    <div className="page-container">
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          marginBottom: 24,
        }}
      >
        <h1 className="page-title" style={{ margin: 0 }}>
          项目列表
        </h1>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateOpen(true)}>
          创建项目
        </Button>
      </div>

      <Card style={{ marginBottom: 24, background: 'linear-gradient(120deg, #202a46, #191e2d)' }}>
        <Tag color="blue">课程项目 · 小说转剧本</Tag>
        <Typography.Title level={3} style={{ marginTop: 12 }}>从原文到剧本，每一步都有依据</Typography.Title>
        <Typography.Paragraph>
          导入文本 → 场景与台词分析 → 人工复核 → 多场剧本与角色本 → 原文对照与导出
        </Typography.Paragraph>
        <Typography.Text type="secondary">
          建议创建独立演示项目。首次使用可在导入页填入双场样例；操作顺序与能力边界见右上角“展示指南”。
        </Typography.Text>
      </Card>

      <Card style={{marginBottom:16}} title="《伤逝》 · 已保存的答辩样例">
        <Space wrap><Button onClick={()=>navigate('/archive')}>查看剧本与角色本</Button>
          <Button href="/files/答辩证据.pdf" target="_blank">答辩证据 PDF</Button>
          <Button onClick={()=>navigate('/chapter-experiment')}>多章工作区</Button></Space>
      </Card>
      {projectsLoading ? <Spin aria-label="加载项目列表" /> : projects.length === 0 ? (
        <Empty description="暂无项目" style={{ marginTop: 80 }}>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateOpen(true)}>
            创建第一个项目
          </Button>
        </Empty>
      ) : (
        <Row gutter={[16, 16]}>
          {projects.map((project) => {
            const draft = project.draftSummary
            const canScore = draft && project.status === 'screenplay_ready' && draft.lines > 0
            const sc = draft && project.status === 'failed' ? { color: 'orange', label: '生成中断 · 可继续' }
              : project.latestRunId?.startsWith('run:fulltext:') && project.status === 'screenplay_ready'
              ? { color: 'green', label: '全文候选就绪' } : statusConfig[project.status] ??
              { color: 'default', label: project.status }
            return (
              <Col key={project.id} xs={24} sm={12} md={8}>
                <Card
                  hoverable
                  onClick={() => handleOpen(project)}
                  actions={[
                    <FolderOpenOutlined
                      key="open"
                      onClick={(e) => {
                        e.stopPropagation()
                        handleOpen(project)
                      }}
                    />,
                    ...(USE_MOCK_API ? [<Popconfirm
                      key="delete"
                      disabled={!USE_MOCK_API}
                      title="删除项目"
                      description="仅从当前 Mock 列表移除，不删除后端数据或文件。"
                      onConfirm={(e) => {
                        e?.stopPropagation()
                        handleDelete(project.id)
                      }}
                      okText="删除"
                      cancelText="取消"
                      okButtonProps={{ danger: true }}
                    >
                      <DeleteOutlined
                        title={USE_MOCK_API ? '仅从 Mock 列表移除' : '删除项目尚未接入后端'}
                        style={{ color: USE_MOCK_API ? '#e05555' : '#6b7080', cursor: USE_MOCK_API ? 'pointer' : 'not-allowed' }}
                        onClick={(e) => e.stopPropagation()}
                      />
                    </Popconfirm>] : []),
                  ]}
                >
                  <Space direction="vertical" size="small" style={{ width: '100%' }}>
                    <Space>
                      <FileTextOutlined style={{ color: '#6c8aff' }} />
                      <span style={{ fontWeight: 600, fontSize: 15 }}>{project.name}</span>
                    </Space>
                    <Space wrap>
                      <Tag color={sc.color}>{sc.label}</Tag>
                      <Tag color="blue">v{project.currentVersion}</Tag>
                    </Space>
                    {canScore && <Button size="small" type="link" style={{ paddingInline: 0 }}
                      onClick={e => {
                        e.stopPropagation()
                        setCurrentProject(project)
                        navigate('/projects/' + encodeURIComponent(project.id) + '/fulltext/scoring')
                      }}>
                      AI 台词评分 · {draft.scoring ? '评分中' : draft.scored ? '已评' : draft.legacy ? '旧版可查，待逐句评分' : '待评'}
                      {draft.scored ? ' ' + draft.scored + '/' + draft.lines + ' 句' : ' ' + draft.lines + ' 句'} →
                    </Button>}
                    <div style={{ color: '#6b7080', fontSize: 12 }}>
                      版本 v{project.currentVersion} · {project.targetFormat}
                    </div>
                  </Space>
                </Card>
              </Col>
            )
          })}
        </Row>
      )}

      <Modal
        title="创建项目"
        open={createOpen}
        onOk={handleCreate}
        onCancel={() => {
          setCreateOpen(false)
          form.resetFields()
        }}
        okText="创建"
        cancelText="取消"
        confirmLoading={creating}
      >
        <Form form={form} layout="vertical" style={{ marginTop: 16 }}>
          <Form.Item
            name="name"
            label="项目名称"
            rules={[{ required: true, message: '请输入项目名称' }]}
          >
            <Input placeholder="如：暗巷追踪·第一章" />
          </Form.Item>
          <Form.Item label="目标格式">
            <Tag color="green">短剧 (short_drama)</Tag>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}

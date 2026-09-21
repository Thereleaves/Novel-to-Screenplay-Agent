import { Card, Row, Col, Button, Modal, Input, Form, Tag, Space, Empty, Popconfirm, message } from 'antd'
import { PlusOutlined, FolderOpenOutlined, DeleteOutlined, FileTextOutlined } from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'
import { useStore } from '@/store/useStore'
import { useState } from 'react'
import type { MockProject } from '@/mock/types'
import dayjs from 'dayjs'

const statusConfig: Record<string, { color: string; label: string }> = {
  DRAFT: { color: 'default', label: '草稿' },
  ANALYZED: { color: 'cyan', label: '已分析' },
  SCREENPLAY_READY: { color: 'green', label: '剧本就绪' },
  EXPORTED: { color: 'blue', label: '已导出' },
}

export default function ProjectList() {
  const { projects, setCurrentProject } = useStore()
  const navigate = useNavigate()
  const [createOpen, setCreateOpen] = useState(false)
  const [form] = Form.useForm()

  const handleOpen = (project: MockProject) => {
    setCurrentProject(project)
    navigate('/structure')
  }

  const handleCreate = () => {
    form.validateFields().then((values) => {
      const newProject: MockProject = {
        id: `proj_${Date.now()}`,
        name: values.name,
        target_format: 'short_drama',
        status: 'DRAFT',
        current_version: 0,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      }
      useStore.setState((s) => ({ projects: [...s.projects, newProject] }))
      setCreateOpen(false)
      form.resetFields()
      message.success('项目创建成功')
      setCurrentProject(newProject)
      navigate('/import')
    })
  }

  const handleDelete = (id: string) => {
    useStore.setState((s) => ({ projects: s.projects.filter((p) => p.id !== id) }))
    message.success('项目已删除')
  }

  return (
    <div className="page-container">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <h1 className="page-title" style={{ margin: 0 }}>项目列表</h1>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateOpen(true)}>
          创建项目
        </Button>
      </div>

      {projects.length === 0 ? (
        <Empty description="暂无项目" style={{ marginTop: 80 }}>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateOpen(true)}>
            创建第一个项目
          </Button>
        </Empty>
      ) : (
        <Row gutter={[16, 16]}>
          {projects.map((project) => {
            const sc = statusConfig[project.status] ?? { color: 'default', label: project.status }
            return (
              <Col key={project.id} xs={24} sm={12} md={8}>
                <Card
                  hoverable
                  onClick={() => handleOpen(project)}
                  actions={[
                    <FolderOpenOutlined key="open" onClick={() => handleOpen(project)} />,
                    <Popconfirm
                      key="delete"
                      title="删除项目"
                      description="将删除所有数据与文件，不可恢复。确认删除？"
                      onConfirm={() => handleDelete(project.id)}
                      okText="删除"
                      cancelText="取消"
                      okButtonProps={{ danger: true }}
                    >
                      <DeleteOutlined style={{ color: '#e05555' }} />
                    </Popconfirm>,
                  ]}
                >
                  <Space direction="vertical" size="small" style={{ width: '100%' }}>
                    <Space>
                      <FileTextOutlined style={{ color: '#6c8aff' }} />
                      <span style={{ fontWeight: 600, fontSize: 15 }}>{project.name}</span>
                    </Space>
                    <Space wrap>
                      <Tag color={sc.color}>{sc.label}</Tag>
                      <Tag color="blue">v{project.current_version}</Tag>
                    </Space>
                    <div style={{ color: '#6b7080', fontSize: 12 }}>
                      创建于 {dayjs(project.created_at).format('YYYY-MM-DD HH:mm')}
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
        onCancel={() => { setCreateOpen(false); form.resetFields() }}
        okText="创建"
        cancelText="取消"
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

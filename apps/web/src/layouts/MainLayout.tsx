import { Layout, Menu, Badge, Button, Space, Typography, Tag } from 'antd'
import {
  ProjectOutlined,
  ImportOutlined,
  ApartmentOutlined,
  EditOutlined,
  BookOutlined,
  LinkOutlined,
  ThunderboltOutlined,
} from '@ant-design/icons'
import { Outlet, useLocation, useNavigate, useParams } from 'react-router-dom'
import { useStore } from '@/store/useStore'
import RunDrawer from '@/components/RunDrawer'
import { USE_MOCK_API } from '@/api/client'

const { Header, Sider, Content } = Layout
const { Text } = Typography

export default function MainLayout() {
  const location = useLocation()
  const navigate = useNavigate()
  const { projectId } = useParams<{ projectId: string }>()
  const { currentProject, currentRun, setDrawerOpen, drawerOpen } = useStore()

  const projectMenu = projectId
    ? [
        { key: `/projects/${projectId}/import`, icon: <ImportOutlined />, label: '导入文本' },
        { key: `/projects/${projectId}/structure`, icon: <ApartmentOutlined />, label: '结构确认' },
        { key: `/projects/${projectId}/screenplay`, icon: <EditOutlined />, label: '完整剧本' },
        { key: `/projects/${projectId}/rolebook`, icon: <BookOutlined />, label: '角色本' },
        { key: `/projects/${projectId}/compare`, icon: <LinkOutlined />, label: '对照视图' },
      ]
    : [
        { key: '/projects', icon: <ProjectOutlined />, label: '项目首页' },
      ]

  const activeKey = location.pathname

  const reviewRequired = currentRun?.reviewRequired ?? false

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider width={220} style={{ background: '#1a1d27', borderRight: '1px solid #2d3142' }}>
        <div style={{ padding: '20px 16px', borderBottom: '1px solid #2d3142' }}>
          <Text strong style={{ fontSize: 16, color: '#6c8aff' }}>
            小说转剧本 Agent
          </Text>
          {USE_MOCK_API && (
            <div style={{ marginTop: 8 }}>
              <Tag color="gold" style={{ fontSize: 11 }}>
                Mock 模式
              </Tag>
            </div>
          )}
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[activeKey]}
          items={projectMenu}
          onClick={({ key }) => navigate(key)}
          style={{ background: 'transparent', borderRight: 'none' }}
        />
      </Sider>

      <Layout>
        <Header
          style={{
            background: '#1a1d27',
            borderBottom: '1px solid #2d3142',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '0 24px',
            height: 56,
          }}
        >
          <Space>
            {currentProject && (
              <Text type="secondary" style={{ fontSize: 13 }}>
                {currentProject.name} · v{currentProject.currentVersion}
              </Text>
            )}
          </Space>
          <Space>
            {reviewRequired && (
              <Badge dot>
                <Button
                  size="small"
                  icon={<ThunderboltOutlined />}
                  onClick={() => setDrawerOpen(!drawerOpen)}
                >
                  运行状态
                </Button>
              </Badge>
            )}
            {!reviewRequired && (
              <Button
                size="small"
                icon={<ThunderboltOutlined />}
                onClick={() => setDrawerOpen(!drawerOpen)}
              >
                运行状态
              </Button>
            )}
          </Space>
        </Header>

        <Content style={{ overflow: 'auto' }}>
          <Outlet />
        </Content>
      </Layout>

      <RunDrawer />
    </Layout>
  )
}

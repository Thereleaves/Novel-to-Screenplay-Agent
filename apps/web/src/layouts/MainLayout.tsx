import { Layout, Menu, Badge, Button, Space, Typography } from 'antd'
import {
  ProjectOutlined,
  ImportOutlined,
  ApartmentOutlined,
  EditOutlined,
  BookOutlined,
  LinkOutlined,
  ThunderboltOutlined,
} from '@ant-design/icons'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useStore } from '@/store/useStore'
import RunDrawer from '@/components/RunDrawer'

const { Header, Sider, Content } = Layout
const { Text } = Typography

const menuItems = [
  { key: '/projects', icon: <ProjectOutlined />, label: '项目首页' },
  { key: '/import', icon: <ImportOutlined />, label: '导入文本' },
  { key: '/structure', icon: <ApartmentOutlined />, label: '结构确认' },
  { key: '/screenplay', icon: <EditOutlined />, label: '完整剧本' },
  { key: '/rolebook', icon: <BookOutlined />, label: '角色本' },
  { key: '/compare', icon: <LinkOutlined />, label: '对照视图' },
]

export default function MainLayout() {
  const location = useLocation()
  const navigate = useNavigate()
  const { currentProject, currentRun, setDrawerOpen, drawerOpen } = useStore()

  const activeKey = '/' + location.pathname.split('/')[1] || '/projects'
  const pending = currentRun?.pending_review_count ?? 0

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider width={220} style={{ background: '#1a1d27', borderRight: '1px solid #2d3142' }}>
        <div style={{ padding: '20px 16px', borderBottom: '1px solid #2d3142' }}>
          <Text strong style={{ fontSize: 16, color: '#6c8aff' }}>
            📖 小说转剧本 Agent
          </Text>
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[activeKey]}
          items={menuItems}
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
                {currentProject.name} · v{currentProject.current_version}
              </Text>
            )}
          </Space>
          <Space>
            {pending > 0 && (
              <Badge count={pending} size="small">
                <Button
                  size="small"
                  icon={<ThunderboltOutlined />}
                  onClick={() => setDrawerOpen(!drawerOpen)}
                >
                  运行状态
                </Button>
              </Badge>
            )}
            {pending === 0 && (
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

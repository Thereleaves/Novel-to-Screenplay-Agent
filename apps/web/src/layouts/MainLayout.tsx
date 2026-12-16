import { useEffect } from 'react'
import PresentationGuide from '@/components/PresentationGuide'
import { Layout, Menu, Badge, Button, Space, Typography, Tag, message } from 'antd'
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
  const { currentProject, currentRun, setDrawerOpen, drawerOpen, loadCurrentRun, loadProject } = useStore()

  // Run locator — the run id lives in the URL (?run=...) so a page refresh can
  // restore the current run instead of losing it (D2).
  const runQuery = new URLSearchParams(location.search).get('run')
  const fulltext = location.pathname.includes('/fulltext/')
  useEffect(() => {
    if (fulltext && projectId && useStore.getState().currentProject?.id !== projectId) void loadProject(projectId)
  }, [fulltext, projectId, loadProject])

  // 1) Persist the current run id into the URL (replace — no history spam).
  useEffect(() => {
    if (fulltext || !currentRun?.runId || !projectId || currentRun.projectId !== projectId) return
    const params = new URLSearchParams(location.search)
    // An explicit URL target wins over a run retained in memory.
    if (params.has('run')) return
    params.set('run', currentRun.runId)
    navigate(`${location.pathname}?${params.toString()}`, { replace: true })
  }, [fulltext, currentRun?.runId, currentRun?.projectId, projectId, location.pathname, location.search, navigate])

  // 2) Refresh recovery — if the URL carries a run id but the store is empty
  // (or holds a different run), restore it from the real backend, then let
  // the page effects re-load structure / results with the restored run id.
  useEffect(() => {
    const runId = runQuery
    if (fulltext || !runId || !projectId) return
    const existing = useStore.getState().currentRun
    if (existing?.runId === runId && existing.projectId === projectId) return
    let active = true
    // Invalidate old results/polling before requesting a different URL target.
    useStore.getState().setCurrentRun(null)
    const clearRunQuery = () => {
      const params = new URLSearchParams(location.search)
      params.delete('run')
      navigate({ pathname: location.pathname, search: params.toString() }, { replace: true })
    }

    loadCurrentRun(runId, { projectId, isCurrent: () => active })
      .then(() => {
        if (!active) return
        const restored = useStore.getState().currentRun
        if (!restored || restored.runId !== runId) {
          // Not found / network failure — loadCurrentRun already stored the error.
          message.warning('无法恢复该运行记录（已失效或后端暂不可用）')
          clearRunQuery()
          return
        }
        if (restored.projectId !== projectId) {
          // Run belongs to another project — reject and clear it.
          message.warning('该运行记录不属于当前项目，已忽略')
          useStore.getState().setCurrentRun(null)
          clearRunQuery()
          return
        }
        // Deep links to result pages must also restore header/project metadata.
        // Load only after the matching run is established so it is not cleared.
        if (useStore.getState().currentProject?.id !== projectId) void loadProject(projectId)
      })
      .catch(() => {
        if (!active) return
        message.warning('无法恢复该运行记录，请重新发起运行')
        clearRunQuery()
      })
    return () => { active = false }
  }, [fulltext, runQuery, projectId, location.pathname, location.search, loadCurrentRun, loadProject, navigate])

  const projectMenu = projectId
    ? [
        { key: '/projects', icon: <ProjectOutlined />, label: '项目首页' },
        { key: `/projects/${projectId}/import`, icon: <ImportOutlined />, label: '导入文本' },
        { key: `/projects/${projectId}/structure`, icon: <ApartmentOutlined />, label: '结构确认' },
        { key: `/projects/${projectId}/screenplay`, icon: <EditOutlined />, label: '完整剧本' },
        { key: `/projects/${projectId}/rolebook`, icon: <BookOutlined />, label: '角色本' },
        { key: `/projects/${projectId}/compare`, icon: <LinkOutlined />, label: '对照视图' },
      ]
    : [
        { key: '/projects', icon: <ProjectOutlined />, label: '项目首页' },
      ]

  const fulltextMenu = projectId && fulltext ? [
    { key: '/projects', icon: <ProjectOutlined />, label: '项目首页' },
    { key: `/projects/${projectId}/fulltext/import`, icon: <ImportOutlined />, label: '导入文本' },
    { key: `/projects/${projectId}/fulltext/review`, icon: <ApartmentOutlined />, label: '生成与复核' },
    { key: `/projects/${projectId}/fulltext/scoring`, icon: <ThunderboltOutlined />, label: 'AI 台词评分' },
    { key: `/projects/${projectId}/fulltext/screenplay`, icon: <EditOutlined />, label: '完整剧本' },
    { key: `/projects/${projectId}/fulltext/rolebook`, icon: <BookOutlined />, label: '角色本' },
    { key: `/projects/${projectId}/fulltext/compare`, icon: <LinkOutlined />, label: '对照视图' },
  ] : projectMenu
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
          items={fulltextMenu}
          onClick={({ key }) => {
            const matchesRun = !fulltext && projectId && currentRun?.projectId === projectId
              && key.startsWith(`/projects/${projectId}/`)
            // Include the run in the navigation itself: a refresh must not race
            // the effect that previously appended this query after rendering.
            navigate(matchesRun ? `${key}?run=${encodeURIComponent(currentRun.runId)}` : key)
          }}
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
            <PresentationGuide />
            {fulltext && <Tag color="blue">全文分段运行</Tag>}
            {!fulltext && reviewRequired && (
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
            {!fulltext && !reviewRequired && (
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

      {!fulltext && <RunDrawer />}
    </Layout>
  )
}

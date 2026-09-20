import { useState, useMemo } from 'react'
import { Card, Row, Col, Input, Upload, Button, Space, Statistic, Tag, Typography, Alert, message, Divider } from 'antd'
import { InboxOutlined, FileTextOutlined, PlayCircleOutlined, CopyOutlined } from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'
import { useStore } from '@/store/useStore'
import { getDemoNovelText } from '@/services/projectService'

const { TextArea } = Input
const { Title, Text } = Typography
const { Dragger } = Upload

export default function ImportPage() {
  const navigate = useNavigate()
  const { setCurrentProject, currentProject } = useStore()
  const [text, setText] = useState('')
  const [analyzing, setAnalyzing] = useState(false)

  const charCount = useMemo(() => {
    const chineseChars = (text.match(/[\u4e00-\u9fa5]/g) || []).length
    return { total: text.length, chinese: chineseChars }
  }, [text])

  const paragraphCount = useMemo(() => {
    return text.trim().split(/\n\s*\n/).filter((p) => p.trim().length > 0).length
  }, [text])

  const inRange = charCount.chinese >= 3000 && charCount.chinese <= 10000

  const handlePasteDemo = () => {
    setText(getDemoNovelText())
    message.success('已粘贴演示文本')
  }

  const handleAnalyze = () => {
    if (charCount.chinese < 300) {
      message.warning('文本过短，请至少输入 300 汉字')
      return
    }
    setAnalyzing(true)
    setTimeout(() => {
      setAnalyzing(false)
      message.success('解析任务已创建，正在运行 INGEST → ANALYZE...')
      useStore.getState().setDrawerOpen(true)
      navigate('/structure')
    }, 1500)
  }

  return (
    <div className="page-container">
      <h1 className="page-title">导入小说文本</h1>

      <Row gutter={24}>
        <Col xs={24} lg={16}>
          <Card title={<Space><FileTextOutlined /> 文本输入</Space>}>
            <Space direction="vertical" style={{ width: '100%' }} size="middle">
              <Dragger
                accept=".txt,.docx"
                multiple={false}
                beforeUpload={(file) => {
                  const reader = new FileReader()
                  reader.onload = (e) => {
                    setText(e.target?.result as string)
                    message.success(`${file.name} 已加载`)
                  }
                  reader.readAsText(file)
                  return false
                }}
                style={{ background: '#151821', borderColor: '#2d3142' }}
              >
                <p className="ant-upload-drag-icon">
                  <InboxOutlined style={{ color: '#6c8aff' }} />
                </p>
                <p className="ant-upload-text">拖拽 .txt / .docx 文件到此处</p>
                <p className="ant-upload-hint">UTF-8 编码，单章 3,000–10,000 汉字</p>
              </Dragger>

              <Divider>或直接粘贴文本</Divider>

              <TextArea
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder="在此粘贴小说文本…"
                autoSize={{ minRows: 8, maxRows: 20 }}
                style={{ background: '#151821', borderColor: '#2d3142' }}
              />

              <Space>
                <Button icon={<CopyOutlined />} onClick={handlePasteDemo}>
                  粘贴演示文本
                </Button>
                <Button
                  type="primary"
                  icon={<PlayCircleOutlined />}
                  size="large"
                  loading={analyzing}
                  onClick={handleAnalyze}
                  disabled={charCount.chinese < 1}
                >
                  开始解析
                </Button>
              </Space>
            </Space>
          </Card>
        </Col>

        <Col xs={24} lg={8}>
          <Card title="文本统计">
            <Space direction="vertical" style={{ width: '100%' }} size="large">
              <Statistic title="总字符数" value={charCount.total} />
              <Statistic title="汉字数" value={charCount.chinese} />
              <Statistic title="段落数" value={paragraphCount} />
              <div>
                <Text type="secondary">P0 约束</Text>
                <div style={{ marginTop: 8 }}>
                  {inRange ? (
                    <Tag color="success">在 3,000–10,000 汉字范围内</Tag>
                  ) : charCount.chinese === 0 ? (
                    <Tag>等待输入…</Tag>
                  ) : charCount.chinese < 3000 ? (
                    <Tag color="warning">不足 3,000 汉字</Tag>
                  ) : (
                    <Tag color="error">超过 10,000 汉字</Tag>
                  )}
                </div>
              </div>
            </Space>
          </Card>

          <Card title="改编参数" style={{ marginTop: 16 }}>
            <Space direction="vertical" style={{ width: '100%' }}>
              <div>
                <Text type="secondary">目标格式</Text>
                <div style={{ marginTop: 4 }}>
                  <Tag color="green">短剧 (short_drama)</Tag>
                </div>
              </div>
              <div>
                <Text type="secondary">风格参数</Text>
                <div style={{ marginTop: 4, color: '#6b7080', fontSize: 12 }}>
                  P0 使用默认改编风格
                </div>
              </div>
            </Space>
          </Card>

          <Alert
            type="info"
            showIcon
            message="解析流程"
            description="INGEST（文本规范化）→ ANALYZE（结构分析）→ REVIEW（人工确认）→ ADAPT（剧本生成）"
            style={{ marginTop: 16 }}
          />
        </Col>
      </Row>
    </div>
  )
}

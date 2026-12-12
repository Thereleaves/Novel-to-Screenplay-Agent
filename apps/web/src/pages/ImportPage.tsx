import { useState, useMemo, useEffect, useRef } from 'react'
import {
  Card,
  Row,
  Col,
  Input,
  Upload,
  Button,
  Space,
  Statistic,
  Tag,
  Typography,
  Alert,
  message,
  Divider,
  Spin,
} from 'antd'
import {
  InboxOutlined,
  FileTextOutlined,
  PlayCircleOutlined,
  CopyOutlined,
} from '@ant-design/icons'
import { useNavigate, useParams } from 'react-router-dom'
import { useStore } from '@/store/useStore'
import { getDemoNovelText, uploadSource } from '@/services/runService'
import twoSceneSample from '@/assets/archive_courtyard.txt?raw'
import ChapterImportEntry from '@/components/ChapterImportEntry'

const { TextArea } = Input
const { Text } = Typography
const { Dragger } = Upload

export default function ImportPage() {
  const { projectId } = useParams() as { projectId: string }
  // A route switch must not carry another project's draft, token or experiment session.
  return <ProjectImport key={projectId} projectId={projectId} />
}

function ProjectImport({ projectId }: { projectId: string }) {
  const navigate = useNavigate()
  const { currentProject, startRun, loadProject, projectLoading } = useStore()
  const [text, setText] = useState('')
  const [fileName, setFileName] = useState<string>('pasted.txt')
  const [uploadedFile, setUploadedFile] = useState<File | null>(null)
  const [analyzing, setAnalyzing] = useState(false)
  const [demoLoading, setDemoLoading] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [readingFile, setReadingFile] = useState(false)
  const fileReader = useRef<FileReader | null>(null)
  useEffect(() => () => {
    fileReader.current?.abort(); fileReader.current = null
  }, [])
  const cancelFileRead = () => {
    fileReader.current?.abort(); fileReader.current = null; setReadingFile(false)
  }

  // Load project if not already set (handles page refresh)
  useEffect(() => {
    if (projectId && currentProject?.id !== projectId) {
      loadProject(projectId)
    }
  }, [projectId, currentProject, loadProject])

  const charCount = useMemo(() => {
    const chineseChars = (text.match(/[\u4e00-\u9fa5]/g) || []).length
    return { total: text.length, chinese: chineseChars }
  }, [text])

  const paragraphCount = useMemo(() => {
    return text.trim().split(/\n\s*\n/).filter((p) => p.trim().length > 0).length
  }, [text])

  // DOCX files are binary ZIP archives — they cannot be read or validated as
  // text client-side. The backend parses and validates DOCX content.
  const isDocx = uploadedFile?.name.toLowerCase().endsWith('.docx') ?? false

  const handlePasteDemo = async () => {
    cancelFileRead()
    setDemoLoading(true)
    try {
      const demo = await getDemoNovelText()
      setText(demo)
      setFileName('demo_novel.txt')
      setUploadedFile(null) // demo text is pasted, not a file upload
      message.success('已粘贴演示文本')
    } catch (err) {
      message.error(err instanceof Error ? err.message : '加载失败')
    } finally {
      setDemoLoading(false)
    }
  }

  const handleFileUpload = (file: File) => {
    cancelFileRead()
    setUploadedFile(file)
    setFileName(file.name)

    // For .docx files, do NOT read as text — DOCX is a binary ZIP archive,
    // reading it as text produces garbage. The backend parses and validates
    // DOCX content. For .txt files, read as text for preview / character count.
    if (file.name.toLowerCase().endsWith('.docx')) {
      setText('')
    } else {
      const reader = new FileReader()
      fileReader.current = reader
      setText(''); setReadingFile(true)
      reader.onload = (e) => {
        if (fileReader.current !== reader) return
        setText(e.target?.result as string)
        fileReader.current = null; setReadingFile(false)
      }
      reader.onerror = () => {
        if (fileReader.current !== reader) return
        fileReader.current = null; setReadingFile(false)
        setUploadedFile(null); message.error('TXT 读取失败，请重新选择文件或粘贴正文')
      }
      reader.readAsText(file)
    }

    // Return false to prevent antd's default upload behavior
    return false
  }

  const handleAnalyze = async () => {
    // Keep this aligned with the button; short presentation samples are valid.
    // File parsing and configured size limits remain authoritative on the backend.
    if (!isDocx && charCount.chinese < 1) {
      message.warning('请先输入小说文本')
      return
    }
    if (!projectId) {
      message.error('项目不存在')
      return
    }

    setAnalyzing(true)
    const epoch = useStore.getState().workspaceEpoch

    // Step 1: Upload source document (separate try/catch — if this fails,
    // we must NOT start a run. e.g. 409 "project already has source document")
    setUploading(true)
    try {
      if (uploadedFile) {
        // D1-2: Send the actual File object via FormData (multipart upload)
        // The browser sets the multipart boundary automatically.
        // We do NOT read file text as a substitute — we pass the File directly.
        const result = await uploadSource({
          projectId,
          file: uploadedFile,
          filename: fileName,
        })
        if (useStore.getState().workspaceEpoch !== epoch) {
          setUploading(false)
          setAnalyzing(false)
          return
        }
        useStore.getState().setSourceDocumentId(result.sourceId)
      } else {
        // Text paste mode — send as text field
        const result = await uploadSource({
          projectId,
          text,
          filename: fileName,
        })
        if (useStore.getState().workspaceEpoch !== epoch) {
          setUploading(false)
          setAnalyzing(false)
          return
        }
        useStore.getState().setSourceDocumentId(result.sourceId)
      }
    } catch (uploadErr) {
      // Upload failed — show the FastAPI error detail (e.g. 409) and abort.
      message.error(uploadErr instanceof Error ? uploadErr.message : '上传源文档失败')
      setUploading(false)
      setAnalyzing(false)
      return
    }
    setUploading(false)

    // Step 2: Trigger analyze run (only after upload succeeds).
    // startRun starts polling for status updates automatically.
    try {
      await startRun(projectId)
      if (useStore.getState().currentRun?.projectId !== projectId) return
      message.success('解析任务已创建，正在运行 INGEST → ANALYZE...')
      navigate(`/projects/${projectId}/structure`)
    } catch (runErr) {
      message.error(runErr instanceof Error ? runErr.message : '启动解析失败')
    } finally {
      setAnalyzing(false)
    }
  }

  if ((currentProject?.id !== projectId && projectId) || projectLoading) {
    return (
      <div className="page-container" style={{ textAlign: 'center', paddingTop: 120 }}>
        <Spin tip="加载中..." />
      </div>
    )
  }

  return (
    <div className="page-container">
      <h1 className="page-title">导入小说文本</h1>
      <Card title="快速初稿 · 全文生成" style={{ marginBottom: 24 }}>
        <Space direction="vertical">
          <Typography.Text>导入全文后，点一次即可按段连续生成。完成后可对照原文、集中修改并导出 Word。</Typography.Text>
          <Button type="primary" onClick={() => navigate(`/projects/${projectId}/fulltext/import`, { state: { text } })}>
            进入快速初稿
          </Button>
        </Space>
      </Card>
      <ChapterImportEntry projectId={projectId} text={text} isDocx={isDocx}
        disabled={analyzing || uploading || readingFile || demoLoading} />

      <Row gutter={24}>
        <Col xs={24} lg={16}>
          <Card
            title={
              <Space>
                <FileTextOutlined /> 文本输入
              </Space>
            }
          >
            <Space direction="vertical" style={{ width: '100%' }} size="middle">
              <Dragger
                accept=".txt,.docx"
                multiple={false}
                beforeUpload={handleFileUpload}
                style={{ background: '#151821', borderColor: '#2d3142' }}
                fileList={uploadedFile ? [{ uid: '1', name: uploadedFile.name, status: 'done' as const }] : []}
                onRemove={() => {
                  cancelFileRead()
                  setUploadedFile(null)
                  setText('')
                  setFileName('pasted.txt')
                }}
              >
                <p className="ant-upload-drag-icon">
                  <InboxOutlined style={{ color: '#6c8aff' }} />
                </p>
                <p className="ant-upload-text">拖拽 .txt / .docx 文件到此处</p>
                <p className="ant-upload-hint">TXT 请使用 UTF-8 编码；单章节，可含多个场景</p>
              </Dragger>

              <Divider>或直接粘贴文本</Divider>

              <TextArea
                value={text}
                onChange={(e) => {
                  cancelFileRead()
                  setText(e.target.value)
                  // If user edits text manually, clear the file upload state
                  if (uploadedFile) {
                    setUploadedFile(null)
                  }
                }}
                placeholder="在此粘贴小说文本…"
                autoSize={{ minRows: 8, maxRows: 20 }}
                style={{ background: '#151821', borderColor: '#2d3142' }}
              />

              <Space wrap>
                <Button icon={<CopyOutlined />} onClick={handlePasteDemo} loading={demoLoading}>
                  粘贴演示文本
                </Button>
                <Button onClick={() => {
                  cancelFileRead()
                  setText(twoSceneSample)
                  setFileName('archive_courtyard_20261103.txt')
                  setUploadedFile(null)
                  message.success('已填入双场样例，尚未上传或调用模型')
                }}>填入双场样例</Button>
                <Button
                  type="primary"
                  icon={<PlayCircleOutlined />}
                  size="large"
                  loading={analyzing}
                  onClick={handleAnalyze}
                  disabled={readingFile || demoLoading || (!isDocx && charCount.chinese < 1)}
                >
                  {uploading ? '上传源文档…' : '开始解析'}
                </Button>
              </Space>
              <Text type="secondary">样例只填入原文，不预置生成结果。点击“开始解析”后才提交后端；真实模型输出可能变化。</Text>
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
                <Text type="secondary">输入说明</Text>
                <div style={{ marginTop: 8 }}>
                  {isDocx ? (
                    <Tag color="processing">DOCX 由后端解析</Tag>
                  ) : charCount.chinese === 0 ? (
                    <Tag>等待输入…</Tag>
                  ) : (
                    <Tag color="blue">文本已填入，尚未提交</Tag>
                  )}
                </div>
                <Text type="secondary">短样例也可解析。建议先用短文本演示，可接受长度以后端配置为准。</Text>
              </div>
              {uploadedFile && (
                <div>
                  <Text type="secondary">上传方式</Text>
                  <div style={{ marginTop: 4 }}>
                    <Tag color="blue">文件上传 ({(uploadedFile.size / 1024).toFixed(1)} KB)</Tag>
                  </div>
                </div>
              )}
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
                  当前使用默认改编风格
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

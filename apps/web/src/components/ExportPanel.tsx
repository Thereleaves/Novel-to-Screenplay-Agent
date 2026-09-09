import { useState } from 'react'
import {
  Card, Space, Radio, Select, Switch, Button, Divider, Typography, Alert,
  message, Tag,
} from 'antd'
import {
  DownloadOutlined, FileMarkdownOutlined, FileWordOutlined,
  FileTextOutlined, EyeOutlined, CheckCircleOutlined,
} from '@ant-design/icons'
import type { MockExportFormat, MockExportScope, MockScreenplay, MockRolebook, MockCharacter } from '@/mock/types'
import { generateExport, downloadFile } from '@/utils/exporter'

const { Text, Paragraph } = Typography

interface ExportPanelProps {
  screenplay: MockScreenplay
  characters: MockCharacter[]
  rolebook?: MockRolebook
  projectId: string
}

export default function ExportPanel({
  screenplay, characters, rolebook, projectId,
}: ExportPanelProps) {
  const [format, setFormat] = useState<MockExportFormat>('markdown')
  const [scope, setScope] = useState<MockExportScope>('screenplay')
  const [roleId, setRoleId] = useState<string | undefined>(rolebook?.character_id)
  const [includeEvidence, setIncludeEvidence] = useState(true)
  const [includeMetadata, setIncludeMetadata] = useState(true)
  const [preview, setPreview] = useState<string | null>(null)
  const [exported, setExported] = useState(false)

  const rolebooks: MockRolebook[] = rolebook ? [rolebook] : []

  const handlePreview = () => {
    const rb = scope === 'rolebook' ? rolebooks.find((r) => r.character_id === roleId) : undefined
    const result = generateExport(format, scope, { screenplay, characters, rolebook: rb }, {
      includeEvidence,
      includeMetadata,
    })
    setPreview(result.content)
  }

  const handleDownload = () => {
    const rb = scope === 'rolebook' ? rolebooks.find((r) => r.character_id === roleId) : undefined
    const result = generateExport(format, scope, { screenplay, characters, rolebook: rb }, {
      includeEvidence,
      includeMetadata,
    })
    downloadFile(result.content, result.filename, format)
    setExported(true)
    message.success(`已导出: ${result.filename}`)
  }

  const formatIcon = (fmt: MockExportFormat) => {
    switch (fmt) {
      case 'markdown': return <FileMarkdownOutlined />
      case 'docx': return <FileWordOutlined />
      case 'json': return <FileTextOutlined />
    }
  }

  return (
    <Card
      title={
        <Space>
          <DownloadOutlined />
          <span>导出</span>
        </Space>
      }
      size="small"
      style={{ marginBottom: 16 }}
    >
      <Space direction="vertical" size="middle" style={{ width: '100%' }}>

        {/* Format Selection */}
        <div>
          <Text type="secondary" style={{ fontSize: 12, display: 'block', marginBottom: 8 }}>
            导出格式
          </Text>
          <Radio.Group
            value={format}
            onChange={(e) => { setFormat(e.target.value); setPreview(null); setExported(false) }}
            buttonStyle="solid"
          >
            <Radio.Button value="markdown">
              <Space size={4}>
                <FileMarkdownOutlined /> Markdown
              </Space>
            </Radio.Button>
            <Radio.Button value="docx">
              <Space size={4}>
                <FileWordOutlined /> Word
              </Space>
            </Radio.Button>
            <Radio.Button value="json">
              <Space size={4}>
                <FileTextOutlined /> JSON
              </Space>
            </Radio.Button>
          </Radio.Group>
        </div>

        {/* Scope Selection */}
        <div>
          <Text type="secondary" style={{ fontSize: 12, display: 'block', marginBottom: 8 }}>
            导出范围
          </Text>
          <Radio.Group
            value={scope}
            onChange={(e) => { setScope(e.target.value); setPreview(null); setExported(false) }}
          >
            <Radio value="screenplay">完整剧本</Radio>
            <Radio value="rolebook">角色本</Radio>
            <Radio value="full">全部（剧本+元数据）</Radio>
          </Radio.Group>
        </div>

        {/* Role selection for rolebook export */}
        {scope === 'rolebook' && (
          <div>
            <Text type="secondary" style={{ fontSize: 12, display: 'block', marginBottom: 8 }}>
              选择角色
            </Text>
            <Select
              value={roleId}
              onChange={(v) => { setRoleId(v); setPreview(null); setExported(false) }}
              style={{ width: 200 }}
              options={rolebooks.map((r) => ({
                value: r.character_id,
                label: r.character_name,
              }))}
              placeholder="选择角色"
            />
            {rolebooks.length === 0 && (
              <Text type="warning" style={{ fontSize: 12, marginLeft: 8 }}>
                暂无角色本数据
              </Text>
            )}
          </div>
        )}

        {/* Options */}
        <div>
          <Space size="large">
            <Space size={4}>
              <Switch
                size="small"
                checked={includeEvidence}
                onChange={(c) => { setIncludeEvidence(c); setPreview(null) }}
              />
              <Text style={{ fontSize: 13 }}>包含证据链</Text>
            </Space>
            <Space size={4}>
              <Switch
                size="small"
                checked={includeMetadata}
                onChange={(c) => { setIncludeMetadata(c); setPreview(null) }}
              />
              <Text style={{ fontSize: 13 }}>包含元数据</Text>
            </Space>
          </Space>
        </div>

        <Divider style={{ margin: '4px 0' }} />

        {/* Action Buttons */}
        <Space>
          <Button
            icon={<EyeOutlined />}
            onClick={handlePreview}
          >
            预览
          </Button>
          <Button
            type="primary"
            icon={<DownloadOutlined />}
            onClick={handleDownload}
          >
            下载{formatIcon(format)}
          </Button>
          {exported && (
            <Tag icon={<CheckCircleOutlined />} color="success">
              已导出
            </Tag>
          )}
        </Space>

        {/* Preview */}
        {preview !== null && (
          <>
            <Divider style={{ margin: '4px 0' }} />
            <div>
              <Text type="secondary" style={{ fontSize: 12, display: 'block', marginBottom: 8 }}>
                预览
              </Text>
              <pre
                style={{
                  background: 'rgba(255,255,255,0.03)',
                  border: '1px solid rgba(255,255,255,0.06)',
                  borderRadius: 6,
                  padding: 12,
                  maxHeight: 300,
                  overflow: 'auto',
                  fontSize: 12,
                  lineHeight: 1.5,
                  whiteSpace: 'pre-wrap',
                  wordBreak: 'break-word',
                  margin: 0,
                }}
              >
                {preview.slice(0, 2000)}
                {preview.length > 2000 && '\n\n... (预览截断，完整内容请下载查看)'}
              </pre>
            </div>
          </>
        )}

        {/* Info */}
        <Alert
          type="info"
          showIcon={false}
          message={
            <span style={{ fontSize: 12 }}>
              Markdown 适合版本管理和 Git 追踪；Word 适合打印和批注；JSON 包含完整结构化数据。
            </span>
          }
          style={{ padding: '6px 12px' }}
        />
      </Space>
    </Card>
  )
}

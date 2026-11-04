import { useState, useEffect, useRef } from 'react'
import {
  Card, Space, Radio, Select, Switch, Button, Divider, Typography, Alert,
  message, Tag,
} from 'antd'
import {
  DownloadOutlined, FileMarkdownOutlined, FileWordOutlined,
  FileTextOutlined, EyeOutlined, CheckCircleOutlined,
} from '@ant-design/icons'
import type { ScreenplayVM, RolebookVM, CharacterVM, RunStatusVM, ValidationReportVM } from '@/types/viewModels'
import { generateExport, downloadFile, exportBlockedReason, withExportContext, type ExportFormat, type ExportScope } from '@/utils/exporter'

const { Text } = Typography

interface ExportPanelProps {
  screenplay: ScreenplayVM
  characters: CharacterVM[]
  rolebook?: RolebookVM
  rolebooks?: RolebookVM[]
  projectId: string
  run: RunStatusVM | null
  validation: ValidationReportVM | null
  initialScope?: ExportScope
}

export default function ExportPanel({
  screenplay, characters, rolebook, rolebooks: providedRolebooks, projectId, run, validation, initialScope = 'screenplay',
}: ExportPanelProps) {
  const [format, setFormat] = useState<ExportFormat>('markdown')
  const [scope, setScope] = useState<ExportScope>(initialScope)
  const [roleId, setRoleId] = useState<string | undefined>(rolebook?.character_id ?? providedRolebooks?.[0]?.character_id)
  const [includeEvidence, setIncludeEvidence] = useState(true)
  const [includeMetadata, setIncludeMetadata] = useState(true)
  const [preview, setPreview] = useState<string | null>(null)
  const [exported, setExported] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const generation = useRef(0)

  const rolebooks: RolebookVM[] = providedRolebooks ?? (rolebook ? [rolebook] : [])
  const blockedReason = exportBlockedReason(projectId, screenplay, run, validation)
  const exportUnavailable = Boolean(blockedReason) || (scope === 'rolebook' && !rolebooks.some((item) => item.character_id === roleId))

  useEffect(() => {
    setPreview(null); setExported(false); setDownloading(false)
    generation.current += 1
    return () => { generation.current += 1 }
  }, [screenplay, characters, providedRolebooks, rolebook, run, validation, includeEvidence, includeMetadata, format, scope, roleId, projectId])

  const buildExport = () => {
    if (exportUnavailable || !run || !validation) throw new Error(blockedReason ?? '角色本尚未就绪')
    const selected = scope === 'rolebook' ? rolebooks.find((r) => r.character_id === roleId) : undefined
    const rb = selected ? { ...selected, character_name:
      characters.find((c) => c.id === selected.character_id)?.name ?? selected.character_name } : undefined
    const result = generateExport(format, scope, { screenplay, characters, rolebook: rb }, {
      includeEvidence, includeMetadata,
    })
    return { data: { screenplay, characters, rolebook: rb }, context: { run, validation },
      content: withExportContext(result.content, format, { run, validation }),
      filename: `${result.filename}_v${rb?.version ?? screenplay.version}_${run.runId}` }
  }

  const handlePreview = () => {
    try { setPreview(buildExport().content) }
    catch (error) { message.error(error instanceof Error ? error.message : '预览失败') }
  }

  const handleDownload = async () => {
    const current = generation.current
    try {
      const result = buildExport()
      if (format === 'docx') {
        setDownloading(true)
        const { generateNativeDocx } = await import('@/utils/docxExporter')
        const blob = await generateNativeDocx(scope, result.data, { includeEvidence, includeMetadata }, result.context)
        if (generation.current !== current) return
        downloadFile(blob, result.filename, format)
      } else downloadFile(result.content, result.filename, format)
      setExported(true)
      message.success({ key: 'local-export', content: '已发起浏览器下载，请检查下载目录' })
    } catch (error) {
      if (generation.current === current) message.error(error instanceof Error ? error.message : '下载失败')
    } finally { if (generation.current === current) setDownloading(false) }
  }

  const formatIcon = (fmt: ExportFormat) => {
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
        {blockedReason && <Alert type="warning" showIcon message={blockedReason} />}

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
            <Radio.Button value="markdown" aria-label="Markdown">
              <Space size={4}>
                <FileMarkdownOutlined /> Markdown
              </Space>
            </Radio.Button>
            <Radio.Button value="docx" aria-label="Word（.docx）">
              <Space size={4}>
                <FileWordOutlined /> Word（.docx）
              </Space>
            </Radio.Button>
            <Radio.Button value="json" aria-label="JSON">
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
                label: characters.find((c) => c.id === r.character_id)?.name ?? r.character_name,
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
                disabled={format === 'json' || scope === 'rolebook'}
                checked={scope !== 'rolebook' && (format === 'json' || includeEvidence)}
                onChange={(c) => { setIncludeEvidence(c); setPreview(null) }}
              />
              <Text style={{ fontSize: 13 }}>包含剧本证据引用</Text>
            </Space>
            <Space size={4}>
              <Switch
                size="small"
                disabled={format === 'json'}
                checked={format === 'json' || includeMetadata}
                onChange={(c) => { setIncludeMetadata(c); setPreview(null) }}
              />
              <Text style={{ fontSize: 13 }}>包含文档头元数据</Text>
            </Space>
          </Space>
        </div>

        <Divider style={{ margin: '4px 0' }} />

        {/* Action Buttons */}
        <Space>
          <Button
            icon={<EyeOutlined />}
            disabled={exportUnavailable}
            onClick={handlePreview}
          >
            预览
          </Button>
          <Button
            type="primary"
            loading={downloading}
            disabled={exportUnavailable}
            icon={<DownloadOutlined />}
            onClick={handleDownload}
          >
            下载{formatIcon(format)}
          </Button>
          {exported && (
            <Tag icon={<CheckCircleOutlined />} color="success">
              已发起下载
            </Tag>
          )}
        </Space>

        {/* Preview */}
        {preview !== null && (
          <>
            <Divider style={{ margin: '4px 0' }} />
            <div>
              <Text type="secondary" style={{ fontSize: 12, display: 'block', marginBottom: 8 }}>
                {format === 'docx' ? '内容预览（HTML 文本，不代表 Word 排版）' : '预览'}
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
              导出为浏览器本地文件；Word 为原生 .docx；JSON 为页面展示模型（非 canonical artifact）。
              运行标识与校验提示始终保留；下载不会修改服务器产物或运行状态。
              JSON 保留全部展示字段；证据引用仅含 ID，不是完整原文归档。
            </span>
          }
          style={{ padding: '6px 12px' }}
        />
      </Space>
    </Card>
  )
}

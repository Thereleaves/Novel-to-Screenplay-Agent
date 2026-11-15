import { useState } from 'react'
import { Alert, Button, Modal, Space } from 'antd'
import ChapterExperiment, { type ChapterDraft } from '@/pages/ChapterExperiment'

/** Same-page entry: no router state, storage, source upload or model dispatch on open. */
export default function ChapterImportEntry({ projectId, text, isDocx, disabled }: {
  projectId: string; text: string; isDocx: boolean; disabled: boolean
}) {
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [draft, setDraft] = useState<ChapterDraft | null>(null)
  const close = () => { if (!busy) setOpen(false) }

  if (import.meta.env.VITE_CHAPTER_EXPERIMENT !== 'true') return null
  return <section aria-label="多章文本入口" style={{ marginBottom: 24 }}>
    <Alert type="info" showIcon message="多章文本（实验）" description={<Space direction="vertical">
      <span>“开始解析”仍走单章流程。多章工作区单独保存与复核，不覆盖项目原文或正式结果；打开不会上传或调用模型。</span>
      <span>需另行启动本机跨章实验服务（8001）并输入访问令牌；服务不可用时不会回退到正式 API。
        支持 TXT／粘贴文本，最多20万字符、默认每章6000字符；可在工作区显式启用长章段落分段。
        无法安全分段时拒绝，不截断。模型操作仍需逐次确认费用。</span>
      {isDocx && !draft && <span>跨章入口暂不解析 DOCX，请改用 UTF-8 TXT 或粘贴正文。</span>}
      {draft && <span>本页已保留实验运行：{draft.run || '尚未填写'}。再次打开恢复实验文本，不重新带入单章草稿；令牌不保留。</span>}
      <Button disabled={disabled || (!draft && isDocx)} onClick={() => {
        if (!draft) setDraft({ project: projectId, run: `run:chapter:${crypto.randomUUID()}`,
          source: '', text, importRequestId: null })
        setOpen(true)
      }}>{draft ? '继续本页跨章运行' : '打开跨章工作区'}</Button>
    </Space>} />
    {open && draft && <Modal open title="多章文本（实验，非正式发布）" width={1040}
      maskClosable={false} keyboard={!busy} closable={!busy} onCancel={close}
      footer={<Button disabled={busy} onClick={close}>关闭工作区（清除令牌，保留原页草稿）</Button>}>
      <ChapterExperiment initialDraft={draft} onDraftChange={setDraft} onBusyChange={setBusy} />
    </Modal>}
  </section>
}

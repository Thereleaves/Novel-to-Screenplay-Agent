import { useState } from 'react'
import { Alert, Button, Modal, Space, Steps, Typography } from 'antd'
import { ReadOutlined } from '@ant-design/icons'

export const presentationSteps = [
  { title: '导入与分析', description: '上传单章文本，识别场景、角色与台词归属。' },
  { title: '人工复核', description: '检查原文证据；存在待复核项时，先确认或改派说话人。' },
  { title: '生成与校验', description: '显式继续生成，逐场改编；全部校验通过后统一发布。' },
  { title: '查看与导出', description: '切换场景、查看角色本与原文对照，导出剧本和角色本。' },
]

export default function PresentationGuide() {
  const [open, setOpen] = useState(false)
  return <>
    <Button size="small" icon={<ReadOutlined />} onClick={() => setOpen(true)}>展示指南</Button>
    <Modal title="课程项目展示指南" open={open} onCancel={() => setOpen(false)}
      footer={<Button type="primary" onClick={() => setOpen(false)}>知道了</Button>} width={680}>
      <Space direction="vertical" size="large" style={{ width: '100%' }}>
        <Typography.Paragraph>
          展示重点：不仅生成剧本，还能解释台词来自哪里、由谁说，以及哪些内容需要人来判断。
        </Typography.Paragraph>
        <Steps direction="vertical" items={presentationSteps} />
        <Alert type="info" showIcon message="请明确说明本次演示的数据来源"
          description="现场生成需要模型配置与网络，可能产生费用；预生成结果是先前保存的产物；测试样例用于演示工程流程，不代表实时模型生成。连接真实后端也不等于正在调用真实模型。" />
        <Typography.Paragraph type="secondary">
          当前范围：单章节、多场景、台词复核、剧本与角色本、证据对照和导出。
          未实现：局部重写、场景合并/拆分、自动断点续跑。校验通过不等于完整文学质量认证。
        </Typography.Paragraph>
      </Space>
    </Modal>
  </>
}

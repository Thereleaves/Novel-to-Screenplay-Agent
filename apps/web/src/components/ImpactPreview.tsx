import { Alert, Space, Tag } from 'antd'
import { WarningOutlined } from '@ant-design/icons'

interface ImpactItem {
  type: string
  count: number
}

interface Props {
  impacts: ImpactItem[]
  onConfirm?: () => void
  onCancel?: () => void
}

export default function ImpactPreview({ impacts, onConfirm, onCancel }: Props) {
  const totalText = impacts.map((i) => `${i.count} 个${i.type}`).join('、')
  return (
    <Alert
      type="warning"
      showIcon
      icon={<WarningOutlined />}
      message="修正影响范围预估"
      description={
        <div>
          <p style={{ marginBottom: 8 }}>保存后将更新：{totalText}</p>
          <Space wrap>
            {impacts.map((i) => (
              <Tag key={i.type} color="orange">
                {i.count} 个{i.type}
              </Tag>
            ))}
          </Space>
          <div style={{ marginTop: 12 }}>
            <Space>
              <a onClick={onConfirm} style={{ color: '#4fd1a5' }}>确认保存修正</a>
              <a onClick={onCancel} style={{ color: '#9499a8' }}>取消</a>
            </Space>
          </div>
        </div>
      }
    />
  )
}

import { Tag, Space, Typography } from 'antd'
import { ClockCircleOutlined, UserOutlined, DiffOutlined } from '@ant-design/icons'
import dayjs from 'dayjs'

const { Text } = Typography

interface Props {
  version: number
  modifier?: string
  createdAt?: string
  diffSummary?: string
}

export default function VersionMeta({ version, modifier, createdAt, diffSummary }: Props) {
  return (
    <Space size="middle" wrap>
      <Tag color="blue">v{version}</Tag>
      {modifier && (
        <Space size={4}>
          <UserOutlined style={{ color: '#9499a8' }} />
          <Text type="secondary">{modifier}</Text>
        </Space>
      )}
      {createdAt && (
        <Space size={4}>
          <ClockCircleOutlined style={{ color: '#9499a8' }} />
          <Text type="secondary">{dayjs(createdAt).format('YYYY-MM-DD HH:mm')}</Text>
        </Space>
      )}
      {diffSummary && (
        <Space size={4}>
          <DiffOutlined style={{ color: '#9499a8' }} />
          <Text type="secondary">{diffSummary}</Text>
        </Space>
      )}
    </Space>
  )
}

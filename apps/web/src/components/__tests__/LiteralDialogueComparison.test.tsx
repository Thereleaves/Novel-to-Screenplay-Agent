import { cleanup, render, screen, within } from '@testing-library/react'
import { afterEach, expect, it } from 'vitest'
import '@testing-library/jest-dom'
import LiteralDialogueComparison from '../LiteralDialogueComparison'

afterEach(cleanup)
it('renders literal evidence safely, separates speaker changes, never offers apply or semantic approval', () => {
  const { container } = render(<LiteralDialogueComparison sceneId="s" label="测试"
    source={[{ id: 'l', scene_id: 's', speaker_id: 'c1', text: '<script> 不拆。' }]}
    lines={[{ line_id: 'l', speaker_id: 'c2', text: '<script> 不拆。' }]} />)
  const panel = screen.getByRole('region', { name: '测试字面对照' })
  expect(within(panel).getByText('逐字相同 1；文字变化 0；整场缺失 0；无法确定 0')).toBeInTheDocument()
  expect(within(panel).getByText(/说话人 ID 变化 1；/)).toBeInTheDocument()
  expect(within(panel).getAllByText('<script> 不拆。')).toHaveLength(2)
  expect(within(panel).getByText(/不检查顺序、因果、语义或质量/)).toBeInTheDocument()
  expect(screen.queryByRole('button')).not.toBeInTheDocument()
  expect(container.querySelector('script')).toBeNull()
})

it('explicitly declines certification when there are no comparison rows', () => {
  render(<LiteralDialogueComparison sceneId="s" label="空列表" source={[]} lines={[]} />)
  expect(screen.getByText('没有可列出的对照行，不代表已通过内容验收。')).toBeInTheDocument()
  expect(screen.queryByRole('table')).not.toBeInTheDocument()
})

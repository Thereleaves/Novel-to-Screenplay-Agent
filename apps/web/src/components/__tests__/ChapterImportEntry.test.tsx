import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import ChapterImportEntry from '../ChapterImportEntry'

const token = 'test-only-entry-token-12345678901234567890'
const text = '第一章 书房\n苏晚说：“我记住了。”'
const props = { projectId: 'book', text, isDocx: false, disabled: false }
const open = () => fireEvent.click(screen.getByRole('button', { name: /打开跨章工作区|继续本页跨章运行/ }))
const close = () => fireEvent.click(screen.getByRole('button', { name: /关闭工作区/ }))
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.unstubAllEnvs() })

it('has no entry by default and makes no experimental requests', () => {
  vi.stubEnv('VITE_CHAPTER_EXPERIMENT', '')
  const fetcher = vi.fn(); vi.stubGlobal('fetch', fetcher)
  render(<ChapterImportEntry {...props} />)
  expect(screen.queryByRole('region', { name: '多章文本入口' })).not.toBeInTheDocument()
  expect(fetcher).not.toHaveBeenCalled()
})

it('copies text only on open, binds the project and resumes in memory without retaining credentials', async () => {
  vi.stubEnv('VITE_CHAPTER_EXPERIMENT', 'true')
  const fetcher = vi.fn(), save = vi.fn()
  vi.stubGlobal('fetch', fetcher)
  vi.stubGlobal('localStorage', { setItem: save })
  vi.stubGlobal('sessionStorage', { setItem: save })
  const { rerender } = render(<ChapterImportEntry {...props} />)
  open()
  expect(screen.getByLabelText('小说原文')).toHaveValue(text)
  expect(screen.getByLabelText('项目 ID')).toHaveValue('book')
  expect(screen.getByLabelText('项目 ID')).toHaveAttribute('readonly')
  const run = (screen.getByLabelText('运行 ID') as HTMLInputElement).value
  expect(run).toMatch(/^run:chapter:/)
  fireEvent.change(screen.getByLabelText('访问令牌'), { target: { value: token } })
  fireEvent.change(screen.getByLabelText('小说原文'), { target: { value: text + '\n实验副本' } })
  fireEvent.click(screen.getByLabelText('按段落拆分长章'))
  close()
  expect(screen.queryByLabelText('访问令牌')).not.toBeInTheDocument()
  rerender(<ChapterImportEntry {...props} text="已修改的单章草稿" />)
  open()
  expect(screen.getByLabelText('小说原文')).toHaveValue(text + '\n实验副本')
  expect(screen.getByLabelText('运行 ID')).toHaveValue(run)
  expect(screen.getByLabelText('访问令牌')).toHaveValue('')
  expect(screen.getByLabelText('按段落拆分长章')).toBeChecked()
  expect(fetcher).not.toHaveBeenCalled()
  expect(save).not.toHaveBeenCalled()
  expect(location.href).not.toContain(run)
  expect(location.href).not.toContain(token)
})

it('does not open a new DOCX experiment or open while the original input is busy', () => {
  vi.stubEnv('VITE_CHAPTER_EXPERIMENT', 'true')
  const { rerender } = render(<ChapterImportEntry {...props} isDocx />)
  expect(screen.getByRole('button', { name: '打开跨章工作区' })).toBeDisabled()
  expect(screen.getByText(/跨章入口暂不解析 DOCX/)).toBeInTheDocument()
  rerender(<ChapterImportEntry {...props} disabled />)
  expect(screen.getByRole('button', { name: '打开跨章工作区' })).toBeDisabled()
})

it('retains an ambiguous import id across close/reopen and credential re-entry without auto retry', async () => {
  vi.stubEnv('VITE_CHAPTER_EXPERIMENT', 'true')
  let rejectRequest!: (error: Error) => void
  const fetcher = vi.fn().mockImplementationOnce(() => new Promise((_, reject) => { rejectRequest = reject }))
    .mockRejectedValue(new Error('network unavailable'))
  vi.stubGlobal('fetch', fetcher)
  render(<ChapterImportEntry {...props} />); open()
  fireEvent.change(screen.getByLabelText('访问令牌'), { target: { value: token } })
  fireEvent.click(screen.getByRole('button', { name: '保存原文（不调用模型）' }))
  expect(screen.getByRole('button', { name: /关闭工作区/ })).toBeDisabled()
  expect(screen.getByLabelText('小说原文')).toBeDisabled()
  rejectRequest(new Error('network unavailable'))
  await screen.findByText('network unavailable')
  const body = JSON.parse(fetcher.mock.calls[0][1].body)
  close(); open()
  expect(fetcher).toHaveBeenCalledTimes(1)
  fireEvent.change(screen.getByLabelText('访问令牌'), { target: { value: token } })
  fireEvent.click(screen.getByRole('button', { name: '保存原文（不调用模型）' }))
  await screen.findByText('network unavailable')
  expect(fetcher).toHaveBeenCalledTimes(2)
  expect(JSON.parse(fetcher.mock.calls[1][1].body)).toEqual(body)
  fireEvent.change(screen.getByLabelText('小说原文'), { target: { value: text + '变更' } })
  fireEvent.click(screen.getByRole('button', { name: '保存原文（不调用模型）' }))
  await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(3))
  expect(JSON.parse(fetcher.mock.calls[2][1].body).request_id).not.toBe(body.request_id)
})

it('retains a saved source binding but clearing creates a fresh scoped run and clears the token', async () => {
  vi.stubEnv('VITE_CHAPTER_EXPERIMENT', 'true')
  const fetcher = vi.fn().mockImplementation(async (url: string) => ({ ok: true, json: async () => ({ revision: 1,
    snapshot: { project_id: 'book', run_id: decodeURIComponent(url.split('/').at(-2)!),
      source_sha256: 'a'.repeat(64), chapter_count: 1, accepted_chapters: 0, publication_allowed: false } }) }))
  vi.stubGlobal('fetch', fetcher)
  render(<ChapterImportEntry {...props} />); open()
  fireEvent.change(screen.getByLabelText('访问令牌'), { target: { value: token } })
  fireEvent.click(screen.getByRole('button', { name: '保存原文（不调用模型）' }))
  await screen.findByText(/原文已保存，识别到 1 章/)
  const run = (screen.getByLabelText('运行 ID') as HTMLInputElement).value
  close(); open()
  expect(screen.getByLabelText('原文 SHA256')).toHaveValue('a'.repeat(64))
  expect(screen.getByLabelText('运行 ID')).toHaveValue(run)
  expect(screen.getByLabelText('访问令牌')).toHaveValue('')
  fireEvent.click(screen.getByRole('button', { name: '清除连接信息' }))
  expect(screen.getByLabelText('项目 ID')).toHaveValue('book')
  expect(screen.getByLabelText('运行 ID')).not.toHaveValue(run)
  expect(screen.getByLabelText('原文 SHA256')).toHaveValue('')
  expect(screen.getByLabelText('小说原文')).toHaveValue('')
  expect(fetcher).toHaveBeenCalledTimes(1)
})

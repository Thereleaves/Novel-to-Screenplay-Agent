import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import ChapterExperiment from '../ChapterExperiment'
import { importChapterText, readChapterDiagnostic } from '@/services/chapterExperimentService'

const connection = { project: 'book', run: 'run:book', source: 'a'.repeat(64), token: 't'.repeat(32) }
const diagnostic = { project_id: 'book', run_id: 'run:book', source_sha256: connection.source,
  revision: 3, accepted_chapters: 2, checkpoint_status: 'COMPLETE_ANALYSIS',
  execution_state: 'IDLE', worker_liveness: 'UNKNOWN', automatic_retry_allowed: false, active_request: null }
afterEach(() => { cleanup(); vi.unstubAllGlobals() })
function fill() {
  for (const [label, value] of [['项目 ID', connection.project], ['运行 ID', connection.run],
    ['原文 SHA256', connection.source], ['访问令牌', connection.token]]) {
    fireEvent.change(screen.getByLabelText(label), { target: { value } })
  }
}

it('reads only on explicit request and never presents analysis as screenplay success', async () => {
  const fetcher = vi.fn().mockResolvedValue({ ok: true, json: async () => diagnostic })
  const save = vi.fn()
  vi.stubGlobal('localStorage', { setItem: save })
  vi.stubGlobal('sessionStorage', { setItem: save })
  vi.stubGlobal('fetch', fetcher)
  render(<ChapterExperiment />)
  expect(fetcher).not.toHaveBeenCalled()
  fill()
  fireEvent.click(screen.getByText('读取状态'))
  expect(await screen.findByText(/章节分析完成（不是剧本生成完成）/)).toBeInTheDocument()
  expect(fetcher).toHaveBeenCalledTimes(1)
  const [url, options] = fetcher.mock.calls[0]
  expect(url).toContain('/experimental/chapters/book/')
  expect(url).not.toContain(connection.token)
  expect(options.headers['X-Chapter-Token']).toBe(connection.token)
  expect(options.redirect).toBe('error')
  expect(save).not.toHaveBeenCalled()
  fireEvent.click(screen.getByText('清除连接信息'))
  expect(screen.getByLabelText('项目 ID')).toHaveValue('')
  expect(screen.getByLabelText('访问令牌')).toHaveValue('')
  expect(screen.queryByRole('region', { name: '实验诊断结果' })).not.toBeInTheDocument()
})

it('warns that a claim does not establish worker liveness', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ ...diagnostic,
    checkpoint_status: 'WAITING_REVIEW', execution_state: 'CLAIMED',
    active_request: { request_id: 'request:1', command_sha256: 'b'.repeat(64) } }) }))
  render(<ChapterExperiment />); fill(); fireEvent.click(screen.getByText('读取状态'))
  expect(await screen.findByText(/无法判断执行进程是否仍存活/)).toBeInTheDocument()
  expect(screen.getByText(/有待复核项时禁止接受/)).toBeInTheDocument()
})

it.each([401, 404, 409, 503])('does not retry HTTP %s or display server error bodies', async status => {
  const fetcher = vi.fn().mockResolvedValue({ ok: false, status, json: async () => ({ secret: 'private' }) })
  vi.stubGlobal('fetch', fetcher)
  render(<ChapterExperiment />); fill(); fireEvent.click(screen.getByText('读取状态'))
  expect(await screen.findByRole('alert')).not.toHaveTextContent('private')
  expect(fetcher).toHaveBeenCalledTimes(1)
})

it('rejects a different run and a publication-capable response', async () => {
  for (const change of [{ run_id: 'other' }, { automatic_retry_allowed: true }]) {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ ...diagnostic, ...change }) }))
    await expect(readChapterDiagnostic(connection)).rejects.toThrow('不符合契约')
  }
})

it('reads native projects through the bridge without sending an experimental token', async () => {
  const fetcher = vi.fn().mockResolvedValue({ ok: true, json: async () => diagnostic })
  vi.stubGlobal('fetch', fetcher)
  await readChapterDiagnostic({ ...connection, native: true })
  const [url, options] = fetcher.mock.calls[0]
  expect(url).toContain('/api/fulltext/book/')
  expect(options.headers).not.toHaveProperty('X-Chapter-Token')
})

it('rejects incomplete credentials or project binding without making a request', async () => {
  const fetcher = vi.fn(); vi.stubGlobal('fetch', fetcher)
  await expect(readChapterDiagnostic({ ...connection, project: '' })).rejects.toThrow('请填写')
  await expect(readChapterDiagnostic({ ...connection, token: '' })).rejects.toThrow('请填写')
  expect(fetcher).not.toHaveBeenCalled()
})

it('imports plain text explicitly and fills the source binding without model commands', async () => {
  const fetcher = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ revision: 1,
    snapshot: { project_id: connection.project, run_id: connection.run, source_sha256: connection.source,
      chapter_count: 2, accepted_chapters: 0, publication_allowed: false } }) })
  vi.stubGlobal('fetch', fetcher)
  render(<ChapterExperiment />); fill()
  fireEvent.change(screen.getByLabelText('原文 SHA256'), { target: { value: '' } })
  fireEvent.change(screen.getByLabelText('小说原文'), { target: { value: '第一章\n内容\n第二章\n内容' } })
  fireEvent.click(screen.getByText('保存原文（不调用模型）'))
  expect(await screen.findByRole('status')).toHaveTextContent('识别到 2 章；未分析、未调用模型')
  expect(screen.getByLabelText('原文 SHA256')).toHaveValue(connection.source)
  expect(fetcher).toHaveBeenCalledTimes(1)
  expect(fetcher.mock.calls[0][0]).toMatch(/\/source-text$/)
  expect(JSON.parse(fetcher.mock.calls[0][1].body).text).toContain('第二章')
})

it('keeps the same import request id when an ambiguous response is retried explicitly', async () => {
  const fetcher = vi.fn().mockRejectedValue(new Error('network error'))
  vi.stubGlobal('fetch', fetcher)
  render(<ChapterExperiment />); fill()
  fireEvent.change(screen.getByLabelText('小说原文'), { target: { value: '第一章\n内容' } })
  fireEvent.click(screen.getByText('保存原文（不调用模型）'))
  await screen.findByRole('alert')
  expect(fetcher).toHaveBeenCalledTimes(1)
  fireEvent.click(screen.getByText('保存原文（不调用模型）'))
  await screen.findByRole('alert')
  expect(fetcher).toHaveBeenCalledTimes(2)
  expect(JSON.parse(fetcher.mock.calls[0][1].body).request_id)
    .toBe(JSON.parse(fetcher.mock.calls[1][1].body).request_id)
})

it('rejects oversized text without sending a truncated version', async () => {
  const fetcher = vi.fn(); vi.stubGlobal('fetch', fetcher)
  await expect(importChapterText(connection, '文'.repeat(200001), 'import')).rejects.toThrow('20万')
  expect(fetcher).not.toHaveBeenCalled()
})

it('changing splitting policy uses a new import identity but does not automatically submit', async () => {
  const fetcher = vi.fn().mockRejectedValue(new Error('unknown response'))
  vi.stubGlobal('fetch', fetcher)
  render(<ChapterExperiment />); fill()
  fireEvent.change(screen.getByLabelText('小说原文'), { target: { value: '原文' } })
  fireEvent.click(screen.getByText('保存原文（不调用模型）'))
  await screen.findByRole('alert')
  const first = JSON.parse(fetcher.mock.calls[0][1].body)
  fireEvent.click(screen.getByLabelText('按段落拆分长章'))
  expect(fetcher).toHaveBeenCalledTimes(1)
  fireEvent.click(screen.getByText('保存原文（不调用模型）'))
  await screen.findByRole('alert')
  const second = JSON.parse(fetcher.mock.calls[1][1].body)
  expect(second.request_id).not.toBe(first.request_id)
  expect(second.split_long_chapters).toBe(true)
  expect(second.text).toBe(first.text)
})

/**
 * ImportPage behaviour tests — D frontend integration
 *
 * Covers the file-import contract (per the integration task):
 * 1. A valid .txt file is previewed client-side and uploaded as raw File.
 * 2. A valid .docx file is NOT decoded as plain text — it is uploaded
 *    as the raw File and validated by the backend.
 * 3. Pasted text is uploaded via the text field.
 * 4. When the backend rejects an upload (e.g. 409), the backend error is
 *    surfaced and NO analyze run is started.
 * 5. Any upload failure prevents run creation.
 */

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, fireEvent, waitFor, cleanup } from '@testing-library/react'
import '@testing-library/jest-dom'
import { message as antdMessage } from 'antd'
import ImportPage from '../ImportPage'

/* ─── mocks (hoisted — vi.mock factories are hoisted above imports) ─────── */

const mocks = vi.hoisted(() => ({
  uploadSource: vi.fn(),
  getDemoNovelText: vi.fn(),
  startRun: vi.fn(),
  loadProject: vi.fn(),
  navigate: vi.fn(),
  setSourceDocumentId: vi.fn(),
  projectId: 'proj_test_001',
}))

vi.mock('react-router-dom', () => ({
  useNavigate: () => mocks.navigate,
  useParams: () => ({ projectId: mocks.projectId }),
}))

vi.mock('@/services/runService', () => ({
  getDemoNovelText: mocks.getDemoNovelText,
  uploadSource: mocks.uploadSource,
}))

vi.mock('@/store/useStore', () => {
  const state = {
    currentProject: {
      id: 'proj_test_001',
      name: '测试项目',
      targetFormat: 'short_drama',
      status: 'draft',
      currentVersion: 1,
    },
    startRun: mocks.startRun,
    loadProject: mocks.loadProject,
    projectLoading: false,
    setSourceDocumentId: mocks.setSourceDocumentId,
  }
  // Page code uses both useStore() (hook) and useStore.getState() (imperative)
  const useStore = () => ({ ...state, currentProject: { ...state.currentProject, id: mocks.projectId } })
  useStore.getState = () => state
  return { useStore }
})

// antd renders in jsdom only with matchMedia polyfilled
// eslint-disable-next-line @typescript-eslint/no-explicit-any
;(window as any).matchMedia =
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (window as any).matchMedia ||
  ((query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: () => {},
    removeListener: () => {},
    addEventListener: () => {},
    removeEventListener: () => {},
    dispatchEvent: () => false,
  }))

/* ─── helpers ───────────────────────────────────────────────────────────── */

function fileInput(): HTMLInputElement {
  const input = document.querySelector('input[type="file"]')
  if (!input) throw new Error('file input not rendered')
  return input as HTMLInputElement
}

function uploadFile(file: File) {
  const input = fileInput()
  Object.defineProperty(input, 'files', { value: [file], configurable: true })
  fireEvent.change(input)
}

function clickAnalyze() {
  fireEvent.click(screen.getByRole('button', { name: /开始解析/ }))
}

/** Waits until the analyze button becomes enabled — signals that a TXT file
 * has been read into state (FileReader is async in jsdom). */
async function waitForAnalyzeEnabled() {
  await waitFor(
    () => {
      const btn = screen.getByRole('button', {
        name: /开始解析/,
      }) as HTMLButtonElement
      expect(btn.disabled).toBe(false)
    },
    { timeout: 10000, interval: 200 },
  )
}

function createFile(name: string, content: string | Uint8Array, type = ''): File {
  const data =
    typeof content === 'string' ? content : String.fromCharCode(...Array.from(content))
  return new File([data], name, { type })
}

/* ─── test suite ────────────────────────────────────────────────────────── */

describe('ImportPage: file import behaviour', () => {
  // Spy on antd message (rendered UI is hard to observe reliably in jsdom)
  const messageErrorSpy = vi.spyOn(antdMessage, 'error')

  beforeEach(() => {
    mocks.projectId = 'proj_test_001'
    vi.clearAllMocks()
    mocks.uploadSource.mockResolvedValue({ sourceId: 'src:proj_test_001:001', documentId: 'doc_1' })
    mocks.startRun.mockResolvedValue(undefined)
    cleanup()
  })
  afterEach(() => { vi.unstubAllEnvs(); vi.unstubAllGlobals() })

  it('opens a project-bound cross-chapter copy without uploading or starting the formal run', () => {
    vi.stubEnv('VITE_CHAPTER_EXPERIMENT', 'true')
    const fetcher = vi.fn(); vi.stubGlobal('fetch', fetcher)
    const { rerender } = render(<ImportPage />)
    const draft = '第一章\n苏晚说：“我记住了。”'
    fireEvent.change(screen.getByPlaceholderText('在此粘贴小说文本…'), { target: { value: draft } })
    fireEvent.click(screen.getByRole('button', { name: '打开跨章工作区' }))
    expect(screen.getByLabelText('小说原文')).toHaveValue(draft)
    expect(screen.getByLabelText('项目 ID')).toHaveValue('proj_test_001')
    fireEvent.change(screen.getByLabelText('访问令牌'), { target: { value: 'secret'.repeat(6) } })
    fireEvent.click(screen.getByRole('button', { name: /关闭工作区/ }))
    expect(screen.getByPlaceholderText('在此粘贴小说文本…')).toHaveValue(draft)
    expect(mocks.uploadSource).not.toHaveBeenCalled()
    expect(mocks.startRun).not.toHaveBeenCalled()
    expect(fetcher).not.toHaveBeenCalled()
    // React Router reuses the page on a parameter-only route switch.
    mocks.projectId = 'another-project'; rerender(<ImportPage />)
    expect(screen.getByPlaceholderText('在此粘贴小说文本…')).toHaveValue('')
    fireEvent.click(screen.getByRole('button', { name: '打开跨章工作区' }))
    expect(screen.getByLabelText('项目 ID')).toHaveValue('another-project')
    expect(screen.getByLabelText('小说原文')).toHaveValue('')
    expect(screen.getByLabelText('访问令牌')).toHaveValue('')
  })

  it('blocks entry while TXT is loading and ignores a canceled late file read', async () => {
    vi.stubEnv('VITE_CHAPTER_EXPERIMENT', 'true')
    const readers: { onload?: (event: { target: { result: string } }) => void; abort: ReturnType<typeof vi.fn> }[] = []
    class Reader {
      abort = vi.fn()
      readAsText = vi.fn()
      constructor() { readers.push(this) }
    }
    vi.stubGlobal('FileReader', Reader)
    render(<ImportPage />)
    fireEvent.change(screen.getByPlaceholderText('在此粘贴小说文本…'), { target: { value: '旧草稿' } })
    uploadFile(createFile('new.txt', '新文件'))
    await waitFor(() => expect(readers).toHaveLength(1))
    expect(screen.getByRole('button', { name: '打开跨章工作区' })).toBeDisabled()
    expect(screen.getByPlaceholderText('在此粘贴小说文本…')).toHaveValue('')
    fireEvent.change(screen.getByPlaceholderText('在此粘贴小说文本…'), { target: { value: '手动新草稿' } })
    expect(readers[0].abort).toHaveBeenCalled()
    readers[0].onload?.({ target: { result: '已取消文件的旧文本' } })
    fireEvent.click(screen.getByRole('button', { name: '打开跨章工作区' }))
    expect(screen.getByLabelText('小说原文')).toHaveValue('手动新草稿')
  })

  it('fills the frozen two-scene sample without upload or model dispatch', async () => {
    render(<ImportPage />)
    fireEvent.click(screen.getByRole('button', { name: '填入双场样例' }))
    const value = (screen.getByPlaceholderText('在此粘贴小说文本…') as HTMLTextAreaElement).value
    expect(value).toContain('白天，档案室里只有林澈和苏晚')
    expect(value).toContain('当晚，林澈和苏晚在庭院见面')
    expect(mocks.uploadSource).not.toHaveBeenCalled()
    expect(mocks.startRun).not.toHaveBeenCalled()
    expect(screen.queryByText('不足 3,000 汉字')).not.toBeInTheDocument()
    clickAnalyze()
    await waitFor(() => expect(mocks.uploadSource).toHaveBeenCalledTimes(1))
    expect(mocks.uploadSource.mock.calls[0][0]).toMatchObject({
      text: value, filename: 'archive_courtyard_20261103.txt',
    })
  })

  it('uploads a valid TXT as raw File after client-side preview', async () => {
    const novelText = '第一章\n' + '小说的正文内容。'.repeat(400)
    render(<ImportPage />)
    uploadFile(createFile('novel.txt', novelText, 'text/plain'))

    // TXT content is read for preview / character count (FileReader is async
    // in jsdom — the button becomes enabled only after text is in state)
    await waitForAnalyzeEnabled()

    clickAnalyze()

    await waitFor(() => {
      expect(mocks.uploadSource).toHaveBeenCalledTimes(1)
      const call = mocks.uploadSource.mock.calls[0][0] as { file?: File; text?: string }
      expect(call.file).toBeInstanceOf(File)
      expect(call.file?.name).toBe('novel.txt')
      expect(call.text).toBeUndefined()
    })
    await waitFor(() => {
      expect(mocks.startRun).toHaveBeenCalledTimes(1)
      expect(mocks.startRun).toHaveBeenCalledWith('proj_test_001')
      expect(mocks.setSourceDocumentId).toHaveBeenCalledWith('src:proj_test_001:001')
    })
  })

  it('uploads a valid DOCX as raw File WITHOUT decoding it as text', async () => {
    // A .docx file is a binary ZIP — decoding it as text would produce
    // garbage. The backend parses it; the frontend must pass it through.
    const docxBytes = new Uint8Array([0x50, 0x4b, 0x03, 0x04, 0x00, 0x00]) // "PK\x03\x04"
    render(<ImportPage />)
    uploadFile(
      createFile(
        'novel.docx',
        docxBytes,
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
      ),
    )

    // DOCX must not be decoded into the textarea
    const textarea = screen.getByPlaceholderText(/在此粘贴小说文本/)
    expect(textarea).toHaveValue('')

    clickAnalyze()

    await waitFor(() => {
      expect(mocks.uploadSource).toHaveBeenCalledTimes(1)
      const call = mocks.uploadSource.mock.calls[0][0] as { file?: File; text?: string }
      expect(call.file).toBeInstanceOf(File)
      expect(call.file?.name).toBe('novel.docx')
      // No text payload for DOCX — decoding is the backend's job
      expect(call.text).toBeUndefined()
    })
    await waitFor(() => {
      expect(mocks.startRun).toHaveBeenCalledTimes(1)
    })
  })

  it('uploads pasted text via the text field', async () => {
    const pasted = '这是粘贴的小说文本。'.repeat(100)
    render(<ImportPage />)

    const textarea = screen.getByPlaceholderText(/在此粘贴小说文本/)
    fireEvent.change(textarea, { target: { value: pasted } })

    clickAnalyze()

    await waitFor(() => {
      expect(mocks.uploadSource).toHaveBeenCalledTimes(1)
      const call = mocks.uploadSource.mock.calls[0][0] as { file?: File; text?: string }
      expect(call.text).toBe(pasted)
      expect(call.file).toBeUndefined()
    })
    await waitFor(() => {
      expect(mocks.startRun).toHaveBeenCalledTimes(1)
    })
  })

  it('surfaces backend rejection (409 already has source) and does NOT start a run', async () => {
    const backendError = new Error('项目已有源文档')
    ;(backendError as Error & { status?: number }).status = 409
    mocks.uploadSource.mockRejectedValue(backendError)

    render(<ImportPage />)
    uploadFile(
      createFile(
        'novel.docx',
        new Uint8Array([0x50, 0x4b]),
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
      ),
    )

    clickAnalyze()

    await waitFor(() => {
      expect(mocks.uploadSource).toHaveBeenCalledTimes(1)
    })
    // The backend error message is surfaced to the user
    await waitFor(() => {
      expect(messageErrorSpy).toHaveBeenCalledWith('项目已有源文档')
    })
    // Run must NOT be created after a failed upload
    expect(mocks.startRun).not.toHaveBeenCalled()
  })

  it('does NOT create a run when upload fails for any reason', async () => {
    mocks.uploadSource.mockRejectedValue(new Error('网络连接失败'))

    render(<ImportPage />)
    uploadFile(createFile('novel.txt', '测试文本'.repeat(200), 'text/plain'))

    // Wait until the FileReader has populated the preview — the analyze
    // button stays disabled until there is visible text content.
    await waitForAnalyzeEnabled()

    clickAnalyze()

    await waitFor(() => {
      expect(mocks.uploadSource).toHaveBeenCalledTimes(1)
    })
    expect(mocks.startRun).not.toHaveBeenCalled()
  })
})

import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import ReplayCandidate from '../ReplayCandidate'

vi.mock('@/components/ChapterCandidateView', () => ({ default: () => <div>VALIDATED_REPLAY</div> }))
const validate = vi.hoisted(() => vi.fn())
vi.mock('@/utils/chapterCandidate', () => ({ readCandidate: validate }))
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.clearAllMocks() })
const value = { replay_source: {}, source_spans: [{}], snapshot: { status: 'OFFLINE_REPLAY',
  project_id: 'p', run_id: 'r', source_sha256: 'a'.repeat(64), accepted_structure: { characters: [] } } }
function connect() {
  fireEvent.change(screen.getByLabelText('访问令牌'), { target: { value: 'test-token-'.repeat(4) } })
  fireEvent.click(screen.getByText('读取重放候选'))
}

it('explicit GET only; clears candidate and token without persisting or invoking commands', async () => {
  const fetcher = vi.fn().mockResolvedValue({ ok: true, json: async () => value })
  vi.stubGlobal('fetch', fetcher)
  render(<ReplayCandidate />)
  expect(fetcher).not.toHaveBeenCalled()
  connect(); await screen.findByText('VALIDATED_REPLAY')
  expect(validate).toHaveBeenCalledWith(value)
  expect(fetcher).toHaveBeenCalledTimes(1)
  expect(fetcher.mock.calls[0][0]).toBe('/experimental/chapters/replay-view')
  expect(fetcher.mock.calls[0][1]).toMatchObject({ credentials: 'omit', cache: 'no-store', redirect: 'error' })
  fireEvent.click(screen.getByText('清除连接信息'))
  expect(screen.queryByText('VALIDATED_REPLAY')).toBeNull()
  expect((screen.getByLabelText('访问令牌') as HTMLInputElement).value).toBe('')
})

it.each([401, 403, 500])('refuses HTTP %s without showing arbitrary server text or retrying', async status => {
  const fetcher = vi.fn().mockResolvedValue({ ok: false, status, json: async () => ({ detail: 'PRIVATE_CONTENT' }) })
  vi.stubGlobal('fetch', fetcher); render(<ReplayCandidate />); connect()
  expect((await screen.findByRole('alert')).textContent).not.toContain('PRIVATE_CONTENT')
  expect(fetcher).toHaveBeenCalledTimes(1)
  expect(screen.queryByText('VALIDATED_REPLAY')).toBeNull()
})

it('drops late responses after token change and requires replay provenance', async () => {
  let finish: (v: unknown) => void = () => {}
  const fetcher = vi.fn().mockImplementationOnce(() => new Promise(resolve => { finish = resolve }))
    .mockResolvedValue({ ok: true, json: async () => ({ ...value, replay_source: undefined }) })
  vi.stubGlobal('fetch', fetcher); render(<ReplayCandidate />); connect()
  fireEvent.change(screen.getByLabelText('访问令牌'), { target: { value: 'another-token-'.repeat(4) } })
  finish({ ok: true, json: async () => value })
  await waitFor(() => expect(screen.queryByText('VALIDATED_REPLAY')).toBeNull())
  fireEvent.click(screen.getByText('读取重放候选'))
  await screen.findByRole('alert')
  expect(screen.queryByText('VALIDATED_REPLAY')).toBeNull()
})

it('uses the separate generation endpoint and rejects a replay response', async () => {
  const generated = { ...value, replay_source: undefined, generation_source: {},
    snapshot: { ...value.snapshot, status: 'SAVED_GENERATION' } }
  const fetcher = vi.fn().mockResolvedValueOnce({ ok: true, json: async () => generated })
    .mockResolvedValueOnce({ ok: true, json: async () => value })
  vi.stubGlobal('fetch', fetcher)
  render(<ReplayCandidate kind="generation" />)
  expect(fetcher).not.toHaveBeenCalled()
  expect(screen.getByRole('heading').textContent).toContain('在线生成保存文件')
  fireEvent.change(screen.getByLabelText('访问令牌'), { target: { value: 'test-token-'.repeat(4) } })
  fireEvent.click(screen.getByText('读取生成候选'))
  await screen.findByText('VALIDATED_REPLAY') // Shared rendering component is mocked above.
  expect(fetcher.mock.calls[0][0]).toBe('/experimental/chapters/generation-view')
  expect(validate).toHaveBeenCalledWith(generated)
  fireEvent.click(screen.getByText('读取生成候选'))
  await screen.findByRole('alert')
  expect(screen.queryByText('VALIDATED_REPLAY')).toBeNull()
  expect(fetcher).toHaveBeenCalledTimes(2)
})

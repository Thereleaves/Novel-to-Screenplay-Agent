import { afterEach, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import '@testing-library/jest-dom'
import ChapterQualityView from '../ChapterQualityView'
import { readChapterQuality, type ChapterState } from '@/services/chapterExperimentService'
import { constraints, dimensions, validateChapterQuality, type ChapterQuality } from '@/utils/chapterQuality'

vi.mock('@/services/chapterExperimentService', () => ({ readChapterQuality: vi.fn() }))
const connection = { project: 'p', run: 'r', source: 'a'.repeat(64), token: 't'.repeat(32) }
function fixture() {
  const state: ChapterState = { revision: 5, snapshot: {
    project_id: 'p', run_id: 'r', source_sha256: connection.source, status: 'COMPLETE_ANALYSIS',
    error: null, candidate: null, chapter_count: 1, accepted_chapters: 1, publication_allowed: false,
    generation_outcome: 'READY_CANDIDATE', accepted_structure: { characters: [], dialogues: [] },
  }, generation_result: { outcome: 'READY_CANDIDATE', candidate: {
    source_artifact_id: 'source:p', target_format: 'short_drama',
    screenplay: { id: 'screenplay:p:r', project_id: 'p', scenes: [{ id: 's', source_scene_id: 'original:s', blocks: [
      { id: 'b', scene_id: 's', block_type: 'DIALOGUE', text: '先等等 <script>。', line_id: 'l', speaker_id: 'c', source_span_ids: ['span'] },
    ] }] }, rolebooks: [{ project_id: 'p', character_id: 'c', scenes: [{ core: { character_id: 'c', scene_id: 's',
      lines: [{ line_id: 'l', text: '先等等 <script>。' }] } }] }], validation: { passed: true, issues: [] },
  } } }
  const evidence = [{ line_id: 'l', quote: '先等等 <script>。' }]
  const data: ChapterQuality = { project_id: 'p', run_id: 'r', source_sha256: connection.source, revision: 5,
    candidate_sha256: 'b'.repeat(64), model_calls: 0, suggestions_actionable: false, automatic_publication_allowed: false,
    status: 'ASSESSED', unassessed_scene_ids: [], reports: [{ scene_id: 'original:s', run_id: 'r', artifact_id: 'screenplay:p:r',
      prompt_version: 'dialogue-quality-0.1.2', rubric_version: 'dialogue-quality-0.1', input_sha256: 'c'.repeat(64),
      rubric_sha256: 'd'.repeat(64), scope: 'MODEL_OPINION_NOT_SEMANTIC_CERTIFICATION', evaluation_scope: 'FULL_SCENE',
      requires_human_review: true, unsupported_score_dimensions: [], suggestions_actionable: false, automatic_publication_allowed: false,
      assessment: { dimensions: Object.fromEntries(Object.keys(dimensions).map(name => [name,
        { score: null, reason: '人物依据不足', suggestion: '建议文本', evidence }])),
      constraints: Object.fromEntries(constraints.map(name => [name, { result: 'UNCERTAIN', reason: '需对照原文', evidence }])) },
    }] }
  return { state, data }
}
afterEach(() => { cleanup(); vi.resetAllMocks(); vi.unstubAllGlobals() })

it('shows empty scenes separately and preserves bound agent reservations', async () => {
  const { state, data } = fixture()
  const screenplay = state.generation_result!.candidate!.screenplay as { scenes: { id: string; source_scene_id: string; blocks: unknown[] }[] }
  screenplay.scenes.push({ id: 'empty', source_scene_id: 'original:empty', blocks: [] })
  data.no_dialogue_scene_ids = ['original:empty']
  data.review_findings = [{ scene_id: 'original:s', input_sha256: data.reports[0].input_sha256, findings: [{
    report_sha256: 'e'.repeat(64), reviewer: 'A', reviewer_kind: 'AGENT', target_kind: 'dimension', target: 'naturalness',
    code: 'SCORE_BASIS_UNCLEAR', severity: 'REVIEW', report_quote: '人物依据不足', explanation: '复核异议 <script>不得改稿',
  }] }]
  const before = JSON.stringify(data)
  vi.mocked(readChapterQuality).mockResolvedValue(data)
  const { container } = render(<ChapterQualityView state={state} connection={connection} />)
  fireEvent.click(screen.getByText('读取已保存评分'))
  await screen.findByText('已读取所有场景评分，仍需人工复核')
  expect(screen.getByText(/不适用，不计为零分或满分/)).toHaveTextContent('original:empty')
  expect(screen.getByText(/Agent 工程复核（非真人签收）/)).toBeInTheDocument()
  expect(screen.getByText('复核异议 <script>不得改稿')).toBeInTheDocument()
  expect(container.querySelector('script')).toBeNull()
  expect(JSON.stringify(data)).toBe(before)
})

it.each(['wrong_input', 'wrong_scene', 'false_quote', 'wrong_target', 'duplicate', 'empty_disguised_as_scored'])('rejects invalid review or N/A binding: %s', change => {
  const { state, data } = fixture()
  data.review_findings = [{ scene_id: 'original:s', input_sha256: data.reports[0].input_sha256, findings: [{
    report_sha256: 'e'.repeat(64), reviewer: 'A', reviewer_kind: 'AGENT', target_kind: 'dimension', target: 'naturalness',
    code: 'SCORE_BASIS_UNCLEAR', severity: 'REVIEW', report_quote: '人物依据不足', explanation: '需要核对',
  }] }]
  const row = data.review_findings[0]
  if (change === 'wrong_input') row.input_sha256 = 'f'.repeat(64)
  if (change === 'wrong_scene') row.scene_id = 'foreign'
  if (change === 'false_quote') row.findings[0].report_quote = '不存在'
  if (change === 'wrong_target') row.findings[0].target = 'foreign'
  if (change === 'duplicate') row.findings.push(row.findings[0])
  if (change === 'empty_disguised_as_scored') data.no_dialogue_scene_ids = ['original:s']
  expect(() => validateChapterQuality(data, state, connection)).toThrow('未展示该报告')
})

it('only reads on click; constraints precede opinions, text is escaped, no apply action', async () => {
  const { state, data } = fixture()
  state.snapshot.accepted_structure.dialogues = [{ id: 'l', scene_id: 'original:s', speaker_id: 'c', text: '先等等 <script>。',
    speaker_type: 'CHARACTER', review_status: 'CONFIRMED' }]
  const before = JSON.stringify(state)
  vi.mocked(readChapterQuality).mockResolvedValue(data)
  const { container } = render(<ChapterQualityView state={state} connection={connection} />)
  expect(readChapterQuality).not.toHaveBeenCalled()
  fireEvent.click(screen.getByText('读取已保存评分'))
  await screen.findByText('已读取所有场景评分，仍需人工复核')
  expect(screen.getByText('硬约束检查').compareDocumentPosition(screen.getByText('分项评分与未审建议（无综合分）')) & 4).toBe(4)
  expect(container.querySelector('script')).toBeNull()
  expect(within(screen.getByRole('region', { name: '保存原稿字面对照' })).getByText(
    '逐字相同 1；文字变化 0；整场缺失 0；无法确定 0')).toBeInTheDocument()
  expect(screen.getAllByRole('button')).toHaveLength(1)
  expect(JSON.stringify(state)).toBe(before)
})

it.each(['dialogue-quality-0.1.2', 'dialogue-quality-0.1.3', 'dialogue-quality-0.2.0'])('displays %s honestly without rewriting or rescoring', async version => {
  const { state, data } = fixture()
  data.reports[0].prompt_version = version
  if (version === 'dialogue-quality-0.2.0') data.reports[0].rubric_version = 'dialogue-quality-0.2'
  data.reports[0].assessment.constraints['遵守用户确认的改编规则'].reason = '历史原始理由：未发生改写。'
  const before = JSON.stringify(data)
  vi.mocked(readChapterQuality).mockResolvedValue(data)
  render(<ChapterQualityView state={state} connection={connection} />)
  fireEvent.click(screen.getByText('读取已保存评分'))
  expect(await screen.findByText(new RegExp(`评分提示词版本：${version}`))).toHaveTextContent('引用校验不证明解释正确')
  expect(screen.getByText('历史原始理由：未发生改写。')).toBeInTheDocument()
  if (version === 'dialogue-quality-0.1.2') expect(screen.getByText(/历史报告：评分器操作限制/)).toBeInTheDocument()
  else expect(screen.queryByText(/历史报告：评分器操作限制/)).not.toBeInTheDocument()
  expect(readChapterQuality).toHaveBeenCalledTimes(1)
  expect(screen.getAllByRole('button')).toHaveLength(1)
  expect(JSON.stringify(data)).toBe(before)
})

it.each(['legacy_prompt_new_rubric', 'unknown_rubric', 'placeholder'])('rejects incompatible v0.2 report: %s', change => {
  const { state, data } = fixture()
  const report = data.reports[0]
  report.prompt_version = 'dialogue-quality-0.2.0'
  report.rubric_version = 'dialogue-quality-0.2'
  if (change === 'legacy_prompt_new_rubric') report.prompt_version = 'dialogue-quality-0.1.3'
  if (change === 'unknown_rubric') report.rubric_version = 'dialogue-quality-0.9'
  if (change === 'placeholder') report.assessment.dimensions.naturalness.reason = '无'
  expect(() => validateChapterQuality(data, state, connection)).toThrow('未展示该报告')
})

it('shows unassessed truthfully and never initiates scoring', async () => {
  const { state, data } = fixture()
  vi.mocked(readChapterQuality).mockResolvedValue({ ...data, reports: [], status: 'NOT_ASSESSED', unassessed_scene_ids: ['original:s'] })
  render(<ChapterQualityView state={state} connection={connection} />)
  fireEvent.click(screen.getByText('读取已保存评分'))
  expect(await screen.findByRole('status')).toHaveTextContent('未评分')
  expect(screen.queryByText('硬约束检查')).not.toBeInTheDocument()
  expect(screen.queryByRole('region', { name: '保存原稿字面对照' })).not.toBeInTheDocument()
  expect(readChapterQuality).toHaveBeenCalledTimes(1)
})

it.each(['revision', 'connection', 'unmount'])('ignores delayed responses after %s changes', async change => {
  const { state, data } = fixture()
  let resolve!: (value: unknown) => void
  vi.mocked(readChapterQuality).mockReturnValue(new Promise(done => { resolve = done }))
  const view = render(<ChapterQualityView state={state} connection={connection} />)
  fireEvent.click(screen.getByText('读取已保存评分'))
  const signal = vi.mocked(readChapterQuality).mock.calls[0][1]!
  if (change === 'unmount') view.unmount()
  else view.rerender(<ChapterQualityView state={change === 'revision' ? { ...state, revision: 6 } : state}
    connection={change === 'connection' ? { ...connection, token: 'x'.repeat(32) } : connection} />)
  expect(signal.aborted).toBe(true)
  await act(async () => { resolve(data) })
  expect(screen.queryByText('硬约束检查')).not.toBeInTheDocument()
  expect(screen.queryByRole('region', { name: '保存原稿字面对照' })).not.toBeInTheDocument()
})

it.each(['revision', 'owner', 'quote', 'duplicate', 'missing_scene', 'false_pass', 'dimension', 'score', 'version', 'publication'])('rejects malformed %s', change => {
  const { state, data } = fixture()
  if (change === 'revision') data.revision++
  if (change === 'owner') data.reports[0].run_id = 'foreign'
  if (change === 'quote') data.reports[0].assessment.dimensions.naturalness.evidence[0].quote = '虚构'
  if (change === 'duplicate') data.reports.push(data.reports[0])
  if (change === 'missing_scene') data.reports = []
  if (change === 'false_pass') data.reports[0].requires_human_review = false
  if (change === 'dimension') delete data.reports[0].assessment.dimensions.naturalness
  if (change === 'score') data.reports[0].assessment.dimensions.naturalness.score = 6
  if (change === 'version') data.reports[0].prompt_version = 'old'
  if (change === 'publication') Object.assign(data, { automatic_publication_allowed: true })
  expect(() => validateChapterQuality(data, state, connection)).toThrow('未展示该报告')
})

it('discards prior report on reload failure', async () => {
  const { state, data } = fixture()
  vi.mocked(readChapterQuality).mockResolvedValueOnce(data).mockRejectedValueOnce(new Error('读取失败'))
  render(<ChapterQualityView state={state} connection={connection} />)
  fireEvent.click(screen.getByText('读取已保存评分'))
  await screen.findByText('硬约束检查')
  fireEvent.click(screen.getByText('读取已保存评分'))
  await screen.findByRole('alert')
  expect(screen.queryByText('硬约束检查')).not.toBeInTheDocument()
  expect(screen.queryByRole('region', { name: '保存原稿字面对照' })).not.toBeInTheDocument()
})

it('uses authenticated read-only transport without retries or persistent credentials', async () => {
  const service = await vi.importActual<typeof import('@/services/chapterExperimentService')>('@/services/chapterExperimentService')
  const fetcher = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: 'NOT_ASSESSED' }) })
  vi.stubGlobal('fetch', fetcher)
  await service.readChapterQuality(connection)
  expect(fetcher).toHaveBeenCalledWith(`/experimental/chapters/p/r/quality?source_sha256=${connection.source}`,
    expect.objectContaining({ cache: 'no-store', credentials: 'omit', redirect: 'error',
      headers: { 'X-Chapter-Token': connection.token, 'Content-Type': 'application/json' } }))
  expect(fetcher.mock.calls[0][1].method).toBeUndefined() // fetch defaults to GET
  fetcher.mockResolvedValue({ ok: false, status: 422 })
  await expect(service.readChapterQuality(connection)).rejects.toThrow()
  expect(fetcher).toHaveBeenCalledTimes(2)
})

it('preserves partial coverage and never equates reports with all scenes', () => {
  const { state, data } = fixture()
  const screenplay = state.generation_result!.candidate!.screenplay as { scenes: { id: string; source_scene_id: string; blocks: unknown[] }[] }
  screenplay.scenes.push({ id: 's2', source_scene_id: 'original:s2', blocks: [
    { id: 'b2', scene_id: 's2', block_type: 'DIALOGUE', text: '另一句', line_id: 'l2', speaker_id: 'c', source_span_ids: ['span'] },
  ] })
  const books = state.generation_result!.candidate!.rolebooks as { scenes: { core: {
    character_id: string; scene_id: string; lines: { line_id: string; text: string }[]
  } }[] }[]
  books[0].scenes.push({ core: {
    character_id: 'c', scene_id: 's2', lines: [{ line_id: 'l2', text: '另一句' }],
  } })
  data.status = 'PARTIALLY_ASSESSED'; data.unassessed_scene_ids = ['original:s2']
  expect(validateChapterQuality(data, state, connection).status).toBe('PARTIALLY_ASSESSED')
  data.unassessed_scene_ids.push('original:s2')
  expect(() => validateChapterQuality(data, state, connection)).toThrow()
})

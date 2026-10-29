import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import fixture from '../../../tests/fixtures/runtime.json'
import { getReviewItems, acceptReviewDecision } from '../reviewService'
import { toRunResultsVM } from '@/adapters'
import { getRunResults, ApiError } from '@/api/client'
import { useStore } from '@/store/useStore'
import { generateExport } from '@/utils/exporter'
import type { RunResultsResponse, StructureSnapshotResponse } from '@/api/types'

const runId = fixture.structure.run_status.run_id
const lineId = fixture.structure.structure.dialogues[0].id
const reply = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })

describe('runtime integration: real client/service/store with C-validated fixtures', () => {
  beforeEach(() => {
    useStore.getState().stopRunPolling()
    useStore.setState(useStore.getInitialState())
  })
  afterEach(() => {
    useStore.getState().stopRunPolling()
    vi.unstubAllGlobals()
  })

  it('derives the review queue from canonical PENDING rows and current-scene cast', async () => {
    const fetch = vi.fn(async (url: string) => reply(url.endsWith('/structure')
      ? fixture.structure : fixture.spans))
    vi.stubGlobal('fetch', fetch)
    const queue = await getReviewItems('proj_demo', runId, 'doc')
    expect(queue.items.map((item) => item.dialogueLineId)).toEqual([lineId])
    expect(queue.items[0].candidateCharacters.map((item) => item.id)).toEqual([
      'char:proj_demo:0001', 'char:proj_demo:0002',
    ])
    expect(queue.items[0].sourceSpans[0].originalText).toBe('你来了。')
    expect(fetch.mock.calls.map(([url]) => url)).not.toContain(expect.stringContaining('/review/items'))
  })

  it('does not re-enqueue an approved low-confidence line', async () => {
    const snapshot = structuredClone(fixture.structure)
    snapshot.structure.dialogues[0].review_status = 'APPROVED'
    vi.stubGlobal('fetch', vi.fn(async () => reply(snapshot)))
    expect((await getReviewItems('proj_demo', runId)).pendingCount).toBe(0)
  })

  it('recovers source binding from the persisted snapshot after a reload', async () => {
    const snapshot = { ...fixture.structure, source_id: 'src:proj_demo:001' }
    const fetch = vi.fn(async (url: string) => reply(url.endsWith('/structure') ? snapshot : fixture.spans))
    vi.stubGlobal('fetch', fetch)
    await useStore.getState().loadStoryStructure(runId)
    expect(useStore.getState().currentSourceId).toBe('src:proj_demo:001')
    const queue = await getReviewItems('proj_demo', runId)
    expect(queue.items[0].sourceSpans[0].originalText).toBe('你来了。')
    expect(fetch.mock.calls.some(([url]) => url.endsWith('/sources/src%3Aproj_demo%3A001/spans'))).toBe(true)
  })

  it('posts canonical review identity independently from decision_id and allows null speaker', async () => {
    const fetch = vi.fn(async (_url: string, _init?: RequestInit) => reply(fixture.accept))
    vi.stubGlobal('fetch', fetch)
    await acceptReviewDecision({
      projectId: 'proj_demo', runId, reviewId: lineId, decisionId: 'request-independent-uuid',
      expectedStructureArtifactId: fixture.structure.artifact_id, expectedSpeakerId: null,
      action: 'REASSIGN_SPEAKER', toCharacterId: 'char:proj_demo:0002',
    })
    expect(fetch.mock.calls[0][0]).toBe(`/api/runs/${encodeURIComponent(runId)}/reviews/${encodeURIComponent(lineId)}/accept`)
    const body = JSON.parse((fetch.mock.calls[0] as unknown as [string, RequestInit])[1].body as string)
    expect(body.decision_id).toBe('request-independent-uuid')
    expect(body.expected_speaker_id).toBeNull()
  })

  it('keeps one decision key across a timeout and identical retry, then clears stale results', async () => {
    const snapshot = structuredClone(fixture.structure) as StructureSnapshotResponse
    const ids: string[] = []
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      if (url.endsWith('/accept')) {
        const body = JSON.parse(init!.body as string)
        ids.push(body.decision_id)
        if (ids.length === 1) throw new Error('network timeout')
        snapshot.structure.dialogues![0].review_status = 'APPROVED'
        snapshot.artifact_id = fixture.accept.structure_artifact_id
        snapshot.run_status = fixture.accept.run_status as StructureSnapshotResponse['run_status']
        return reply({ ...fixture.accept, decision_id: ids[0], replayed: true })
      }
      return reply(snapshot)
    }))
    useStore.setState({ currentRun: {
      runId, projectId: 'proj_demo', phase: 'REVIEW', status: 'WAITING_REVIEW',
      progress: 0.3, reviewRequired: true,
    } })
    const params = {
      projectId: 'proj_demo', runId, reviewId: lineId, expectedStructureArtifactId: fixture.structure.artifact_id,
      expectedSpeakerId: 'char:proj_demo:0002', action: 'CONFIRM' as const,
    }
    await expect(useStore.getState().submitReviewDecision(params)).rejects.toThrow('network timeout')
    const result = await useStore.getState().submitReviewDecision(params)
    expect(result.replayed).toBe(true)
    expect(ids).toHaveLength(2)
    expect(ids[0]).toBe(ids[1])
    expect(ids[0]).not.toBe(lineId)
    expect(useStore.getState().reviewItems?.pendingCount).toBe(0)
    expect(useStore.getState().currentRun?.status).toBe('PENDING')
    expect(useStore.getState().screenplay).toBeNull()
  })

  it('exposes structured backend error codes instead of marking 409 as unavailable', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => reply({ detail: {
      code: 'STALE_STRUCTURE_VERSION', message: 'reload structure',
    } }, 409)))
    await expect(getRunResults(runId)).rejects.toMatchObject({
      status: 409, errorCode: 'STALE_STRUCTURE_VERSION', isFeatureNotAvailable: false,
    })
  })

  it('supports lowercase real envelopes with null validation and zero-based rolebook order', () => {
    const results = toRunResultsVM(fixture.results as RunResultsResponse)
    expect(results.validationReport).toBeNull()
    expect(results.screenplay?.scenes[0].blocks[1].text).toBe('你来了。')
    expect(results.rolebooks[0].scene_entries[0].scene_number).toBe(1)
    expect(results.rolebooks[0].line_ids).toEqual([lineId])
  })

  it('rejects a rolebook in the screenplay envelope slot', () => {
    expect(() => toRunResultsVM({ ...fixture.results,
      screenplay: fixture.results.rolebooks[0],
    } as RunResultsResponse)).toThrow('Invalid screenplay artifact envelope')
  })

  it('clears project data and ignores an old in-flight results response', async () => {
    let finish!: (response: Response) => void
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>((resolve) => { finish = resolve })))
    useStore.getState().setCurrentProject({
      id: 'proj_demo', name: 'first', targetFormat: 'short_drama', status: 'draft', currentVersion: 1,
    })
    useStore.getState().setSourceDocumentId('doc')
    const pending = useStore.getState().loadRunResults(runId)
    useStore.getState().setCurrentProject({
      id: 'proj_other', name: 'second', targetFormat: 'short_drama', status: 'draft', currentVersion: 1,
    })
    finish(reply(fixture.results))
    await pending
    expect(useStore.getState().currentSourceId).toBeNull()
    expect(useStore.getState().currentRun).toBeNull()
    expect(useStore.getState().screenplay).toBeNull()
    expect(useStore.getState().screenplayLoading).toBe(false)
  })

  it('clears old artifacts after a failed results read', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => reply(fixture.results)))
    await useStore.getState().loadRunResults(runId)
    expect(useStore.getState().screenplay).not.toBeNull()
    vi.stubGlobal('fetch', vi.fn(async () => { throw new ApiError('cannot read', 500) }))
    await useStore.getState().loadRunResults(runId)
    expect(useStore.getState().screenplay).toBeNull()
    expect(useStore.getState().rolebooks).toEqual([])
    expect(useStore.getState().error).toBe('cannot read')
  })

  it.each(['markdown', 'docx', 'json'] as const)('does not export screenplay as a missing %s rolebook', (format) => {
    const results = toRunResultsVM(fixture.results as RunResultsResponse)
    expect(() => generateExport(format, 'rolebook', {
      screenplay: results.screenplay!, characters: [],
    })).toThrow('角色本尚未就绪')
  })

  it('ignores a results read started before successful review acceptance', async () => {
    let finish!: (response: Response) => void
    const snapshot = structuredClone(fixture.structure)
    snapshot.structure.dialogues[0].review_status = 'APPROVED'
    snapshot.run_status = fixture.accept.run_status
    snapshot.artifact_id = fixture.accept.structure_artifact_id
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      if (url.endsWith('/results')) return new Promise<Response>((resolve) => { finish = resolve })
      return reply(url.endsWith('/accept') ? fixture.accept : snapshot)
    }))
    const pending = useStore.getState().loadRunResults(runId)
    await useStore.getState().submitReviewDecision({ projectId: 'proj_demo', runId, reviewId: lineId,
      expectedStructureArtifactId: fixture.structure.artifact_id, expectedSpeakerId: 'char:proj_demo:0002', action: 'CONFIRM' })
    finish(reply({ ...fixture.results, run_status: fixture.structure.run_status }))
    await pending
    expect(useStore.getState().currentRun?.phase).toBe('ADAPT')
    expect(useStore.getState().currentRun?.status).toBe('PENDING')
    expect(useStore.getState().screenplay).toBeNull()
    expect(useStore.getState().screenplayLoading).toBe(false)
  })

  it.each(['start', 'load', 'resume'] as const)('discards an old %s run response after a project switch', async (action) => {
    let finish!: (response: Response) => void
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>((resolve) => { finish = resolve })))
    useStore.getState().setCurrentProject({
      id: 'proj_demo', name: 'first', targetFormat: 'short_drama', status: 'draft', currentVersion: 1,
    })
    useStore.getState().setCurrentRun({ runId, projectId: 'proj_demo', phase: 'ADAPT',
      status: 'PENDING', progress: 0.3, reviewRequired: false })
    const pending = action === 'start' ? useStore.getState().startRun('proj_demo')
      : action === 'load' ? useStore.getState().loadCurrentRun(runId)
        : useStore.getState().resumeCurrentRun()
    useStore.getState().setCurrentProject({
      id: 'proj_other', name: 'second', targetFormat: 'short_drama', status: 'draft', currentVersion: 1,
    })
    finish(reply(action === 'resume' ? fixture.resume : fixture.structure.run_status))
    await pending
    expect(useStore.getState().currentRun).toBeNull()
    expect(useStore.getState().runLoading).toBe(false)
    expect(useStore.getState().runPollingInterval).toBeNull()
    expect(useStore.getState().drawerOpen).toBe(false)
  })
})

/** Opt-in offline export acceptance. Synthetic COMPLETED context is not publication. */
import { expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { createHash } from 'node:crypto'
import JSZip from 'jszip'
import { toRunResultsVM, toStructureVM } from '@/adapters'
import type { CanonicalScreenplay, Rolebook, StoryStructure, ValidationReport } from '@/api/types'
import { generateNativeDocx } from '../docxExporter'
import { generateExport, withExportContext, type ExportContext } from '../exporter'

const reportPath = process.env.REAL_EXPORT_REPORT
const outputPath = process.env.REAL_EXPORT_OUTPUT
const digest = (bytes: Buffer) => createHash('sha256').update(bytes).digest('hex')

it.skipIf(!reportPath)('exports the frozen real candidate without changing canonical data or publishing', async () => {
  if (!outputPath || !path.isAbsolute(outputPath)) throw new Error('Explicit absolute output directory required')
  const root = path.resolve(process.cwd(), '../..')
  const report = JSON.parse(fs.readFileSync(reportPath!, 'utf8')) as {
    evidence_directory: string; frozen_sha256: Record<string, string>
  }
  const source = path.resolve(root, report.evidence_directory)
  const verify = () => {
    for (const [name, hash] of Object.entries(report.frozen_sha256)) {
      expect(digest(fs.readFileSync(path.join(source, name)))).toBe(hash)
    }
  }
  verify()
  const result = JSON.parse(fs.readFileSync(path.join(source, 'result.json'), 'utf8')) as {
    candidate: { screenplay: CanonicalScreenplay; rolebooks: Rolebook[]; validation: ValidationReport }
  }
  const inputs = JSON.parse(fs.readFileSync(path.join(source, 'inputs.json'), 'utf8')) as {
    structure: StoryStructure; state: { run_id: string }
  }
  const candidate = result.candidate
  const original = JSON.stringify(candidate)
  const envelope = (type: string, content: CanonicalScreenplay | Rolebook | ValidationReport, index = 0) => ({
    artifact_id: `offline-export-check:${type}:${index}`, type, version: 1, schema_version: '0.1', content,
  })
  expect(inputs.state.run_id).toBeTruthy()
  const run = { run_id: `offline-export-check:${inputs.state.run_id}`, project_id: candidate.screenplay.project_id,
    phase: 'VERIFY' as const, status: 'COMPLETED' as const, progress: 1, review_required: false,
    result_artifact_id: 'offline-export-check:screenplay:0' }
  const vm = toRunResultsVM({ run_status: run, screenplay: envelope('screenplay', candidate.screenplay),
    rolebooks: candidate.rolebooks.map((book, index) => envelope('rolebook', book, index)),
    validation: envelope('validation', candidate.validation) })
  const structure = toStructureVM({ artifact_id: 'offline-export-check:structure', version: 1,
    schema_version: '0.1', run_status: run, structure: inputs.structure })
  const screenplay = vm.screenplay!
  const context: ExportContext = { run: vm.runStatus!, validation: {
    ...vm.validationReport!, issues: [...vm.validationReport!.issues, { code: 'OFFLINE_EXPORT_ACCEPTANCE',
      severity: 'info', message: '离线验收样例：未发布；COMPLETED 仅为导出测试上下文，不代表正式运行完成。',
      scene_id: null, block_id: null, suggestion: null }],
  } }
  const canonicalTexts = (candidate.screenplay.scenes ?? []).flatMap((scene) => (scene.blocks ?? []).map((block) => block.text))
  expect(screenplay.scenes.flatMap((scene) => scene.blocks.map((block) => block.text))).toEqual(canonicalTexts)
  expect(screenplay.scenes).toHaveLength(5)
  expect(vm.rolebooks).toHaveLength(3)
  fs.mkdirSync(outputPath, { recursive: false, mode: 0o700 })
  const hashes: Record<string, string> = {}
  const save = (name: string, bytes: Buffer) => {
    fs.writeFileSync(path.join(outputPath, name), bytes, { flag: 'wx' })
    hashes[name] = digest(bytes)
  }
  const scopes = [{ name: 'screenplay', rolebook: undefined }, ...vm.rolebooks.map((book, index) => ({
    name: `rolebook-${index + 1}`, rolebook: { ...book,
      character_name: structure.characters.find((character) => character.id === book.character_id)!.name },
  }))]
  for (const { name, rolebook } of scopes) {
    const scope = rolebook ? 'rolebook' : 'screenplay'
    const data = { screenplay, characters: structure.characters, rolebook }
    const expected = rolebook ? rolebook.lines.map((line) => line.text) : canonicalTexts
    if (rolebook) {
      const canonicalBook = candidate.rolebooks.find((book) => book.character_id === rolebook.character_id)!
      expect(rolebook.lines.map((line) => [line.line_id, line.text])).toEqual(
        (canonicalBook.scenes ?? []).flatMap((scene) => (scene.core.lines ?? []).map((line) => [line.line_id, line.text])))
    }
    for (const format of ['json', 'markdown'] as const) {
      const exported = generateExport(format, scope, data, { includeMetadata: true, includeEvidence: true })
      const text = withExportContext(exported.content, format, context)
      if (format === 'json') {
        const parsed = JSON.parse(text)
        const actual = rolebook ? parsed.lines.map((line: { text: string }) => line.text)
          : parsed.scenes.flatMap((scene: { blocks: { text: string }[] }) => scene.blocks.map((block) => block.text))
        expect(actual).toEqual(expected)
      }
      expect(text).toContain(format === 'markdown' ? 'OFFLINE\\_EXPORT\\_ACCEPTANCE' : 'OFFLINE_EXPORT_ACCEPTANCE')
      save(`${name}.${format === 'markdown' ? 'md' : 'json'}`, Buffer.from(text))
    }
    const blob = await generateNativeDocx(scope, data, { includeMetadata: true, includeEvidence: true }, context)
    const buffer = await new Promise<ArrayBuffer>((resolve, reject) => {
      const reader = new FileReader()
      reader.onload = () => resolve(reader.result as ArrayBuffer)
      reader.onerror = () => reject(reader.error)
      reader.readAsArrayBuffer(blob)
    })
    const bytes = Buffer.from(buffer)
    const zip = await JSZip.loadAsync(bytes)
    expect(zip.file('[Content_Types].xml')).not.toBeNull()
    const xml = await zip.file('word/document.xml')!.async('string')
    const doc = new DOMParser().parseFromString(xml, 'application/xml')
    expect(doc.querySelector('parsererror')).toBeNull()
    const paragraphs = Array.from(doc.getElementsByTagName('w:p')).map((paragraph) =>
      Array.from(paragraph.getElementsByTagName('w:t')).map((text) => text.textContent).join(''))
    let cursor = -1
    for (const text of expected) {
      const next = paragraphs.findIndex((paragraph, index) => index > cursor && paragraph === text)
      expect(next, `Missing or reordered text in ${name}: ${text}`).toBeGreaterThan(cursor)
      cursor = next
    }
    const allText = paragraphs.join('\n')
    for (const issue of context.validation.issues) expect(allText).toContain(issue.message)
    expect(allText).toContain(context.run.runId)
    save(`${name}.docx`, bytes)
  }
  expect(JSON.stringify(candidate)).toBe(original)
  verify()
  save('receipt.json', Buffer.from(JSON.stringify({ status: 'OFFLINE_EXPORT_CONTENT_PASS', published: false,
    real_api_acceptance: false, windows_word_layout_verified: false, model_calls: 0,
    files_sha256: hashes, original_evidence_unchanged: true }, null, 2)))
})

// Real full candidate only; render through the shared application utility.
import { createServer } from 'vite'
import { readFile, writeFile, mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import { createHash } from 'node:crypto'
import assert from 'node:assert/strict'
import JSZip from 'jszip'
import { JSDOM } from 'jsdom'

const root = fileURLToPath(new URL('../../../', import.meta.url))
const base = resolve(root, 'data/real_acceptance/natural-10k-final-20261201/delivery')
const bytes = await readFile(resolve(base, 'reading-state.json'))
const state = JSON.parse(bytes)
const receipt = JSON.parse(await readFile(resolve(base, 'receipt.json'), 'utf8'))
assert.equal(receipt.kind, 'REAL_NATURAL_NOVEL_FULL_CANDIDATE')
assert.equal(receipt.revision, state.revision)
assert.equal(receipt.budget.accounted_cny <= 10, true)
assert.equal(receipt.published, false)
const out = resolve(base, 'word')
await mkdir(out, { mode: 0o700 })
const vite = await createServer({ server: { middlewareMode: true }, appType: 'custom' })
const sha = v => createHash('sha256').update(v).digest('hex')
const bundle = new JSZip()
const files = []
const w = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
try {
  const { readCandidate, candidateParagraphs } = await vite.ssrLoadModule('/src/utils/chapterCandidate.ts')
  const { candidateParagraphsDocx } = await vite.ssrLoadModule('/src/utils/chapterCandidateDocx.ts')
  const candidate = readCandidate(state)
  const names = new Map(state.snapshot.accepted_structure.characters.map(c => [c.id, c.canonical_name]))
  const documents = [{ name: '孤独者-全文剧本阅读稿', id: undefined }, ...candidate.rolebooks.map((b, index) => ({
    name: `角色稿-${index + 1}-${names.get(b.character_id).replace(/[\\/:*?"<>|]/gu, '_')}`, id: b.character_id }))]
  for (const document of documents) {
    const paragraphs = candidateParagraphs(state, document.id)
    const data = Buffer.from(await (await candidateParagraphsDocx(paragraphs)).arrayBuffer())
    const zip = await JSZip.loadAsync(data, { checkCRC32: true })
    const dom = new JSDOM(await zip.file('word/document.xml').async('string'), { contentType: 'application/xml' })
    const nodes = [...dom.window.document.getElementsByTagNameNS(w, 'p')]
    assert.equal(nodes.length, paragraphs.length)
    for (const [index, p] of nodes.entries()) {
      const item = paragraphs[index]
      assert.equal([...p.getElementsByTagNameNS(w, 't')].map(n => n.textContent).join(''), item.text + (item.kind === 'speaker' ? '：' : ''))
      const attr = (tag, field) => p.getElementsByTagNameNS(w, tag)[0]?.getAttributeNS(w, field)
      const font = item.kind === 'speaker' || item.heading || item.kind === 'scene' ? '黑体' : ['narrative', 'cue'].includes(item.kind) ? '楷体' : '宋体'
      assert.equal(attr('rFonts', 'eastAsia'), font)
      if (item.kind === 'speaker') {
        assert.equal(paragraphs[index + 1].kind, 'dialogue')
        assert.equal(p.getElementsByTagNameNS(w, 'keepNext').length, 1)
      }
      if (item.kind === 'dialogue') assert.equal(attr('spacing', 'after'), '360')
      if (item.appendix) assert.equal(p.getElementsByTagNameNS(w, 'pageBreakBefore').length, 1)
    }
    dom.window.close()
    const name = `${document.name}.docx`
    await writeFile(resolve(out, name), data, { flag: 'wx', mode: 0o600 })
    bundle.file(name, data)
    files.push({ name, sha256: sha(data), paragraphs: paragraphs.length })
    if (!document.id) {
      const plain = paragraphs.map(p => p.text + (p.kind === 'speaker' ? '：' : '')).join('\n\n')
      await writeFile(resolve(base, '全文阅读稿.txt'), plain, { flag: 'wx', mode: 0o600 })
      bundle.file('全文阅读稿.txt', plain)
    }
  }
  const verified = { ...receipt, files, state_sha256: sha(bytes), ooxml_text_and_style: 'PASS' }
  await writeFile(resolve(out, 'receipt.json'), JSON.stringify(verified, null, 2), { flag: 'wx', mode: 0o600 })
  bundle.file('验收记录.json', JSON.stringify(verified, null, 2))
  await writeFile(resolve(base, '孤独者-万字全文剧本验收包.zip'), await bundle.generateAsync({ type: 'nodebuffer', compression: 'DEFLATE' }), { flag: 'wx', mode: 0o600 })
  console.log(JSON.stringify(verified))
} finally { await vite.close() }

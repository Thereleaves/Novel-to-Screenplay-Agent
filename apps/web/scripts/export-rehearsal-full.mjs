// Formatting-only export of the explicit detached rehearsal draft.
import { createServer } from 'vite'
import { readFile, writeFile, mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import assert from 'node:assert/strict'
import process from 'node:process'
import { Buffer } from 'node:buffer'
import JSZip from 'jszip'
import { JSDOM } from 'jsdom'

const root = fileURLToPath(new URL('../../../', import.meta.url))
// Optional independent draft directory; default historical target is unchanged.
const base = process.argv[2] ? resolve(process.argv[2])
  : resolve(root, 'data/real_acceptance/natural-10k-final-20261201/rehearsal-full-draft-20261203')
const documents = JSON.parse(await readFile(resolve(base, 'documents.json'), 'utf8'))
assert.ok(Array.isArray(documents) && documents.length > 0)
assert.equal(new Set(documents.map(d => d.name)).size, documents.length)
for (const document of documents) {
  assert.ok(typeof document.name === 'string' && document.name.trim()
    // eslint-disable-next-line no-control-regex
    && !/[\\/\u0000-\u001f]/u.test(document.name) && !['.', '..'].includes(document.name))
  assert.ok(Array.isArray(document.paragraphs) && document.paragraphs.length > 0)
}
const out = resolve(base, 'word')
await mkdir(out) // Deliberately refuse to overwrite an earlier rendering.
const server = await createServer({ server: { middlewareMode: true }, appType: 'custom' })
const checks = []
try {
  const { candidateParagraphsDocx } = await server.ssrLoadModule('/src/utils/chapterCandidateDocx.ts')
  for (const document of documents) {
    const bytes = Buffer.from(await (await candidateParagraphsDocx(document.paragraphs)).arrayBuffer())
    const zip = await JSZip.loadAsync(bytes)
    const xml = new JSDOM(await zip.file('word/document.xml').async('string'), { contentType: 'text/xml' })
    const ns = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    const paras = [...xml.window.document.getElementsByTagNameNS(ns, 'p')]
    assert.deepEqual(paras.map(p => [...p.getElementsByTagNameNS(ns, 't')].map(t => t.textContent).join('')),
      document.paragraphs.map(p => p.text + (p.kind === 'speaker' ? '：' : '')))
    document.paragraphs.forEach((p, i) => {
      if (p.kind === 'speaker') {
        assert.equal(document.paragraphs[i + 1]?.kind, 'dialogue')
        assert.equal(paras[i].getElementsByTagNameNS(ns, 'keepNext').length, 1)
      }
      if (p.kind === 'dialogue') {
        assert.equal(paras[i].getElementsByTagNameNS(ns, 'spacing')[0].getAttributeNS(ns, 'after'), '360')
      }
    })
    await writeFile(resolve(out, document.name + '.docx'), bytes, { flag: 'wx' })
    checks.push({ name: document.name, paragraph_count: paras.length, xml_text_and_speaker_pairing: 'PASS' })
  }
  await writeFile(resolve(base, 'word-checks.json'), JSON.stringify({ checks,
    windows_word_verified: false, note: 'OOXML检查，不是实际分页或舞台排演验收。' }, null, 2), { flag: 'wx' })
  console.log(JSON.stringify(checks))
} finally {
  await server.close()
}

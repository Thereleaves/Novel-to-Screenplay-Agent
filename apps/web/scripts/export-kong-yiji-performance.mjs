// Fixed, offline source-reviewed composite. Never construct a fake ChapterState.
// Rebuild/validate with Python before and after export; no Provider or network calls.
import { createServer } from 'vite'
import { readFile, writeFile, mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { resolve, basename } from 'node:path'
import { createHash } from 'node:crypto'
import { execFileSync } from 'node:child_process'
import assert from 'node:assert/strict'
import JSZip from 'jszip'
import { JSDOM } from 'jsdom'

const root = fileURLToPath(new URL('../../../', import.meta.url))
const base = resolve(root, 'data/real_acceptance/kong-yiji-full-performance-20261129')
const out = resolve(base, 'word-v1')
const sha = data => createHash('sha256').update(data).digest('hex')
if (!process.env.PYTHON) throw new Error('Explicit project PYTHON required')
const verify = () => {
  const result = JSON.parse(execFileSync(process.env.PYTHON,
    ['-m', 'scripts.prepare_kong_yiji_performance', '--verify-saved'], { cwd: root, encoding: 'utf8' }))
  assert.equal(result.status, 'SAVED_READBACK_PASS'); assert.equal(result.model_calls, 0)
}
verify()
const packetBytes = await readFile(resolve(base, 'performance-package.json'))
const packet = JSON.parse(packetBytes)
const prep = JSON.parse(await readFile(resolve(base, 'preparation-receipt.json'), 'utf8'))
assert.equal(sha(packetBytes), prep.package_sha256)
assert.equal(packet.kind, 'OFFLINE_SEVEN_SCENE_PERFORMANCE_PACKAGE')
assert.equal(packet.documents.length, 5)
assert.equal(packet.human_signoff, false)
assert.equal(packet.chapter_session_written, false)
assert.equal(packet.model_calls, 0)
const originals = Object.entries(prep.original_evidence_sha256)
const checkOriginals = async () => {
  for (const [name, digest] of originals) {
    assert.equal(sha(await readFile(resolve(root, name))), digest)
  }
}
await checkOriginals()
await mkdir(out, { mode: 0o700 }) // exclusive output; old Word/signoff never overwritten
const vite = await createServer({ server: { middlewareMode: true }, appType: 'custom' })
const w = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
const checks = []
const fileRows = []
const bundle = new JSZip()
try {
  const { candidateParagraphsDocx } = await vite.ssrLoadModule('/src/utils/chapterCandidateDocx.ts')
  for (const document of packet.documents) {
    assert.equal(basename(document.name), document.name)
    assert.match(document.name, /\.docx$/u)
    const bytes = Buffer.from(await (await candidateParagraphsDocx(document.paragraphs)).arrayBuffer())
    const zip = await JSZip.loadAsync(bytes, { checkCRC32: true })
    const xml = await zip.file('word/document.xml').async('string')
    const dom = new JSDOM(xml, { contentType: 'application/xml' })
    try {
      const nodes = [...dom.window.document.getElementsByTagNameNS(w, 'p')]
      assert.equal(nodes.length, document.paragraphs.length)
      const attr = (p, tag, name) => p.getElementsByTagNameNS(w, tag)[0]?.getAttributeNS(w, name)
      for (const [index, item] of document.paragraphs.entries()) {
        const p = nodes[index]
        const text = [...p.getElementsByTagNameNS(w, 't')].map(t => t.textContent).join('')
        assert.equal(text, item.kind === 'speaker' ? `${item.text}：` : item.text)
        const font = item.kind === 'speaker' || item.heading || item.kind === 'scene'
          ? '黑体' : ['narrative', 'cue'].includes(item.kind) ? '楷体' : '宋体'
        assert.equal(attr(p, 'rFonts', 'eastAsia'), font)
        if (item.kind === 'speaker') {
          assert.equal(document.paragraphs[index + 1]?.kind, 'dialogue')
          assert.equal(document.paragraphs[index + 1]?.source_block_id, item.source_block_id)
          assert.equal(p.getElementsByTagNameNS(w, 'keepNext').length, 1)
          assert.notEqual(attr(p, 'keepNext', 'val'), 'false')
          assert.equal(attr(p, 'spacing', 'after'), '0')
        }
        if (item.kind === 'dialogue') {
          assert.equal(attr(p, 'spacing', 'after'), '360')
          assert.equal(attr(p, 'keepNext', 'val'), 'false')
          assert.equal(p.getElementsByTagNameNS(w, 'keepLines').length, 1)
        }
        if (item.appendix) assert.equal(p.getElementsByTagNameNS(w, 'pageBreakBefore').length, 1)
      }
    } finally { dom.window.close() }
    await writeFile(resolve(out, document.name), bytes, { flag: 'wx', mode: 0o600 })
    bundle.file(document.name, bytes)
    fileRows.push({ name: document.name, sha256: sha(bytes), scenes: document.scene_numbers,
      own_lines: document.own_line_ids.length, paragraphs: document.paragraphs.length })
    checks.push({ file: document.name, ooxml_text: 'PASS', fonts: 'PASS', speaker_colon: 'PASS',
      keep_next_speaker: 'PASS', dialogue_gap: 'PASS', appendix_new_page: 'PASS' })
  }
  const guide = [
    '《孔乙己》全文表演稿：验收说明', '',
    '1. 先打开“孔乙己·全文表演稿.docx”，正文有七个叙事单元，其中首场是非口播背景，末场包含跨年。',
    '2. 四份角色稿分别为孔乙己、小伙计、掌柜、短衣主顾。小伙计第六场无台词，但保留了动作和对手台词。',
    '3. 黑体人物名后有冒号；宋体是人物台词；楷体是动作/说明；台词后留间距。',
    '4. 请在最终展示的Windows电脑用Microsoft Word检查：人物名不单独留在页末、台词后有间隔、中文字体正常、无文字截断。',
    '5. 内容重点：内心话不口播；分豆是多次往事；年关/第二年端午不能混为同一天；末尾“大约”不等于确认死亡。',
    '6. “对手台词”不是本角色台词。非口播说明不要求演员说出，也未指定画外音。',
    '7. 本轮已检查保存读回和Word XML文字/样式规则，但没有代替Windows Word实际分页检查，也没有替你完成最终内容签收。',
    '8. performance-package.json保留未改的阅读候选、逐场生成来源、51条明确改编决定及原文引证。原文件不被覆盖，本轮模型调用为0。',
    '9. 此包是独立离线验收材料，不是已发布的数据库运行，不把文件重新导入当作生产发布。',
  ].join('\r\n')
  await writeFile(resolve(out, '验收说明.txt'), guide, { flag: 'wx', mode: 0o600 })
  bundle.file('验收说明.txt', guide)
  bundle.file('performance-package.json', packetBytes)
  const receipt = { status: 'OOXML_CONTENT_AND_STYLE_PASS', package_sha256: sha(packetBytes),
    renderer_sha256: sha(await readFile(resolve(root, 'apps/web/src/utils/chapterCandidateDocx.ts'))),
    files: fileRows, checks, model_calls: 0, new_accounted_cny: 0, human_signoff: false,
    windows_word_acceptance: false, published: false,
    note: 'OOXML constraints are not proof of actual Microsoft Word pagination or installed fonts.' }
  verify()
  await checkOriginals()
  assert.equal(sha(await readFile(resolve(base, 'performance-package.json'))), sha(packetBytes))
  const receiptBytes = JSON.stringify(receipt, null, 2)
  await writeFile(resolve(out, 'receipt.json'), receiptBytes, { flag: 'wx', mode: 0o600 })
  bundle.file('receipt.json', receiptBytes)
  const archive = await bundle.generateAsync({ type: 'nodebuffer', compression: 'DEFLATE' })
  await writeFile(resolve(base, '孔乙己-全文表演验收材料-v1.zip'), archive, { flag: 'wx', mode: 0o600 })
  console.log(JSON.stringify({ status: receipt.status, directory: out, files: fileRows,
    archive_sha256: sha(archive), windows_word_acceptance: false, model_calls: 0 }))
} finally { await vite.close() }

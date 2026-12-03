// Detached, source-bound editorial edition; no model calls or database publication.
import { createServer } from 'vite'
import { readFile, writeFile, mkdir, readdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import { createHash } from 'node:crypto'
import assert from 'node:assert/strict'
import JSZip from 'jszip'
import { JSDOM } from 'jsdom'

const root = fileURLToPath(new URL('../../../', import.meta.url))
const version = process.argv.includes('--v3') ? 'v3' : process.argv.includes('--v2') ? 'v2' : 'v1'
const v2 = version !== 'v1'
const base = resolve(root, `data/real_acceptance/natural-10k-final-20261201/final-performance${v2 ? `-${version}` : ''}`)
const stateBytes = await readFile(resolve(base, 'performance-state.json'))
const receiptBytes = await readFile(resolve(base, 'review-receipt.json'))
const state = JSON.parse(stateBytes), receipt = JSON.parse(receiptBytes)
assert.equal(receipt.kind, 'AGENT_REVIEWED_NATURAL_10K_PERFORMANCE')
assert.equal(receipt.dialogue_text_speaker_order, 'PASS')
assert.equal(receipt.revision, state.revision)
assert.equal(receipt.budget.accounted_cny <= 10, true)
assert.equal(receipt.human_signoff, false)
const out = resolve(base, 'word')
await mkdir(out, { mode: 0o700, recursive: true })
assert.deepEqual(await readdir(out), [], 'Refuse to overwrite a previous export')
const vite = await createServer({ server: { middlewareMode: true }, appType: 'custom' })
const sha = v => createHash('sha256').update(v).digest('hex')
const bundle = new JSZip(), files = [], rendered = []
const w = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
const escape = value => value.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;')
let guide = `《孤独者》万字全文表演稿 v1 · 2026-12-01

先读“孤独者-万字全文表演稿-v1.docx”，或双击同名 HTML，无需联网或 SSH。
另有5份角色稿，包含本角色台词、上一句对手台词及动作上下文。
角色稿只收录该角色有台词的单元；无台词人物的动作请查全文，不等于完整导演调度本。

这次覆盖冻结输入的全文：11893个非空白字符（其中10237个汉字）、152段、7个分析单元。
29个编号是顺序叙事单元，包含背景、回忆、书信等，不是29个独立物理舞台场景。
76条人物对白原文保留；7条非口播来源不让演员新增说出。书信/心理/传闻只供排练理解。
申飞即原文叙述者“我”；正文角色名冒号、黑体/宋体/楷体分别区分角色、台词、说明。
已设置人物名跟随台词、段内分页保护和台词后间隔；超长台词仍可能合理跨页。

这是AGENT逐块复核后的独立表演副本，不是模型一次请求直接产物，不是用户最终签收。
原候选“叙述者的祖母”归属错误已在本版纠正为连殳的祖母，原响应不覆盖。
冻结输入第19段疑有衔接缺文，正文明确标记、不补造。原小说章节数字不作为动作。
自动校验有范围限制，原始WARNING/INFO保留在“完整追溯.json”和原报告；通过不代表完整语义保证。
账本累计保守记账7.308718元，低于10元；不是供应商账单核验。

请在最终展示电脑用Microsoft Word打开全文及角色稿，抽查人物与下一句、长台词跨页、字体和空行。
服务器已核对文字及OOXML样式，但不能替代Windows Word实际分页验收。
完整追溯JSON含冻结原文、未改的原候选、全部来源绑定编辑决定，仅用于追溯，不含密钥。
不要把原候选/润色草案当作本版已校对表演稿。未发布数据库、未提交推送代码。
`
if (v2) guide = guide.replaceAll('v1', version).replaceAll('2026-12-01', '2026-12-02')
  .replace('冻结输入第19段疑有衔接缺文，正文明确标记、不补造。', '第19段争议衔接按冻结输入原文引用保留，不断言缺文、不补造。')
  + '\n解压后运行 python verify_bundle.py 可离线复算哈希和最终稿映射报告。该检查证明包内一致性，不证明来源真实性或完整语义保真。\n'

try {
  const { readCandidate } = await vite.ssrLoadModule('/src/utils/chapterCandidate.ts')
  const { performanceParagraphs } = await vite.ssrLoadModule('/src/utils/chapterPerformance.ts')
  const { candidateParagraphsDocx } = await vite.ssrLoadModule('/src/utils/chapterCandidateDocx.ts')
  const candidate = readCandidate(state)
  const names = new Map(state.snapshot.accepted_structure.characters.map(c => [c.id, c.canonical_name === '我' ? '申飞' : c.canonical_name]))
  const documents = [{ name: '孤独者-万字全文表演稿-v1', id: undefined }, ...candidate.rolebooks.map((b, index) => ({
    name: `角色稿-${index + 1}-${names.get(b.character_id).replace(/[\\/:*?"<>|]/gu, '_')}-v1`, id: b.character_id }))]
  if (v2) for (const doc of documents) doc.name = doc.name.replace(/v1$/u, version)
  for (const document of documents) {
    const full = performanceParagraphs(state, document.id)
    const start = full.findIndex(p => p.appendix)
    assert.ok(start > 0)
    // Full evidence lives in the same bundle, not hundreds of repeated source paragraphs in actor Word.
    const paragraphs = full.slice(0, start).map(p => ({ ...p, text: p.heading === 'section'
      ? p.text.replace(/^第 (\d+) 场$/u, '叙事单元 $1') : p.text }))
    if (v2) {
      for (const edit of state.delivery_heading_reviews) {
        const block = candidate.screenplay.scenes.flatMap(s => s.blocks).find(b => b.id === edit.block_id)
        assert.equal(block?.text, edit.before)
        assert.equal(block?.block_type, 'SCENE_HEADING')
        assert.equal(candidate.screenplay.scenes.flatMap(s => s.blocks).filter(b => b.block_type === 'SCENE_HEADING' && b.text === edit.before).length, 1)
        for (const p of paragraphs) if (p.kind === 'scene' && p.text === edit.before) p.text = edit.text
      }
    }
    paragraphs[0].text = document.id ? `${names.get(document.id)} · 角色表演稿 v1` : '孤独者 · 万字全文表演稿 v1'
    paragraphs[1].text = 'AGENT复核版，待使用者签收。独立改编副本；对白不改，非口播说明不作为演员台词。'
    paragraphs.splice(2, 0, { text: '29个顺序叙事单元包含背景、回忆与书信，不代表29个物理舞台场景。' })
    if (document.id) paragraphs.splice(3, 0, { text: '本稿收录该角色有台词的单元及接话上下文；无台词行动与其他人物请参见全文。' })
    const expected = candidate.screenplay.scenes.flatMap(s => s.blocks.filter(b => b.block_type === 'DIALOGUE' && (!document.id || b.speaker_id === document.id)).map(b => b.text))
    assert.deepEqual(paragraphs.filter(p => p.kind === 'dialogue').map(p => p.text), expected)
    if (version === 'v3') {
      const dialogueBlocks = candidate.screenplay.scenes.flatMap(s => s.blocks)
        .filter(b => b.block_type === 'DIALOGUE' && (!document.id || b.speaker_id === document.id))
      const cues = new Map(state.delivery_dialogue_cues.map(c => [c.block_id, c]))
      let ordinal = 0
      for (let i = 0; i < paragraphs.length; i++) {
        if (paragraphs[i].kind !== 'dialogue') continue
        const block = dialogueBlocks[ordinal++], cue = cues.get(block.id)
        if (!cue) continue
        assert.equal(block.text, cue.before)
        assert.equal(paragraphs[i - 1].kind, 'speaker')
        paragraphs.splice(i - 1, 0, { text: cue.text, kind: 'cue', delivery_cue_block_id: block.id })
        i++
      }
    }
    paragraphs.push({ text: '附录：版本与来源说明', heading: 'section', appendix: true },
      { text: '原作：鲁迅《孤独者》。本版依据冻结项目输入，非权威底本校订；第19段衔接疑有缺文，正文已明示。' },
      { text: '逐块编辑仅改独立表演层，原候选不覆盖；人物对白76条不改，7条回忆/内心/转述来源不新增现场口播。' },
      { text: '自动校验不能保证完整语义或表演质量，来源顺序检查仅覆盖可定位锚点。完整原始报告和编辑依据见包内“完整追溯.json”。' },
      { text: '服务器已验证文字、字体与分页属性；尚未完成本版Windows Word实机分页和用户最终内容签收。' },
      { text: `版本：2026-12-01 v1；源文SHA256：${state.snapshot.source_sha256}` })
    if (v2) {
      paragraphs[0].text = paragraphs[0].text.replace(/v1$/u, version)
      for (const p of paragraphs.slice(paragraphs.findIndex(p => p.appendix))) {
        p.text = p.text.replace('第19段衔接疑有缺文，正文已明示。', '第19段衔接未据权威底本校勘；争议片段按冻结输入逐字引用，不认定缺文。')
          .replace('2026-12-01 v1', `2026-12-02 ${version}`)
      }
      rendered.push({ name: `${document.name}.docx`, character_id: document.id ?? null, paragraphs })
    }
    const data = Buffer.from(await (await candidateParagraphsDocx(paragraphs)).arrayBuffer())
    const zip = await JSZip.loadAsync(data, { checkCRC32: true })
    const dom = new JSDOM(await zip.file('word/document.xml').async('string'), { contentType: 'application/xml' })
    const nodes = [...dom.window.document.getElementsByTagNameNS(w, 'p')]
    assert.equal(nodes.length, paragraphs.length)
    for (const [index, p] of nodes.entries()) {
      const item = paragraphs[index]
      const actualText = [...p.getElementsByTagNameNS(w, '*')].filter(n => ['t', 'br'].includes(n.localName))
        .map(n => n.localName === 'br' ? '\n' : n.textContent).join('')
      assert.equal(actualText, item.text + (item.kind === 'speaker' ? '：' : ''))
      const attr = (tag, field) => p.getElementsByTagNameNS(w, tag)[0]?.getAttributeNS(w, field)
      const font = item.kind === 'speaker' || item.heading || item.kind === 'scene' ? '黑体' : ['narrative', 'cue'].includes(item.kind) ? '楷体' : '宋体'
      assert.equal(attr('rFonts', 'eastAsia'), font)
      if (item.kind === 'speaker') {
        assert.equal(paragraphs[index + 1].kind, 'dialogue')
        assert.equal(p.getElementsByTagNameNS(w, 'keepNext').length, 1)
      }
      if (item.kind === 'dialogue') {
        assert.equal(attr('spacing', 'after'), '360')
        assert.equal(p.getElementsByTagNameNS(w, 'keepLines').length, 1)
      }
      if (item.appendix) assert.equal(p.getElementsByTagNameNS(w, 'pageBreakBefore').length, 1)
    }
    dom.window.close()
    const name = `${document.name}.docx`
    await writeFile(resolve(out, name), data, { flag: 'wx', mode: 0o600 })
    bundle.file(name, data)
    files.push({ name, sha256: sha(data), paragraphs: paragraphs.length, dialogue_records: expected.length })
    if (!document.id) {
      const plain = paragraphs.map(p => p.text + (p.kind === 'speaker' ? '：' : '')).join('\n\n')
      const html = `<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>孤独者·万字全文表演稿</title><style>body{max-width:52em;margin:2em auto;padding:0 1.4em;color:#202020;background:#faf9f5;font:18px/1.8 SimSun,serif}h1,h2,.speaker,.scene{font-family:SimHei,sans-serif}h2{margin-top:2em;border-bottom:1px solid #ccc}.speaker{font-weight:bold;margin-bottom:0;break-after:avoid}.dialogue{margin-top:0;margin-bottom:1.6em;white-space:pre-wrap}.narrative,.cue{font-family:KaiTi,STKaiti,serif;color:#414141;white-space:pre-wrap}.scene{color:#315e80}@media print{body{background:white}h2{break-after:avoid}}</style><body>${paragraphs.map(p => {
        const tag = p.heading === 'title' ? 'h1' : p.heading === 'section' ? 'h2' : 'p'
        return `<${tag} class="${p.kind ?? ''}">${escape(p.text + (p.kind === 'speaker' ? '：' : ''))}</${tag}>`
      }).join('\n')}</body></html>`
      for (const [extension, text] of [['txt', plain], ['html', html]]) {
        const entry = `${document.name}.${extension}`
        await writeFile(resolve(base, entry), text, { flag: 'wx', mode: 0o600 })
        bundle.file(entry, text)
        files.push({ name: entry, sha256: sha(text) })
      }
    }
  }
  const verified = { ...receipt, files, state_sha256: sha(stateBytes), ooxml_text_and_style: 'PASS', human_signoff: false }
  await writeFile(resolve(base, 'export-receipt.json'), JSON.stringify(verified, null, 2), { flag: 'wx', mode: 0o600 })
  await writeFile(resolve(base, '先读我.txt'), guide, { flag: 'wx', mode: 0o600 })
  bundle.file('先读我.txt', guide)
  bundle.file('完整追溯.json', stateBytes)
  bundle.file('验收记录.json', JSON.stringify(verified, null, 2))
  // Keep raw coverage result REVIEW_REQUIRED; explain the reviewed citation difference, don't relabel it PASS.
  bundle.file('原候选逐字覆盖检查.json', await readFile(resolve(base, '../delivery/literal-coverage.json')))
  if (v2) await writeFile(resolve(base, 'rendered-documents.json'), JSON.stringify(rendered, null, 2), { flag: 'wx', mode: 0o600 })
  else await writeFile(resolve(base, '孤独者-万字全文最终候选包-v1.zip'), await bundle.generateAsync({ type: 'nodebuffer', compression: 'DEFLATE' }), { flag: 'wx', mode: 0o600 })
  console.log(JSON.stringify({ files, ooxml_text_and_style: 'PASS', cumulative_cny: receipt.budget.accounted_cny }))
} finally { await vite.close() }

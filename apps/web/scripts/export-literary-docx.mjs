// Offline use of the shared production export utility; not Windows visual acceptance.
import { createServer } from 'vite'
import { readFile, writeFile, mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'
import { createHash } from 'node:crypto'

const root = fileURLToPath(new URL('../../../', import.meta.url))
const base = resolve(root, 'data/real_acceptance/literary-kong-yiji-cast-review-20261126')
const state = JSON.parse(await readFile(resolve(base, 'reading-state-v2.json'), 'utf8'))
const out = resolve(base, 'word-reading-v2')
await mkdir(out, { mode: 0o700 })
const vite = await createServer({ server: { middlewareMode: true }, appType: 'custom' })
try {
  const { chapterCandidateDocx } = await vite.ssrLoadModule('/src/utils/chapterCandidateDocx.ts')
  const files = []
  for (const [name, id] of [['孔乙己-剧本阅读稿.docx', undefined],
    ['孔乙己-角色本.docx', 'char:literary-kong-yiji:0001'], ['我-角色本.docx', 'char:literary-kong-yiji:0002']]) {
    const bytes = Buffer.from(await (await chapterCandidateDocx(state, id)).arrayBuffer())
    await writeFile(resolve(out, name), bytes, { flag: 'wx', mode: 0o600 })
    files.push({ name, sha256: createHash('sha256').update(bytes).digest('hex') })
  }
  await writeFile(resolve(out, 'receipt.json'), JSON.stringify({ files, model_calls: 0,
    human_signoff: false, windows_visual_acceptance: false, published: false }, null, 2), { flag: 'wx', mode: 0o600 })
  console.log(JSON.stringify({ directory: out, files }))
} finally { await vite.close() }

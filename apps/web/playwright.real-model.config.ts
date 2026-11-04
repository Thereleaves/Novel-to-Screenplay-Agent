import { defineConfig, devices } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import { createHash } from 'node:crypto'
import { execFileSync } from 'node:child_process'

const root = path.resolve(import.meta.dirname, '../..')
const supplied = process.env.REAL_ACCEPTANCE_WORKDIR
if (process.env.REAL_ACCEPTANCE_EXECUTE !== '1' || !supplied) {
  throw new Error('Explicit REAL_ACCEPTANCE_EXECUTE=1 and REAL_ACCEPTANCE_WORKDIR required; may spend model tokens')
}
const workdir = fs.realpathSync(supplied)
if (path.dirname(workdir) !== fs.realpathSync(path.join(root, 'data/real_acceptance'))) {
  throw new Error('Only isolated local acceptance evidence directories allowed')
}
const mode = process.env.REAL_ACCEPTANCE_MODE ?? 'review'
if (!['upload', 'review', 'readback'].includes(mode)) throw new Error('Unknown real acceptance mode')
// Config is also evaluated inside workers. Create once in the controller, then
// inherit the fresh directory. Never let Playwright clear an earlier attempt.
const evidence = process.env.TEST_WORKER_INDEX === undefined
  ? fs.mkdtempSync(path.join(workdir, `browser-${mode}-`))
  : process.env.REAL_ACCEPTANCE_EVIDENCE_DIR!
if (!evidence || path.dirname(fs.realpathSync(evidence)) !== workdir) {
  throw new Error('Invalid worker evidence directory')
}
process.env.REAL_ACCEPTANCE_EVIDENCE_DIR = evidence
if (process.env.TEST_WORKER_INDEX === undefined) {
  const files = [
    'apps/web/playwright.real-model.config.ts', 'apps/web/vite.real-acceptance.config.ts',
    'apps/web/tests/e2e-real-model/review-and-readback.spec.ts',
    'apps/web/tests/e2e-real-model/multi-scene-readback.spec.ts',
    'apps/web/tests/e2e-real-model/structure-reviewed-readback.spec.ts',
    'apps/web/src/pages/StructureConfirm.tsx',
    'apps/web/src/pages/ScreenplayPage.tsx',
    'apps/web/src/pages/ImportPage.tsx', 'apps/web/src/pages/ProjectList.tsx',
    'apps/web/src/pages/RolebookPage.tsx', 'apps/web/src/pages/ComparePage.tsx',
    'apps/web/src/components/ExportPanel.tsx', 'apps/web/src/utils/exporter.ts',
    'apps/web/src/adapters/index.ts',
  ]
  fs.writeFileSync(path.join(evidence, 'provenance.json'), JSON.stringify({
    baseCommit: execFileSync('git', ['rev-parse', 'HEAD'], { cwd: root, encoding: 'utf8' }).trim(),
    fileSha256: Object.fromEntries(files.map((file) => [file,
      createHash('sha256').update(fs.readFileSync(path.join(root, file))).digest('hex')])),
    scope: 'Automated Chromium on Linux; real model, API and persistence; synthetic-author choice',
    mode,
  }, null, 2) + '\n', { flag: 'wx' })
}

export default defineConfig({
  testDir: './tests/e2e-real-model',
  fullyParallel: false, forbidOnly: true, retries: 0, workers: 1,
  timeout: 180000,
  outputDir: path.join(evidence, 'test-results'),
  reporter: [['list'], ['json', { outputFile: path.join(evidence, 'report.json') }]],
  use: {
    baseURL: 'http://127.0.0.1:15173', trace: 'off', screenshot: 'only-on-failure',
    actionTimeout: 10000, navigationTimeout: 15000,
    video: 'off', // Avoid collecting headers/credentials; explicit screenshots and path-only traffic.
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: {
    command: 'npm run dev -- --config vite.real-acceptance.config.ts --host 127.0.0.1 --port 15173 --strictPort',
    url: 'http://127.0.0.1:15173', reuseExistingServer: false, timeout: 60000,
  },
})

import { defineConfig, devices } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'

const root = path.resolve(import.meta.dirname, '../..')
if (process.env.TEST_WORKER_INDEX === undefined) {
  const parent = path.join(root, 'data/structure-review-acceptance')
  fs.mkdirSync(parent, { recursive: true })
  process.env.STRUCTURE_REVIEW_TEST_DIR = fs.mkdtempSync(path.join(parent, 'run-'))
}
const evidence = process.env.STRUCTURE_REVIEW_TEST_DIR!
export default defineConfig({
  testDir: './tests/e2e-structure-review', workers: 1, retries: 0, forbidOnly: true,
  timeout: 60000, outputDir: path.join(evidence, 'results'),
  reporter: [['list'], ['json', { outputFile: path.join(evidence, 'report.json') }]],
  use: { baseURL: 'http://127.0.0.1:15173', screenshot: 'only-on-failure', trace: 'retain-on-failure' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    { command: `${process.env.PYTHON ?? 'python3'} -m tests.acceptance.structure_review_server`,
      cwd: root, url: 'http://127.0.0.1:18000/health', reuseExistingServer: false },
    { command: process.env.STRUCTURE_REVIEW_BUILT === '1'
      ? 'npm run preview -- --config vite.real-acceptance.config.ts --host 127.0.0.1 --port 15173 --strictPort'
      : 'npm run dev -- --config vite.real-acceptance.config.ts --host 127.0.0.1 --port 15173 --strictPort',
      url: 'http://127.0.0.1:15173', reuseExistingServer: false },
  ],
})

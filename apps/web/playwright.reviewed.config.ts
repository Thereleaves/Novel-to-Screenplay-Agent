import { defineConfig, devices } from '@playwright/test'
import { randomBytes } from 'node:crypto'
import path from 'node:path'

if (!process.env.REVIEWED_CANDIDATE_REPORT) throw new Error('REVIEWED_CANDIDATE_REPORT required')
process.env.CHAPTER_EXPERIMENT_TOKEN ||= randomBytes(32).toString('hex')
export default defineConfig({
  testDir: './tests/e2e-reviewed', workers: 1, retries: 0, forbidOnly: true, timeout: 60000,
  use: { baseURL: 'http://127.0.0.1:15175' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    { command: `${process.env.PYTHON ?? 'python3'} -m scripts.serve_reviewed_candidate --report "${process.env.REVIEWED_CANDIDATE_REPORT}" --execute`,
      cwd: path.resolve(import.meta.dirname, '../..'), url: 'http://127.0.0.1:8001/experimental/chapters/generation-view',
      reuseExistingServer: false, env: { DEEPSEEK_API_KEY: '' } },
    { command: 'npm run dev -- --host 127.0.0.1 --port 15175 --strictPort',
      env: { VITE_CHAPTER_EXPERIMENT: 'true' }, url: 'http://127.0.0.1:15175', reuseExistingServer: false },
  ],
})

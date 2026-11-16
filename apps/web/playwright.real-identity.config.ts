import { defineConfig, devices } from '@playwright/test'
import path from 'node:path'

if (process.env.REAL_IDENTITY_BROWSER !== '1') throw new Error('REAL_IDENTITY_BROWSER=1 required; private frozen evidence must exist')

export default defineConfig({
  testDir: './tests/e2e-real-identity', workers: 1, retries: 0, forbidOnly: true, timeout: 60000,
  reporter: [['list']],
  use: { baseURL: 'http://127.0.0.1:15174', trace: 'off', screenshot: 'off', video: 'off' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    { command: `${process.env.PYTHON ?? 'python3'} -m tests.acceptance.real_identity_browser_server`,
      cwd: path.resolve(import.meta.dirname, '../..'), url: 'http://127.0.0.1:8001/health', reuseExistingServer: false },
    { command: 'npm run dev -- --host 127.0.0.1 --port 15174 --strictPort',
      env: { VITE_CHAPTER_EXPERIMENT: 'true' }, url: 'http://127.0.0.1:15174', reuseExistingServer: false },
  ],
})

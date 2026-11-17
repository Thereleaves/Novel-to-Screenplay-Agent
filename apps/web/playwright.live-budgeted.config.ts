import { defineConfig, devices } from '@playwright/test'
import path from 'node:path'

if (process.env.LIVE_BUDGETED_BROWSER !== '1' || !process.env.CHAPTER_EXPERIMENT_TOKEN)
  throw new Error('Explicit paid-trial opt-in and private token required')
const trial = process.env.LIVE_BUDGETED_TRIAL ?? 'v013'
if (!['v013', 'v014', 'v015'].includes(trial)) throw new Error('Unknown fixed browser trial')
const server = trial === 'v015' ? 'scripts.serve_v015_browser'
  : trial === 'v014' ? 'scripts.serve_v014_browser' : 'scripts.serve_budgeted_browser'

export default defineConfig({
  testDir: './tests/e2e-live-budgeted', workers: 1, retries: 0, forbidOnly: true, timeout: 900000,
  reporter: [['list']],
  use: { baseURL: 'http://127.0.0.1:15174', trace: 'off', screenshot: 'off', video: 'off' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    { command: `${process.env.PYTHON ?? 'python3'} -m ${server} --execute`,
      cwd: path.resolve(import.meta.dirname, '../..'), url: 'http://127.0.0.1:8001/health', reuseExistingServer: false,
      gracefulShutdown: { signal: 'SIGTERM', timeout: 15000 } },
    { command: 'npm run dev -- --host 127.0.0.1 --port 15174 --strictPort',
      env: { VITE_CHAPTER_EXPERIMENT: 'true' }, url: 'http://127.0.0.1:15174', reuseExistingServer: false },
  ],
})

import { defineConfig, devices } from '@playwright/test'
import path from 'node:path'

export default defineConfig({
  testDir: './tests/e2e-chapter-experiment', workers: 1, retries: 0, forbidOnly: true, timeout: 60000,
  testIgnore: '**/decision.spec.ts',
  reporter: [['list']],
  use: { baseURL: 'http://127.0.0.1:15174', trace: 'retain-on-failure', screenshot: 'only-on-failure' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    { command: `${process.env.PYTHON ?? 'python3'} -m tests.acceptance.chapter_experiment_server`,
      cwd: path.resolve(import.meta.dirname, '../..'), url: 'http://127.0.0.1:8001/health', reuseExistingServer: false },
    { command: 'npm run dev -- --host 127.0.0.1 --port 15174 --strictPort',
      env: { VITE_CHAPTER_EXPERIMENT: 'true' }, url: 'http://127.0.0.1:15174', reuseExistingServer: false },
  ],
})

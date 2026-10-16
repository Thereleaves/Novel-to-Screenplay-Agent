import { defineConfig, devices } from '@playwright/test'

/**
 * D3 — REAL backend acceptance configuration (separate from route-mocked e2e).
 *
 * These tests require the C `tests/acceptance/` backend on localhost:8000
 * plus the vite dev server on localhost:5173. Cases that cannot run without
 * the required seeds are skipped with an explicit BLOCKED annotation.
 *
 *   cd apps/web
 *   ACCEPTANCE_PROJECT_ID=<pid> ACCEPTANCE_RUN_ID=<run_id> npm run e2e:acceptance
 */
export default defineConfig({
  testDir: './tests/e2e-acceptance',
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  // D01 consumes a PENDING seed. A retry needs a fresh C seed, not a blind resume.
  retries: 0,
  workers: 1,
  reporter: [
    ['list'],
    ['html', { outputFolder: 'playwright-acceptance-report', open: 'never' }],
  ],
  use: {
    baseURL: 'http://localhost:5173',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  webServer: {
    command: 'npm run dev',
    url: 'http://localhost:5173',
    reuseExistingServer: !process.env.CI,
    timeout: 60000,
  },
})

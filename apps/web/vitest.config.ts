import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    testTimeout: 15000,
    maxWorkers: 2,
    exclude: ['node_modules', 'dist', 'tests/e2e/**', 'tests/e2e-acceptance/**', 'tests/e2e-real-model/**', 'tests/e2e-structure-review/**', 'tests/e2e-chapter-experiment/**', 'tests/e2e-reviewed/**', 'tests/e2e-real-identity/**', 'tests/e2e-live-budgeted/**'],
  },
})

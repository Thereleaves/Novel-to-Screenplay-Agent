import { mergeConfig } from 'vite'
import base from './vite.config.ts'

// Dedicated loopback backend; never reuse the existing demo on port 8000.
export default mergeConfig(base, {
  server: { proxy: { '/api': { target: 'http://127.0.0.1:18000' } } },
})

import { defineConfig } from '@playwright/test'
import base from './playwright.chapter.config'

process.env.CHAPTER_BROWSER_DECISIONS = '1'
export default defineConfig({ ...base, testIgnore: [], testMatch: '**/decision.spec.ts' })

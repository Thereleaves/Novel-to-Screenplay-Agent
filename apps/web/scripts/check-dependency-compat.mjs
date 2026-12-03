// Explicit Node test entry, deliberately outside Vitest's *.test.* discovery.
// Guard the scoped security override until typescript-eslint supports patched minimatch.
import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
import process from 'node:process'
import test from 'node:test'
import parser from '@typescript-eslint/parser'

const require = createRequire(import.meta.url)
const scoped = createRequire(require.resolve('@typescript-eslint/typescript-estree'))

test('parser resolves the patched CommonJS minimatch without changing glob boundaries', () => {
  assert.equal(scoped('minimatch/package.json').version, '11.0.10')
  const { minimatch } = scoped('minimatch')
  for (const [path, pattern, expected] of [
    ['sample.ts', '*.ts', true], ['.hidden.ts', '*.ts', true],
    ['src/sample.ts', '*.ts', false], ['src/sample.ts', 'src/*.ts', true],
    ['src/nested/sample.ts', 'src/*.ts', false],
  ]) assert.equal(minimatch(path, pattern, { dot: true }), expected)
})

test('escaped glob metacharacters match literal names only', () => {
  const { minimatch, escape } = scoped('minimatch')
  for (const literal of ['scene[1].ts', 'scene*.ts', 'scene?.ts', 'scene{a,b}.ts', '!scene.ts', '#scene.ts']) {
    const pattern = escape(literal, { magicalBraces: true })
    assert.equal(minimatch(literal, pattern), true, literal)
    assert.equal(minimatch('scene1.ts', pattern), false, literal)
  }
})

test('actual parser project service accepts only the allowlisted out-of-project file', () => {
  const options = {
    tsconfigRootDir: process.cwd(),
    projectService: { allowDefaultProject: ['dependency-compatibility.ts'] },
  }
  const parsed = parser.parseForESLint('const value: number = 1', {
    ...options, filePath: 'dependency-compatibility.ts',
  })
  assert.ok(parsed.services.program)
  assert.throws(() => parser.parseForESLint('const value: number = 1', {
    ...options, filePath: 'dependency-not-allowed.ts',
  }), /not found by the project service/)
})

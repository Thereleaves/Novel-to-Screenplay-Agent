import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import PresentationGuide from '../PresentationGuide'

Object.defineProperty(window, 'matchMedia', { writable: true, value: () => ({ matches: false,
  addListener: vi.fn(), removeListener: vi.fn(), addEventListener: vi.fn(), removeEventListener: vi.fn() }) })
afterEach(cleanup)

it('explains the workflow and distinguishes live, saved and test outputs', async () => {
  render(<PresentationGuide />)
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: /展示指南/ }))
  await waitFor(() => expect(screen.getByRole('dialog', { name: '课程项目展示指南' })).toBeVisible())
  expect(screen.getByText('人工复核')).toBeVisible()
  expect(screen.getByText(/连接真实后端也不等于正在调用真实模型/)).toBeVisible()
  expect(screen.getByText(/未实现：局部重写/)).toBeVisible()
  fireEvent.click(screen.getByRole('button', { name: '知道了' }))
})

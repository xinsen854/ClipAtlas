import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { expect, it, vi } from 'vitest'
import * as settings from '../../api/settings'
import { WelcomePage } from './WelcomePage'

vi.mock('../../api/settings', () => ({
  getSettings: vi.fn().mockResolvedValue({ qwen_default_model: { value: 'test-model' } }),
  testSettingsConnection: vi.fn().mockResolvedValue({ ok: true, message: '凭证验证成功' }),
  updateSettings: vi.fn().mockResolvedValue({ restart_required: true }),
}))

it('requires a successful key test, clears the secret after saving and explains restart', async () => {
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><WelcomePage /></MemoryRouter></QueryClientProvider>)
  expect(screen.getByRole('button', { name: '保存配置' })).toBeDisabled()
  fireEvent.change(screen.getByLabelText('百炼 API Key'), { target: { value: 'test-only-secret' } })
  fireEvent.click(screen.getByRole('button', { name: '验证 Key 是否可用' }))
  await screen.findByText('凭证验证成功')
  fireEvent.click(screen.getByRole('button', { name: '保存配置' }))
  await waitFor(() => expect(settings.updateSettings).toHaveBeenCalled())
  expect(await screen.findByText(/配置已保存，请重启/)).toBeInTheDocument()
  expect(screen.getByLabelText('百炼 API Key')).toHaveValue('')
})

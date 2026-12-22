import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import * as api from '../../api/library'
import { CacheLocationCard } from './CacheLocationCard'

vi.mock('../../api/library',()=>({pruneBackups:vi.fn(),getCacheLocation:vi.fn(),moveCacheLocation:vi.fn()}))

it('shows migration scope and requires explicit confirmation before moving cache',async()=>{
  vi.mocked(api.getCacheLocation).mockResolvedValue({path:'D:/cache',restart_required:false,environment_managed:false})
  vi.mocked(api.moveCacheLocation).mockResolvedValue({path:'B:/cache',previous_path:'D:/cache',files_moved:2,restart_required:true,backup_path:'D:/backup',warning:null})
  render(<QueryClientProvider client={new QueryClient({defaultOptions:{queries:{retry:false}}})}><CacheLocationCard/></QueryClientProvider>)
  await waitFor(()=>expect(screen.getByRole('textbox',{name:'素材缓存目录'})).toHaveValue('D:/cache'))
  fireEvent.change(screen.getByRole('textbox',{name:'素材缓存目录'}),{target:{value:'B:/cache'}})
  fireEvent.click(screen.getByRole('button',{name:'迁移到此目录'}))
  expect(api.moveCacheLocation).not.toHaveBeenCalled()
  expect(screen.getByText(/不会移动原始视频或重新解析素材/)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button',{name:'确认迁移'}))
  await waitFor(()=>expect(api.moveCacheLocation).toHaveBeenCalledWith('B:/cache',expect.anything()))
  await screen.findByText('缓存目录已迁移，请重启 ClipAtlas 后继续操作。')
  expect(screen.getByRole('button',{name:'迁移到此目录'})).toBeDisabled()
})

it('requires confirmation to remove older managed snapshots', async () => {
  const backups = { directory: 'D:/db', count: 3, size_bytes: 3072, removable_bytes: 2048, protected_count: 1, warning: null }
  vi.mocked(api.getCacheLocation).mockResolvedValue({ path: 'D:/cache', restart_required: false, environment_managed: false, backups })
  vi.mocked(api.pruneBackups).mockResolvedValue({ ...backups, count: 1, removable_bytes: 0 })
  render(<QueryClientProvider client={new QueryClient()}><CacheLocationCard /></QueryClientProvider>)
  await screen.findByText(/3.0 KiB/)
  fireEvent.click(screen.getByRole('button', { name: '清理旧备份' }))
  expect(api.pruneBackups).not.toHaveBeenCalled()
  expect(screen.getByText(/2.0 KiB/)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: '确认清理' }))
  await waitFor(() => expect(api.pruneBackups).toHaveBeenCalledOnce())
})

it('offers explicit cleanup for protected unfinished backups', async () => {
  vi.mocked(api.pruneBackups).mockClear()
  const backups = { directory: 'D:/db', count: 1, size_bytes: 1024, removable_bytes: 0, protected_count: 2, protected_bytes: 2048, warning: null }
  vi.mocked(api.getCacheLocation).mockResolvedValue({ path: 'D:/cache', restart_required: false, environment_managed: false, backups })
  vi.mocked(api.pruneBackups).mockResolvedValue({ ...backups, protected_count: 0, protected_bytes: 0 })
  render(<QueryClientProvider client={new QueryClient()}><CacheLocationCard /></QueryClientProvider>)
  fireEvent.click(await screen.findByRole('button', { name: '清理未完成备份' }))
  expect(api.pruneBackups).not.toHaveBeenCalled()
  expect(screen.getByText(/中途中断/)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: '确认清理' }))
  await waitFor(() => expect(api.pruneBackups).toHaveBeenCalledWith(true))
})

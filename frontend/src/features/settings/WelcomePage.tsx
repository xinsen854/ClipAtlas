import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Alert, Button, Card, Input, Space, Typography } from 'antd'
import { useNavigate } from 'react-router-dom'
import { apiRequest } from '../../api/client'
import { getSettings, testSettingsConnection, updateSettings } from '../../api/settings'
import { useAppStore } from '../../stores/useAppStore'
import { ErrorBlock } from '../../components/ErrorBlock'

export function WelcomePage() {
  const navigate = useNavigate()
  const cache = useQueryClient()
  const settings = useQuery({ queryKey: ['settings'], queryFn: getSettings })
  const [key, setKey] = useState('')
  const [baseUrl, setBaseUrl] = useState('https://dashscope.aliyuncs.com/compatible-mode/v1')
  const [saved, setSaved] = useState(false)
  const validate = useMutation({ mutationFn: () => testSettingsConnection({
    service: 'video', provider: 'qwen', api_key: key, base_url: baseUrl,
    model: String(settings.data?.qwen_default_model.value ?? 'qwen3.8-flash'),
  }) })
  const save = useMutation({
    mutationFn: () => updateSettings({ bailian_api_key: key, bailian_base_url: baseUrl, library_provider: 'qwen' }),
    onSuccess: async () => { setKey(''); setSaved(true); await cache.invalidateQueries({ queryKey: ['settings'] }) },
  })
  const demo = useMutation({
    mutationFn: () => apiRequest<{ project_id: string }>('/api/v1/examples/import', { method: 'POST' }),
    onSuccess: async result => {
      await cache.invalidateQueries({ queryKey: ['projects'] })
      useAppStore.getState().setCurrentProjectId(result.project_id)
      localStorage.setItem('clipatlas.onboarding.dismissed', '1')
      void navigate('/search?mode=local')
    },
  })
  const busy = save.isPending || validate.isPending || demo.isPending
  return <Space direction="vertical" size={20} style={{ width: '100%', maxWidth: 920 }}>
    <Typography.Title level={2}>欢迎使用 ClipAtlas</Typography.Title>
    <Typography.Paragraph>先配置 AI 服务，或免 Key 体验本地示例。原素材库保存在本机；使用云模型解析时会向你配置的服务发送分析所需的抽帧、音频或视频片段。</Typography.Paragraph>
    <Card title="1. 配置百炼 / DashScope">
      <Space direction="vertical" size={12} style={{ width: '100%' }}>
        <Typography.Paragraph>打开 <a href="https://bailian.console.aliyun.com/" target="_blank" rel="noreferrer">阿里云百炼控制台</a>，开通模型服务，在密钥管理中创建 API Key，再粘贴到下方。服务地址需要与密钥的地域一致；测试会发起一次小型模型请求。</Typography.Paragraph>
        <label>服务地址<Input aria-label="百炼服务地址" value={baseUrl} disabled={busy} onChange={e => { setBaseUrl(e.target.value); validate.reset() }} /></label>
        <label>API Key<Input.Password aria-label="百炼 API Key" value={key} autoComplete="off" disabled={busy} onChange={e => { setKey(e.target.value); validate.reset() }} /></label>
        <Space>
          <Button disabled={!key.trim() || busy} loading={validate.isPending} onClick={() => validate.mutate()}>验证 Key 是否可用</Button>
          <Button type="primary" disabled={!key.trim() || !validate.data?.ok || busy} loading={save.isPending} onClick={() => save.mutate()}>保存配置</Button>
        </Space>
        {validate.data ? <Alert type={validate.data.ok ? 'success' : 'error'} message={validate.data.message} /> : null}
        {saved ? <Alert type="success" message="配置已保存，请重启 ClipAtlas 后使用 AI 解析与导演。现在也可以先体验本地示例。" /> : null}
        {save.error || validate.error ? <ErrorBlock error={save.error ?? validate.error} /> : null}
      </Space>
    </Card>
    <Card title="2. 一键导入示例素材">
      <Space direction="vertical" size={12}>
        <Typography.Text>内置三条原创图形短片和预置人工标注，无需联网或 Key。可搜索“蓝色”“白色方块”，点击结果播放对应时间段。真实 AI 解析需完成上方配置。</Typography.Text>
        <Button disabled={busy} loading={demo.isPending} onClick={() => demo.mutate()}>导入示例并开始试用</Button>
        {demo.isPending ? <Typography.Text role="status">正在本地准备三条素材和缩略图…</Typography.Text> : null}
        {demo.error ? <ErrorBlock error={demo.error} title="示例导入失败，可再次点击重试" /> : null}
      </Space>
    </Card>
    <Button onClick={() => { localStorage.setItem('clipatlas.onboarding.dismissed', '1'); void navigate('/library') }}>稍后配置，进入素材库</Button>
  </Space>
}

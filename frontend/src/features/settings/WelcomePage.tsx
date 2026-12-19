import { ArrowRightOutlined, CloudOutlined, KeyOutlined, PlayCircleOutlined } from '@ant-design/icons'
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
  return <div className="studio-home">
    <section className="studio-hero">
      <small>CLIPATLAS　/　STUDIO 1.3</small>
      <h1>欢迎使用 ClipAtlas</h1>
      <p>从本地素材里找到镜头，把文案剪成初稿。</p>
      <Button className="hero-cta" size="large" disabled={busy}
        onClick={() => { localStorage.setItem('clipatlas.onboarding.dismissed', '1'); void navigate('/library') }}>
        稍后配置，进入素材库 <ArrowRightOutlined />
      </Button>
    </section>
    <div className="studio-welcome">
      <Card title={<Space><KeyOutlined />配置 AI 服务</Space>} extra={<small>百炼 / DashScope</small>}>
        <div className="setup-body">
          <Typography.Text type="secondary">在 <a href="https://bailian.console.aliyun.com/" target="_blank" rel="noreferrer">阿里云百炼控制台</a> 创建 API Key，选择与密钥地域一致的服务地址。</Typography.Text>
          <label>服务地址<Input aria-label="百炼服务地址" value={baseUrl} disabled={busy} onChange={e => { setBaseUrl(e.target.value); validate.reset() }} /></label>
          <label>API Key<Input.Password aria-label="百炼 API Key" placeholder="sk-…" value={key} autoComplete="off" disabled={busy} onChange={e => { setKey(e.target.value); validate.reset() }} /></label>
          <Space wrap>
            <Button disabled={!key.trim() || busy} loading={validate.isPending} onClick={() => validate.mutate()}>验证 Key 是否可用</Button>
            <Button type="primary" disabled={!key.trim() || !validate.data?.ok || busy} loading={save.isPending} onClick={() => save.mutate()}>保存配置</Button>
          </Space>
          {validate.data ? <Alert type={validate.data.ok ? 'success' : 'error'} message={validate.data.message} /> : null}
          {saved ? <Alert type="success" message="配置已保存，请重启 ClipAtlas 后使用 AI 解析与导演。现在也可以先体验本地示例。" /> : null}
          {save.error || validate.error ? <ErrorBlock error={save.error ?? validate.error} /> : null}
        </div>
      </Card>
      <Card title={<Space><PlayCircleOutlined />本地试映</Space>} extra={<span className="studio-badge">免 Key</span>}>
        <div className="setup-body">
          <div className="demo-strip" aria-hidden="true">
            {['blue', 'green', 'red'].map(color => <img key={color} alt="" src={'/assets/sample-' + color + '.webp'} />)}
          </div>
          <Typography.Text type="secondary">用三条内置短片体验人工标注搜索。试试“蓝色”或“白色方块”，点击结果就能预览命中片段。</Typography.Text>
          <Button type="primary" block disabled={busy} loading={demo.isPending} onClick={() => demo.mutate()}>导入示例并开始试用</Button>
          {demo.isPending ? <Typography.Text role="status">正在本地准备三条素材和缩略图…</Typography.Text> : null}
          {demo.error ? <ErrorBlock error={demo.error} title="示例导入失败，可再次点击重试" /> : null}
        </div>
      </Card>
    </div>
    <p className="studio-privacy"><CloudOutlined /> 验证密钥会发起一次模型请求。素材库保存在本机；云解析会发送所需的抽帧、音频或视频片段。</p>
  </div>
}

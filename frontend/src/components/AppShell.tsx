import {
  DatabaseOutlined,
  FileTextOutlined,
  GithubOutlined,
  HomeOutlined,
  ProfileOutlined,
  RobotOutlined,
  SearchOutlined,
  ScissorOutlined,
  SettingOutlined,
} from '@ant-design/icons'
import { useQuery } from '@tanstack/react-query'
import { Button, Layout, Menu, Space, Tooltip, Typography } from 'antd'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'

import { getHealth } from '../api/health'
import { getSettings } from '../api/settings'
import authorMark from '../assets/author-mark.png'
import brandMark from '../assets/clipatlas.svg'
import { WelcomePage } from '../features/settings/WelcomePage'
import { ProjectSwitcher } from './ProjectSwitcher'
import { setLanguage, useLanguage } from '../language'

const { Content, Header, Sider } = Layout
const SIDEBAR_WIDTH = 208

const primaryItems = [
  { key: '/', icon: <HomeOutlined />, label: '工作台' },
  { key: '/rules', icon: <ProfileOutlined />, label: '本批规则' },
  { type: 'divider' as const },
  { key: '/library', icon: <DatabaseOutlined />, label: '素材库' },
  { key: '/search', icon: <SearchOutlined />, label: '素材搜索' },
  { type: 'divider' as const },
  { key: '/narration', icon: <FileTextOutlined />, label: '文案与旁白' },
  { key: '/auto-director', icon: <RobotOutlined />, label: '自动编导' },
  { key: '/rough-cut', icon: <ScissorOutlined />, label: '剪辑草稿' },
  { type: 'divider' as const },
  { key: '/settings', icon: <SettingOutlined />, label: '设置' },
]

function selectedMenuKey(pathname: string): string {
  if (pathname.startsWith('/finecut/')) return '/rough-cut'

  for (const key of ['/library', '/search', '/narration', '/auto-director', '/rules', '/rough-cut', '/settings']) {
    if (pathname === key || pathname.startsWith(`${key}/`)) return key
  }
  return '/'
}

export function AppShell() {
  const language = useLanguage()
  const location = useLocation()
  const navigate = useNavigate()
  const healthQuery = useQuery({
    queryKey: ['health'],
    queryFn: getHealth,
    retry: false,
    refetchInterval: () => (document.visibilityState === 'visible' ? 30_000 : false),
  })
  const healthOk = healthQuery.isSuccess && healthQuery.data.status === 'ok'
  const settingsQuery = useQuery({ queryKey: ['settings'], queryFn: getSettings, retry: false })
  const welcome = location.pathname === '/' && settingsQuery.isSuccess &&
    !settingsQuery.data.bailian_api_key_configured && !settingsQuery.data.qwen_api_key_configured &&
    localStorage.getItem('clipatlas.onboarding.dismissed') !== '1'

  async function handleMenuClick(key: string): Promise<void> {
    await navigate(key)
  }

  return (
    <Layout className="studio-shell" style={{ height: '100vh', overflow: 'hidden' }}>
      <Sider data-testid="app-sidebar" width={SIDEBAR_WIDTH}
        style={{ position: 'fixed', insetInlineStart: 0, top: 0, bottom: 0, height: '100vh' }}>
        <div className="studio-brand">
          <img src={brandMark} width="35" height="35" alt="ClipAtlas" />
          <div>ClipAtlas<small>AI 素材工作台</small></div>
        </div>
        <Menu theme="light" mode="inline" selectedKeys={[selectedMenuKey(location.pathname)]}
          items={primaryItems} onClick={({ key }) => void handleMenuClick(key)} inlineIndent={16} />
        <div className="studio-footer">
          <Typography.Link aria-label="源代码" href="https://github.com/xinsen854/ClipAtlas" target="_blank" rel="noreferrer">
            <GithubOutlined /> 源代码
          </Typography.Link>
          {healthQuery.data?.version ? <small>v{healthQuery.data.version}</small> : null}
        </div>
        <div className="studio-signature">
          <img src={authorMark} width="50" alt={language === 'en' ? 'Creator mark' : '作者标志'} />
        </div>
      </Sider>
      <Layout style={{ height: '100vh', minWidth: 0, marginInlineStart: SIDEBAR_WIDTH }}>
        <Header className="studio-top">
          <ProjectSwitcher />
          <Space size={18}>
            <span className={'studio-health ' + (healthOk ? 'online' : healthQuery.isPending ? '' : 'offline')}>
              {healthQuery.isPending ? '服务检测中' : healthOk ? '服务正常' : '服务未连接'}
            </span>
            <Tooltip title={language === 'en' ? 'Switch to Chinese' : 'Switch to English'}>
              <Button size="small" onClick={() => setLanguage(language === 'en' ? 'zh' : 'en')}>
                {language === 'en' ? '中文' : 'EN'}
              </Button>
            </Tooltip>
          </Space>
        </Header>
        <Content data-testid="app-content-scroll" className="studio-scroll" style={{ overflow: 'auto', minHeight: 0 }}>
          {welcome ? <WelcomePage /> : <Outlet />}
        </Content>
      </Layout>
    </Layout>
  )
}

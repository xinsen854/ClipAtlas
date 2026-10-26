import { useEffect, useState } from 'react'
import { Alert, Spin } from 'antd'

/** Elapsed time and the real running stage, never a simulated percentage. */
export function TaskProgress({ label }: { label: string }) {
  const [seconds, setSeconds] = useState(0)
  useEffect(() => {
    const started = Date.now()
    setSeconds(0)
    const timer = window.setInterval(() => setSeconds(Math.floor((Date.now() - started) / 1000)), 1000)
    return () => window.clearInterval(timer)
  }, [label])
  return <Alert type="info" showIcon icon={<Spin size="small" />} role="status"
    message={`${label} · 已用时 ${seconds} 秒`}
    description="正在处理，请保持本页打开。模型响应与素材数量会影响耗时；失败后可以重试，已保存的故事简纲会保留。" />
}

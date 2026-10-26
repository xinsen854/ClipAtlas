import { useQuery } from '@tanstack/react-query'
import { Alert, Flex, Progress, Tag, Typography } from 'antd'
import { getLibraryItem } from '../../api/library'

export const layerLabels: Record<string, string> = {
  pending: '等待', processing: '处理中', completed: '已完成', failed: '失败', disabled: '未启用', empty: '无输出 / 不适用',
}

export function CapabilityProgress({ itemId }: { itemId: string }) {
  const query = useQuery({
    queryKey: ['library', 'item', itemId], queryFn: () => getLibraryItem(itemId),
    refetchInterval: (q) => ['QUEUED', 'PROBING', 'SCENE_DETECTION', 'FRAME_EXTRACTION'].includes(q.state.data?.status ?? '') ? 3000 : false,
  })
  if (query.error) return <Alert type="error" message="进度读取失败，请稍后展开重试" />
  const item = query.data
  if (!item) return <Typography.Text>正在读取进度…</Typography.Text>
  return <Flex vertical gap={8}>
    <Typography.Text type="secondary">14 层是能力视图，多层共用一次镜头分析；无证据字段会留空。</Typography.Text>
    <Typography.Text>{item.estimated_remaining_seconds != null
      ? `本条预计剩余约 ${Math.ceil(item.estimated_remaining_seconds / 60)} 分钟`
      : ['COMPLETED', 'FAILED', 'MISSING'].includes(item.status) ? '本条处理已结束' : '本条剩余时间：正在积累样本或重新估算'}</Typography.Text>
    {item.last_error ? <Alert type="error" message="解析失败" description={item.last_error} /> : null}
    {item.layers?.map(layer => <Flex key={layer.number} gap={12} align="center" wrap>
      <Typography.Text style={{ width: 220 }}>{String(layer.number).padStart(2, '0')} · {layer.label}</Typography.Text>
      <Tag color={layer.status === 'failed' ? 'error' : layer.status === 'completed' ? 'success' : 'default'}>{layerLabels[layer.status]}</Tag>
      {layer.total > 0 ? <Progress style={{ width: 160 }} percent={Math.min(100, Math.round(layer.completed * 100 / layer.total))} size="small" /> : null}
      <Typography.Text type="secondary">{layer.detail}</Typography.Text>
    </Flex>)}
  </Flex>
}

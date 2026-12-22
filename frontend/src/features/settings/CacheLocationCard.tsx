import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Alert, Button, Card, Flex, Modal, Typography } from 'antd'
import { getCacheLocation, moveCacheLocation, pruneBackups } from '../../api/library'
import { PathPickerInput } from '../../components/PathPickerInput'
import { ErrorBlock } from '../../components/ErrorBlock'

function size(bytes: number) {
  return bytes < 1024 ? bytes + ' B' : bytes < 1048576
    ? (bytes / 1024).toFixed(1) + ' KiB' : (bytes / 1048576).toFixed(1) + ' MiB'
}

export function CacheLocationCard() {
  const [draft, setDraft] = useState<string | null>(null)
  const [confirmPath, setConfirmPath] = useState<string | null>(null)
  const client = useQueryClient()
  const query = useQuery({ queryKey: ['library', 'cache-location'], queryFn: getCacheLocation })
  const move = useMutation({ mutationFn: moveCacheLocation, onSettled: async () => {
    setConfirmPath(null)
    await client.invalidateQueries({ queryKey: ['library'] })
    await client.invalidateQueries({ queryKey: ['settings'] })
  } })
  const backups = query.data?.backups
  const [confirmPrune, setConfirmPrune] = useState(false)
  const [confirmPruneProtected, setConfirmPruneProtected] = useState(false)
  const prune = useMutation({
    mutationFn: (includeProtected: boolean) => pruneBackups(includeProtected),
    onSettled: async () => {
      setConfirmPrune(false)
      setConfirmPruneProtected(false)
      await client.invalidateQueries({ queryKey: ['library', 'cache-location'] })
    },
  })
  const value = draft ?? query.data?.path ?? ''
  const restart = query.data?.restart_required || move.data?.restart_required
  return <Card title="素材缓存位置">
    <Flex vertical gap={12}>
      <Typography.Text>缓存保存在本机，与全局素材库共用，关闭软件后仍会保留。</Typography.Text>
      <Typography.Text type="secondary">更换目录会迁移已有缓存并更新路径引用，解析结果保留。请选择专用空目录，完成后需要重启 ClipAtlas。</Typography.Text>
      <PathPickerInput aria-label="素材缓存目录" value={value} onChange={setDraft}
        placeholder="例如 B:/ClipAtlasCache" disabled={move.isPending || restart || query.data?.environment_managed} />
      <Button disabled={prune.isPending || !query.data || !value.trim() || value === query.data.path || restart || query.data.environment_managed}
        loading={move.isPending} onClick={() => { move.reset(); setConfirmPath(value.trim()) }}>
        迁移到此目录
      </Button>
      {query.data?.environment_managed ? <Alert type="info" message="当前目录由环境变量管理，需先移除该变量才能在这里更改。" /> : null}
      {restart ? <Alert type="success" showIcon message="缓存目录已迁移，请重启 ClipAtlas 后继续操作。" /> : null}
      {move.data?.backup_path ? <Typography.Text copyable={{ text: move.data.backup_path }}>
        数据库备份：{move.data.backup_path}
      </Typography.Text> : null}
      {backups ? <>
        <Typography.Text copyable={{ text: backups.directory }}>备份目录：{backups.directory}</Typography.Text>
        <Typography.Text type="secondary">
          自动管理的数据库备份：{backups.count} / {size(backups.size_bytes)}。迁移和重置各保留最近 3 份。
        </Typography.Text>
        {backups.protected_count > 0 ? <Typography.Text>
          不参与自动清理的旧版或未完成备份：{backups.protected_count}
          {backups.protected_bytes ? `（${size(backups.protected_bytes)}）` : ''}
        </Typography.Text> : null}
        <Button disabled={!backups.removable_bytes || move.isPending || restart} loading={prune.isPending}
          onClick={() => setConfirmPrune(true)}>清理旧备份</Button>
        {backups.protected_count > 0 ? <Button danger disabled={move.isPending || restart}
          loading={prune.isPending} onClick={() => setConfirmPruneProtected(true)}>
          清理未完成备份</Button> : null}
        {backups.warning || prune.data?.warning ? <Alert type="warning" message={backups.warning || prune.data?.warning} /> : null}
        {prune.error ? <ErrorBlock error={prune.error} title="清理备份失败" /> : null}
      </> : null}
      {move.data?.warning ? <Alert type="warning" message={move.data.warning} /> : null}
      {query.error ? <ErrorBlock error={query.error} title="读取缓存位置失败" /> : null}
      {move.error ? <ErrorBlock error={move.error} title="缓存迁移失败，原缓存保留" /> : null}
    </Flex>
    <Modal open={confirmPrune} title="清理旧备份" okText="确认清理" cancelText="取消"
      okButtonProps={{ danger: true }} confirmLoading={prune.isPending}
      onCancel={() => !prune.isPending && setConfirmPrune(false)} onOk={() => prune.mutate(false)}>
      <Typography.Paragraph>仅保留迁移和重置各自最新的一份成功备份。旧版和未完成的备份不受影响。此操作无法撤销。</Typography.Paragraph>
      <Typography.Text>预计释放：{size(backups?.removable_bytes ?? 0)}</Typography.Text>
    </Modal>
    <Modal open={confirmPruneProtected} title="清理未完成备份" okText="确认清理" cancelText="取消"
      okButtonProps={{ danger: true }} confirmLoading={prune.isPending}
      onCancel={() => !prune.isPending && setConfirmPruneProtected(false)}
      onOk={() => prune.mutate(true)}>
      <Typography.Paragraph>
        这些是迁移或重置中途中断（例如软件被关闭）遗留的整库备份，自动清理不会碰它们。
        确认当前素材库正常后可删除；如果刚发生过中断且数据异常，请先保留以便恢复。此操作无法撤销。
      </Typography.Paragraph>
      <Typography.Text>预计释放：{size(backups?.protected_bytes ?? 0)}</Typography.Text>
    </Modal>
    <Modal open={confirmPath !== null} title="迁移素材缓存目录" okText="确认迁移"
      confirmLoading={move.isPending} closable={!move.isPending} maskClosable={!move.isPending}
      cancelButtonProps={{ disabled: move.isPending }} onCancel={() => setConfirmPath(null)}
      onOk={() => confirmPath && move.mutate(confirmPath)}>
      <Typography.Paragraph>从：{query.data?.path}</Typography.Paragraph>
      <Typography.Paragraph>到：{confirmPath}</Typography.Paragraph>
      <Typography.Paragraph>会先备份数据库，再复制并校验缓存，成功后更新引用并移除旧缓存。不会移动原始视频或重新解析素材。</Typography.Paragraph>
      <Alert type="warning" showIcon message="迁移期间请勿关闭软件；完成后需重启。" />
    </Modal>
  </Card>
}

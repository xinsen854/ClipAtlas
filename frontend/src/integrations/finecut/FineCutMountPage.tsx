import { Alert, Modal } from 'antd'
import { useCallback, useEffect, useRef, useState } from 'react'
import { useBlocker, useParams } from 'react-router-dom'

import { fineCutUiAvailable, mountFineCut } from '@finecut-ui'

export function FineCutMountPage() {
  const { planId } = useParams<{ planId: string }>()
  const rootRef = useRef<HTMLDivElement | null>(null)
  const [dirty, setDirty] = useState(false)

  // The app uses a data router (createBrowserRouter), so useBlocker can
  // intercept in-app navigation; beforeunload inside the FineCut UI only
  // covers tab close / refresh, not sidebar clicks.
  const blocker = useBlocker(
    useCallback(
      ({ currentLocation, nextLocation }: {
        currentLocation: { pathname: string }
        nextLocation: { pathname: string }
      }) => dirty && currentLocation.pathname !== nextLocation.pathname,
      [dirty],
    ),
  )

  useEffect(() => {
    if (!fineCutUiAvailable || !planId || !rootRef.current) return
    return mountFineCut(rootRef.current, { planId, onDirtyChange: setDirty })
  }, [planId])

  if (!fineCutUiAvailable) {
    return <Alert type="info" showIcon message="当前构建未包含剪辑草稿模块" />
  }
  if (!planId) {
    return <Alert type="error" showIcon message="缺少剪辑草稿 ID" />
  }
  return (
    <>
      <div ref={rootRef} />
      <Modal
        open={blocker.state === 'blocked'}
        title="有未保存的修改"
        okText="放弃修改并离开"
        cancelText="留在本页"
        onOk={() => blocker.proceed?.()}
        onCancel={() => blocker.reset?.()}
      >
        时间线有未保存的修改，离开后将丢失。确定要离开吗？
      </Modal>
    </>
  )
}

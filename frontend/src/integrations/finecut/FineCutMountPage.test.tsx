import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, Link, RouterProvider } from 'react-router-dom'
import { beforeAll, describe, expect, it, vi } from 'vitest'

// jsdom's AbortSignal is not an instance of Node undici's, so the data
// router's `new Request(url, { signal })` throws under vitest+jsdom.
// Strip the signal before it reaches undici and expose it via the getter.
beforeAll(() => {
  const NodeRequest = globalThis.Request
  class TestRequest extends NodeRequest {
    #signal: AbortSignal | undefined

    constructor(input: RequestInfo | URL, init?: RequestInit) {
      super(input, { ...init, signal: undefined })
      this.#signal = init?.signal ?? undefined
    }

    get signal(): AbortSignal {
      return this.#signal ?? super.signal
    }
  }
  globalThis.Request = TestRequest as typeof Request
})

import { FineCutMountPage } from './FineCutMountPage'

let capturedOnDirtyChange: ((dirty: boolean) => void) | undefined

vi.mock('@finecut-ui', () => ({
  fineCutUiAvailable: true,
  mountFineCut: (
    _root: HTMLElement,
    options: { planId: string; onDirtyChange?: (dirty: boolean) => void },
  ) => {
    capturedOnDirtyChange = options.onDirtyChange
    return () => undefined
  },
}))

function renderPage() {
  capturedOnDirtyChange = undefined
  const router = createMemoryRouter(
    [
      {
        path: '/finecut/:planId',
        element: (
          <>
            <Link to="/library">素材库</Link>
            <FineCutMountPage />
          </>
        ),
      },
      { path: '/library', element: <div>素材库页面</div> },
    ],
    { initialEntries: ['/finecut/plan-1'] },
  )
  render(<RouterProvider router={router} />)
  return router
}

describe('FineCutMountPage navigation guard', () => {
  it('lets clean navigation through without a prompt', async () => {
    const user = userEvent.setup()
    renderPage()

    await user.click(screen.getByText('素材库'))

    expect(await screen.findByText('素材库页面')).toBeInTheDocument()
    expect(screen.queryByText('有未保存的修改')).not.toBeInTheDocument()
  })

  it('prompts when leaving with unsaved changes and can stay or leave', async () => {
    const user = userEvent.setup()
    renderPage()
    act(() => capturedOnDirtyChange?.(true))

    await user.click(screen.getByText('素材库'))
    expect(await screen.findByText('有未保存的修改')).toBeInTheDocument()
    expect(screen.queryByText('素材库页面')).not.toBeInTheDocument()

    await user.click(screen.getByText('留在本页'))
    expect(screen.queryByText('素材库页面')).not.toBeInTheDocument()

    await user.click(screen.getByText('素材库'))
    await user.click(await screen.findByText('放弃修改并离开'))
    expect(await screen.findByText('素材库页面')).toBeInTheDocument()
  })

  it('stops prompting after the timeline is saved', async () => {
    const user = userEvent.setup()
    renderPage()
    act(() => capturedOnDirtyChange?.(true))
    act(() => capturedOnDirtyChange?.(false))

    await user.click(screen.getByText('素材库'))

    expect(await screen.findByText('素材库页面')).toBeInTheDocument()
    expect(screen.queryByText('有未保存的修改')).not.toBeInTheDocument()
  })
})

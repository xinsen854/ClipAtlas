import { afterEach, describe, expect, it, vi } from 'vitest'

import { mountFineCut } from '../src/index'

const PLAN_ID = '11111111-1111-1111-1111-111111111111'
const CLIP_A = '44444444-4444-4444-4444-444444444441'
const MEDIA_A = '66666666-6666-6666-6666-666666666661'

const timeline = {
  version: 1,
  project_id: '22222222-2222-2222-2222-222222222222',
  source_plan_id: PLAN_ID,
  width: 1920,
  height: 1080,
  fps: 30,
  duration_ms: 6000,
  tracks: [{
    id: '33333333-3333-3333-3333-333333333333',
    kind: 'video',
    clips: [{
      id: CLIP_A,
      source_id: 'segment-a',
      source_path: 'D:/library/source-a.mp4',
      timeline_start_ms: 0,
      duration_ms: 5000,
      source_in_ms: 1000,
      source_out_ms: 6000,
      opacity: 1,
      volume: 1,
      transform: {},
      effects: [],
    }],
  }],
}

const narration = {
  track_id: '55555555-5555-5555-5555-555555555555',
  revision: 1,
  audio_uri: 'D:/audio/narration.wav',
  duration_ms: 6000,
  segments: [{ id: 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', text: '句子 A', start_ms: 0, end_ms: 6000 }],
}

function response(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { 'content-type': 'application/json' },
  })
}

async function mountWithResolution(resolution: () => Response | Promise<Response>) {
  let resolutionCalls = 0
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input)
    if (url.endsWith(`/finecut/plans/${PLAN_ID}/timeline`)) return response(structuredClone(timeline))
    if (url.endsWith(`/finecut/plans/${PLAN_ID}/narration`)) return response(narration)
    if (url.includes(`/finecut/plans/${PLAN_ID}/candidates/`)) {
      return response({ context_id: narration.segments[0].id, items: [] })
    }
    if (url.endsWith(`/finecut/plans/${PLAN_ID}/media-resolution/segment-a`)) {
      resolutionCalls += 1
      return resolution()
    }
    return response({ detail: 'not found' }, 404)
  })
  vi.stubGlobal('fetch', fetchMock)
  const root = document.createElement('div')
  document.body.append(root)
  const dispose = mountFineCut(root, { planId: PLAN_ID })
  await vi.waitFor(() => expect(root.querySelector(`[data-clip-id="${CLIP_A}"]`)).not.toBeNull())
  const clip = () => root.querySelector<HTMLElement>(`[data-clip-id="${CLIP_A}"]`)!
  return { root, dispose, clip, calls: () => resolutionCalls }
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  document.body.replaceChildren()
})

describe('FineCut media resolution failure handling', () => {
  it('does not cache a transient 500 as missing; a later interaction retries', async () => {
    let attempt = 0
    const { dispose, clip, calls } = await mountWithResolution(() => {
      attempt += 1
      return attempt === 1
        ? response({ detail: 'boom' }, 500)
        : response({ media_id: MEDIA_A, source_uri: 'D:/library/source-a.mp4' })
    })

    await vi.waitFor(() => expect(calls()).toBeGreaterThanOrEqual(1))
    // Settle: the failed resolution must not mark the clip missing.
    await new Promise((resolve) => setTimeout(resolve, 50))
    expect(clip().dataset.mediaStatus).not.toBe('missing')

    clip().click()
    await vi.waitFor(() => expect(clip().dataset.mediaStatus).toBe('ready'))
    expect(calls()).toBeGreaterThanOrEqual(2)
    dispose()
  })

  it('does not cache a network rejection as missing', async () => {
    let attempt = 0
    const { dispose, clip, calls } = await mountWithResolution(() => {
      attempt += 1
      if (attempt === 1) return Promise.reject(new TypeError('network down'))
      return response({ media_id: MEDIA_A, source_uri: 'D:/library/source-a.mp4' })
    })

    await vi.waitFor(() => expect(calls()).toBeGreaterThanOrEqual(1))
    await new Promise((resolve) => setTimeout(resolve, 50))
    expect(clip().dataset.mediaStatus).not.toBe('missing')

    clip().click()
    await vi.waitFor(() => expect(clip().dataset.mediaStatus).toBe('ready'))
    dispose()
  })

  it('caches a definite 404 as missing without retrying', async () => {
    const { dispose, clip, calls } = await mountWithResolution(
      () => response({ detail: 'not found' }, 404),
    )

    await vi.waitFor(() => expect(clip().dataset.mediaStatus).toBe('missing'))
    const settledCalls = calls()
    clip().click()
    await new Promise((resolve) => setTimeout(resolve, 50))
    expect(calls()).toBe(settledCalls)
    expect(clip().dataset.mediaStatus).toBe('missing')
    dispose()
  })
})

import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/api/client'
import { json } from './helpers'

function stubFetch() {
  const fetch = vi.fn(async () => json(200, {}))
  vi.stubGlobal('fetch', fetch)
  return fetch
}

describe('apiFetch', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('sends a JSON body as JSON', async () => {
    const fetch = stubFetch()
    await apiFetch('/api/rooms/', { method: 'POST', body: JSON.stringify({ number: '1' }) })
    expect(fetch.mock.calls[0][1].headers.get('Content-Type')).toBe('application/json')
  })

  it('leaves the Content-Type of a file upload to the browser', async () => {
    const fetch = stubFetch()
    const body = new FormData()
    body.append('image', new File(['x'], 'bed.jpg', { type: 'image/jpeg' }))
    await apiFetch('/api/rooms/1/images/', { method: 'POST', body })
    expect(fetch.mock.calls[0][1].headers.has('Content-Type')).toBe(false)
    expect(fetch.mock.calls[0][1].body).toBe(body)
  })
})

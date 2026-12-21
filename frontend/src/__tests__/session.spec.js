import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { redirectToProvider } from '@/api/auth'
import { useSessionStore } from '@/stores/session'
import { SIGNED_IN, SIGNED_OUT, json, mockApi, profile } from './helpers'

const AUTH = '/api/auth/browser/v1'
const CONFIG = {
  status: 200,
  data: { socialaccount: { providers: [{ id: 'github', name: 'GitHub' }] } },
}

describe('session store', () => {
  beforeEach(() => setActivePinia(createPinia()))
  afterEach(() => vi.unstubAllGlobals())

  it('treats a 401 session as signed out, and loads providers', async () => {
    mockApi({
      [`GET ${AUTH}/config`]: () => json(200, CONFIG),
      [`GET ${AUTH}/auth/session`]: () => json(401, SIGNED_OUT),
    })
    const session = useSessionStore()
    await session.init()
    expect(session.ready).toBe(true)
    expect(session.isAuthenticated).toBe(false)
    expect(session.providers.map((p) => p.id)).toEqual(['github'])
  })

  it('loads the profile and role when signed in', async () => {
    mockApi({
      [`GET ${AUTH}/config`]: () => json(200, CONFIG),
      [`GET ${AUTH}/auth/session`]: () => json(200, SIGNED_IN),
      ['GET /api/users/me/']: () => json(200, profile({ role: 'Manager' })),
    })
    const session = useSessionStore()
    await session.init()
    expect(session.isAuthenticated).toBe(true)
    expect(session.role).toBe('Manager')
    expect(session.hasRole('Guest')).toBe(true)
    expect(session.hasRole('Manager')).toBe(true)
    expect(session.hasRole('Admin')).toBe(false)
  })

  it('only loads once however many guards call init', async () => {
    const fetch = mockApi({
      [`GET ${AUTH}/config`]: () => json(200, CONFIG),
      [`GET ${AUTH}/auth/session`]: () => json(401, SIGNED_OUT),
    })
    const session = useSessionStore()
    await Promise.all([session.init(), session.init(), session.init()])
    expect(fetch).toHaveBeenCalledTimes(2)
  })

  it('behaves as signed out when the API is unreachable', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    const session = useSessionStore()
    await session.init()
    expect(session.ready).toBe(true)
    expect(session.isAuthenticated).toBe(false)
  })

  it('signs in, then out', async () => {
    mockApi({
      [`POST ${AUTH}/auth/login`]: () => json(200, SIGNED_IN),
      ['GET /api/users/me/']: () => json(200, profile()),
      [`DELETE ${AUTH}/auth/session`]: () => json(401, SIGNED_OUT),
    })
    const session = useSessionStore()
    await session.login({ email: 'guest@example.com', password: 'pw' })
    expect(session.user.email).toBe('guest@example.com')
    await session.logout()
    expect(session.isAuthenticated).toBe(false)
  })

  it('surfaces a pending GitHub sign-up step', async () => {
    mockApi({
      [`GET ${AUTH}/config`]: () => json(200, CONFIG),
      [`GET ${AUTH}/auth/session`]: () =>
        json(401, {
          status: 401,
          data: {
            flows: [{ id: 'provider_signup', is_pending: true, provider: { name: 'GitHub' } }],
          },
          meta: { is_authenticated: false },
        }),
    })
    const session = useSessionStore()
    await session.init()
    expect(session.pendingProviderSignup.provider.name).toBe('GitHub')
  })

  it('sends the CSRF token with sign-in requests', async () => {
    document.cookie = 'csrftoken=abc123'
    const fetch = mockApi({
      [`POST ${AUTH}/auth/login`]: () => json(200, SIGNED_IN),
      ['GET /api/users/me/']: () => json(200, profile()),
    })
    await useSessionStore().login({ email: 'a@example.com', password: 'pw' })
    const [, options] = fetch.mock.calls[0]
    expect(options.headers.get('X-CSRFToken')).toBe('abc123')
    expect(options.credentials).toBe('include')
  })
})

describe('loginWithProvider', () => {
  it('keeps a whole booking URL, every query parameter included, for the way back', () => {
    setActivePinia(createPinia())
    const session = useSessionStore()
    const submit = vi.spyOn(HTMLFormElement.prototype, 'submit').mockImplementation(() => {})
    const next = '/book?check_in=2027-03-04&check_out=2027-03-07&guests=2&room_type=1&step=review'
    session.loginWithProvider('github', next)
    const form = document.querySelector('form')
    const callback = new URL(new FormData(form).get('callback_url'), 'http://localhost')
    expect(callback.pathname).toBe('/auth/callback')
    expect(callback.searchParams.get('next')).toBe(next)
    expect(submit).toHaveBeenCalledOnce()
    form.remove()
    submit.mockRestore()
  })
})

describe('redirectToProvider', () => {
  it('submits a real form with provider, callback and CSRF token', () => {
    document.cookie = 'csrftoken=tok'
    const submit = vi.spyOn(HTMLFormElement.prototype, 'submit').mockImplementation(() => {})
    const form = redirectToProvider('github', '/auth/callback?next=%2Fprofile')
    const values = Object.fromEntries(new FormData(form))
    expect(form.method).toBe('post')
    expect(form.getAttribute('action')).toBe(`${AUTH}/auth/provider/redirect`)
    expect(values).toEqual({
      provider: 'github',
      callback_url: '/auth/callback?next=%2Fprofile',
      process: 'login',
      csrfmiddlewaretoken: 'tok',
    })
    expect(submit).toHaveBeenCalledOnce()
    form.remove()
  })
})

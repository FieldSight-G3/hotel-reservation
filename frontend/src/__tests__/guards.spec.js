import { describe, expect, it, vi } from 'vitest'

import { roleAtLeast } from '@/auth/roles'
import { createAuthGuard } from '@/router/guards'

function fakeSession(role) {
  return {
    init: vi.fn().mockResolvedValue(undefined),
    isAuthenticated: role !== null,
    hasRole: (required) => roleAtLeast(role, required),
  }
}

function route(meta, fullPath = '/target') {
  return { meta, fullPath }
}

describe('createAuthGuard', () => {
  it('waits for the session to load before deciding', async () => {
    const session = fakeSession(null)
    await createAuthGuard(() => session)(route({}))
    expect(session.init).toHaveBeenCalledOnce()
  })

  it('lets anyone into public pages', async () => {
    expect(await createAuthGuard(() => fakeSession(null))(route({}))).toBe(true)
  })

  it('sends signed-out users to login with a return path', async () => {
    const guard = createAuthGuard(() => fakeSession(null))
    expect(await guard(route({ requiresAuth: true }, '/profile'))).toEqual({
      name: 'login',
      query: { next: '/profile' },
    })
    expect(await guard(route({ role: 'Manager' }, '/manage'))).toEqual({
      name: 'login',
      query: { next: '/manage' },
    })
  })

  it.each([
    ['Guest', 'Manager', { name: 'forbidden' }],
    ['Manager', 'Manager', true],
    ['Admin', 'Manager', true],
    ['Manager', 'Admin', { name: 'forbidden' }],
    ['Admin', 'Admin', true],
    ['Guest', 'Guest', true],
  ])('a %s visiting a %s page gets %j', async (role, required, expected) => {
    const guard = createAuthGuard(() => fakeSession(role))
    expect(await guard(route({ role: required }))).toEqual(expected)
  })

  it('skips login and register for signed-in users', async () => {
    const guard = createAuthGuard(() => fakeSession('Guest'))
    expect(await guard(route({ guestOnly: true }))).toEqual({ name: 'profile' })
  })
})

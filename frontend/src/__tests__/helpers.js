import { vi } from 'vitest'

/**
 * Build a JSON `Response` for mocked `fetch` calls.
 * @param {number} status HTTP status.
 * @param {unknown} body JSON body.
 * @returns {Response} The response.
 */
export function json(status, body) {
  return new Response(JSON.stringify(body), { status })
}

/** allauth body for a signed-out session. */
export const SIGNED_OUT = { status: 401, data: { flows: [] }, meta: { is_authenticated: false } }

/** allauth body for a signed-in session. */
export const SIGNED_IN = {
  status: 200,
  data: { user: { id: 1, email: 'guest@example.com' } },
  meta: { is_authenticated: true },
}

/**
 * A profile as `/api/users/me/` returns it.
 * @param {object} [overrides] Fields to change.
 * @returns {object} The profile.
 */
export function profile(overrides = {}) {
  return {
    id: 1,
    email: 'guest@example.com',
    first_name: '',
    last_name: '',
    phone: '',
    preferences: { bed_type: 'no_preference', floor: 'no_preference' },
    role: 'Guest',
    date_joined: '2026-12-01T00:00:00Z',
    ...overrides,
  }
}

/**
 * Stub `fetch` with a router of `"METHOD /path"` → response factory.
 * Unmatched calls fail the test loudly.
 * @param {Record<string, () => Response>} routes Responses by method and path.
 * @returns {import('vitest').Mock} The stub, for call assertions.
 */
export function mockApi(routes) {
  const stub = vi.fn(async (url, options = {}) => {
    const key = `${(options.method ?? 'GET').toUpperCase()} ${url}`
    const handler = routes[key]
    if (!handler) throw new Error(`Unexpected request: ${key}`)
    return handler(options)
  })
  vi.stubGlobal('fetch', stub)
  return stub
}

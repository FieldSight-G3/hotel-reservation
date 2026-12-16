import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { createVuetify } from 'vuetify'

import AuthCallbackView from '@/views/auth/AuthCallbackView.vue'
import { SUPPORT_EMAIL } from '@/config'
import { SIGNED_IN, SIGNED_OUT, json, mockApi, profile } from './helpers'

const AUTH = '/api/auth/browser/v1'
const CONFIG = { status: 200, data: { socialaccount: { providers: [] } } }

async function land(query, session) {
  mockApi({
    [`GET ${AUTH}/config`]: () => json(200, CONFIG),
    [`GET ${AUTH}/auth/session`]: () => json(session.status, session),
    ['GET /api/users/me/']: () => json(200, profile()),
  })
  const pinia = createPinia()
  setActivePinia(pinia)
  const stub = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'home', component: stub },
      { path: '/login', name: 'login', component: stub },
      { path: '/profile', name: 'profile', component: stub },
      { path: '/auth/provider-signup', name: 'provider-signup', component: stub },
      { path: '/auth/callback', name: 'auth-callback', component: AuthCallbackView },
    ],
  })
  await router.push({ name: 'auth-callback', query })
  await router.isReady()
  const wrapper = mount(AuthCallbackView, {
    global: { plugins: [pinia, router, createVuetify()] },
  })
  await flushPromises()
  return { wrapper, router }
}

describe('AuthCallbackView', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('goes on to the requested page after a successful sign-in', async () => {
    const { router } = await land({ next: '/profile' }, SIGNED_IN)
    expect(router.currentRoute.value.name).toBe('profile')
  })

  it('ignores a stale error when the person is already signed in', async () => {
    const { router, wrapper } = await land({ error: 'unknown', next: '/profile' }, SIGNED_IN)
    expect(router.currentRoute.value.name).toBe('profile')
    expect(wrapper.find('[data-test="callback-error"]').exists()).toBe(false)
  })

  it('shows the closed-account notice with the contact address', async () => {
    const { wrapper } = await land({ error: 'account_closed', next: '/profile' }, SIGNED_OUT)
    const notice = wrapper.find('[data-test="account-closed"]')
    expect(notice.text()).toContain('This account has been closed')
    expect(notice.find('a').attributes('href')).toContain(`mailto:${SUPPORT_EMAIL}`)
  })

  it('says when GitHub sign-in was cancelled', async () => {
    const { wrapper } = await land({ error: 'cancelled' }, SIGNED_OUT)
    expect(wrapper.find('[data-test="callback-error"]').text()).toBe(
      'GitHub sign-in was cancelled.',
    )
  })

  it('suggests trying again for expired or unknown failures', async () => {
    const { wrapper } = await land({ error: 'unknown' }, SIGNED_OUT)
    expect(wrapper.find('[data-test="callback-error"]').text()).toMatch(/try again/)
  })

  it('asks for an email when GitHub did not share one', async () => {
    const pending = {
      status: 401,
      data: { flows: [{ id: 'provider_signup', is_pending: true, provider: { name: 'GitHub' } }] },
      meta: { is_authenticated: false },
    }
    const { router } = await land({ next: '/profile' }, pending)
    expect(router.currentRoute.value.name).toBe('provider-signup')
    expect(router.currentRoute.value.query.next).toBe('/profile')
  })
})

import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { createVuetify } from 'vuetify'

import LoginView from '@/views/auth/LoginView.vue'
import { useSessionStore } from '@/stores/session'
import { SIGNED_IN, json, mockApi, profile } from './helpers'

const AUTH = '/api/auth/browser/v1'

async function mountLogin({ providers = [], query = {} } = {}) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const session = useSessionStore()
  session.providers = providers
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'home', component: { template: '<div />' } },
      { path: '/login', name: 'login', component: LoginView },
      { path: '/register', name: 'register', component: { template: '<div />' } },
      { path: '/profile', name: 'profile', component: { template: '<div />' } },
    ],
  })
  await router.push({ name: 'login', query })
  await router.isReady()
  const wrapper = mount(LoginView, {
    global: { plugins: [pinia, router, createVuetify()] },
  })
  return { wrapper, router, session }
}

describe('LoginView', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('hides the GitHub button when the API has no GitHub app', async () => {
    const { wrapper } = await mountLogin()
    expect(wrapper.find('[data-test="github-login"]').exists()).toBe(false)
  })

  it('shows the GitHub button when GitHub is configured', async () => {
    const { wrapper } = await mountLogin({ providers: [{ id: 'github', name: 'GitHub' }] })
    expect(wrapper.find('[data-test="github-login"]').text()).toContain('Continue with GitHub')
  })

  it('starts GitHub sign-in with the return path', async () => {
    const { wrapper, session } = await mountLogin({
      providers: [{ id: 'github', name: 'GitHub' }],
      query: { next: '/profile' },
    })
    const start = vi.spyOn(session, 'loginWithProvider').mockImplementation(() => {})
    await wrapper.find('[data-test="github-login"]').trigger('click')
    expect(start).toHaveBeenCalledWith('github', '/profile')
  })

  it('shows the server message for a wrong password', async () => {
    mockApi({
      [`POST ${AUTH}/auth/login`]: () =>
        json(400, {
          status: 400,
          errors: [{ param: 'password', message: 'The email and/or password are not correct.' }],
        }),
    })
    const { wrapper } = await mountLogin()
    await wrapper.find('input[type="email"]').setValue('guest@example.com')
    await wrapper.find('input[type="password"]').setValue('wrong')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(wrapper.text()).toContain('The email and/or password are not correct.')
  })

  it('explains a closed account and how to reopen it', async () => {
    mockApi({
      [`POST ${AUTH}/auth/login`]: () =>
        json(400, {
          status: 400,
          errors: [{ code: 'account_closed', message: 'This account has been closed.' }],
        }),
    })
    const { wrapper } = await mountLogin()
    await wrapper.find('input[type="email"]').setValue('closed@example.com')
    await wrapper.find('input[type="password"]').setValue('right')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    const notice = wrapper.find('[data-test="account-closed"]')
    expect(notice.exists()).toBe(true)
    expect(notice.find('a').attributes('href')).toMatch(/^mailto:/)
  })

  it('goes to the requested page after signing in', async () => {
    mockApi({
      [`POST ${AUTH}/auth/login`]: () => json(200, SIGNED_IN),
      ['GET /api/users/me/']: () => json(200, profile()),
    })
    const { wrapper, router } = await mountLogin({ query: { next: '/profile' } })
    await wrapper.find('input[type="email"]').setValue('guest@example.com')
    await wrapper.find('input[type="password"]').setValue('right')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('profile')
  })

  it('ignores off-site return paths', async () => {
    mockApi({
      [`POST ${AUTH}/auth/login`]: () => json(200, SIGNED_IN),
      ['GET /api/users/me/']: () => json(200, profile()),
    })
    const { wrapper, router } = await mountLogin({ query: { next: '//evil.example' } })
    await wrapper.find('input[type="email"]').setValue('guest@example.com')
    await wrapper.find('input[type="password"]').setValue('right')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('home')
  })
})
